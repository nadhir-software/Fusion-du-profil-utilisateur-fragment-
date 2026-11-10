"""Runner unique — enchaîne les campagnes EXP-01..05 en une commande.

Point d'entrée pensé pour être lancé **tel quel sur la machine GPU** une fois
la pile ``[ai]`` installée (torch/transformers/peft/trl + accès Mistral-7B, cf.
RUNBOOK.md). Il prépare des données synthétiques reproductibles (seed fixe),
exécute les cinq campagnes, journalise dans MLflow et écrit un **résumé de
métriques** (JSON dérivé — pas de données brutes) dans ``reports/experiments/``.

Deux modes :

* ``--mode real``  : entraînement LoRA réel (nécessite GPU + pile ``[ai]``).
  Si la pile est absente, le script s'arrête proprement avec la marche à suivre.
* ``--mode smoke`` (défaut) : remplace les étapes ML lourdes par un profil
  heuristique. **Vérifie uniquement le câblage** (données → fragments →
  métriques → MLflow → JSON) — les chiffres ne sont PAS scientifiques. Utile
  ici (sans GPU) et en CI pour prouver que la chaîne tient de bout en bout.

Validation statistique : ``--n-per-persona N`` exécute les campagnes pour N
utilisateurs synthétiques **par persona** (6 personas) puis résume chaque
métrique (moyenne ± écart-type) et teste H1/H2/H3 par test de Wilcoxon apparié
(``evaluation/statistics.py``).

Exemples :
    python scripts/run_all_experiments.py                       # smoke (wiring)
    python scripts/run_all_experiments.py --n-per-persona 2     # smoke, 12 users
    python scripts/run_all_experiments.py --mode real           # campagne GPU
    python scripts/run_all_experiments.py --mode real --n-per-persona 1 \
        --base-model Qwen/Qwen2.5-0.5B-Instruct --only exp_01,exp_02
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# Rendre les packages `evaluation` et `maha_these` importables.
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "src"))

OUT_DIR = _REPO / "reports" / "experiments"

# Catalogue étiqueté par persona (vérité terrain pour EXP-03). 6 items
# pertinents par persona — dont 3 décrits sans reprendre le vocabulaire du
# persona — et des distracteurs génériques : avec 3 items seulement, P@5 était
# plafonnée à 0,6 et NDCG à 1,0 pour toute configuration (effet plafond).
PERSONA_CATALOG: dict[str, list[tuple[str, str]]] = {
    "tech_ml": [
        ("gpu rtx 4070", "pytorch model training neural gpu deep learning"),
        ("machine learning book", "algorithm dataset python code learning"),
        ("mechanical keyboard", "programming code developer python"),
        ("cloud compute credits", "rent servers by the hour for heavy jobs"),
        ("statistics textbook", "probability inference and regression"),
        ("usb-c dock", "connect monitors and drives to a laptop"),
    ],
    "fitness_cycling": [
        ("carbon road bike", "cycling ride endurance cadence watts climb"),
        ("running shoes", "marathon training recovery gear"),
        ("heart rate monitor", "training nutrition endurance sport"),
        ("protein powder", "whey shake after a workout"),
        ("foam roller", "relieve sore muscles at home"),
        ("bike helmet", "lightweight ventilated head protection"),
    ],
    "foodie_cooking": [
        ("robot cuiseur", "recipe kitchen dish meal sauce ingredients"),
        ("chef knife set", "kitchen roast spices baking"),
        ("cast iron pan", "flavor meal roast dish"),
        ("stand mixer", "whisk dough and cream in minutes"),
        ("spice rack", "organise jars of herbs and seasoning"),
        ("cookbook italian", "pasta risotto and regional classics"),
    ],
    "finance_invest": [
        ("finance book", "portfolio dividend market index etf returns"),
        ("premium notebook", "budget savings strategy planning"),
        ("second monitor", "market analysis trading risk"),
        ("financial newspaper", "daily business and economy coverage"),
        ("tax software", "file your annual return and deductions"),
        ("fireproof safe", "store documents and valuables securely"),
    ],
    "gamer_tech": [
        ("gaming headset", "fps gameplay console controller latency"),
        ("graphics card", "fps graphics rig build monitor"),
        ("gaming chair", "gaming build rig console"),
        ("rgb mouse pad", "large desk mat with led edge"),
        ("streaming webcam", "full hd camera for live broadcasts"),
        ("game gift card", "credit for the online store"),
    ],
    "eco_outdoor": [
        ("reusable bottle", "sustainable reusable recycle zero waste"),
        ("hiking backpack", "trail hiking nature outdoor"),
        ("compost bin", "compost sustainable plants solar recycle"),
        ("camping tent", "two person shelter for weekends away"),
        ("solar power bank", "charge your phone from sunlight"),
        ("seed starter kit", "grow vegetables on a balcony"),
    ],
}

# Distracteurs : pertinents pour aucun persona.
GENERIC_CATALOG: list[tuple[str, str]] = [
    ("phone case", "slim protective cover"),
    ("desk lamp", "adjustable warm light for reading"),
    ("umbrella", "compact and windproof"),
    ("bath towels", "soft cotton set of four"),
    ("wall clock", "silent minimalist design"),
    ("travel pillow", "memory foam neck support"),
    ("board game", "family strategy game night"),
    ("scented candle", "vanilla fragrance for the living room"),
]


# --------------------------------------------------------------------------- #
# Trackers
# --------------------------------------------------------------------------- #
class _NullTracker:
    """Tracker inerte (mode smoke / MLflow désactivé)."""

    def run(self, name):
        import contextlib

        return contextlib.nullcontext()

    def log_params(self, params):
        pass

    def log_metrics(self, metrics):
        pass


def _make_tracker(mode: str, use_mlflow: bool):
    if mode == "real" and use_mlflow:
        from evaluation.mlflow_tracker import MLflowTracker

        return MLflowTracker(experiment_name="federated_profiling_campaign")
    return _NullTracker()


# --------------------------------------------------------------------------- #
# Préparation des données (synthétique, reproductible)
# --------------------------------------------------------------------------- #
def prepare_data(seed: int, user: str):
    """Construit ``platform_texts`` + ``holdout`` + persona pour un utilisateur."""
    from maha_these.data_generation.synthetic import SyntheticDataGenerator

    gen = SyntheticDataGenerator(seed)
    reddit = gen.generate_reddit(user)
    amazon = gen.generate_amazon(user)
    linkedin = gen.generate_linkedin(user)

    platform_texts = {
        "reddit": [f"{p['title']} {p['body']}" for p in reddit["posts"]]
        + [c["body"] for c in reddit["comments"]],
        "amazon": [r["text"] for r in amazon["reviews"]],
        "linkedin": [f"{p['headline']} {p['text']}" for p in linkedin["profile"]],
    }
    persona = gen.persona(user)
    # vérité terrain (proxy) : mots-clés + subreddits du persona, minuscules
    holdout = [w.lower() for w in persona["keywords"] + persona["subreddits"]]
    return platform_texts, holdout, persona


def pick_users(seed: int, n_per_persona: int) -> list[str]:
    """Utilisateurs synthétiques couvrant chaque persona ``n_per_persona`` fois."""
    from maha_these.data_generation.synthetic import PERSONAS, SyntheticDataGenerator

    gen = SyntheticDataGenerator(seed)
    counts = {p["name"]: 0 for p in PERSONAS}
    users: list[str] = []
    i = 0
    while any(c < n_per_persona for c in counts.values()) and i < 10_000:
        user = f"user_{i}"
        name = gen.persona(user)["name"]
        if counts[name] < n_per_persona:
            counts[name] += 1
            users.append(user)
        i += 1
    return users


def build_catalog(persona_name: str):
    """Catalogue plat + identifiants des items pertinents pour ce persona."""
    catalog, relevant = [], []
    for persona, items in PERSONA_CATALOG.items():
        for name, desc in items:
            item_id = f"{persona}:{name}"
            catalog.append(
                {"id": item_id, "name": name, "description": desc, "persona": persona}
            )
            if persona == persona_name:
                relevant.append(item_id)
    for name, desc in GENERIC_CATALOG:
        catalog.append(
            {"id": f"generic:{name}", "name": name, "description": desc, "persona": ""}
        )
    return catalog, relevant


# --------------------------------------------------------------------------- #
# Mode smoke : remplace les étapes ML par des heuristiques (wiring only)
# --------------------------------------------------------------------------- #
def _smoke_profile(platform_texts: dict[str, list[str]], user_hash: str) -> dict:
    """Profil heuristique : interests = tokens fréquents (hors stopwords)."""
    from maha_these.layer3_profile.heuristic_profile import _STOPWORDS, _WORD_RE

    blob = " ".join(t for texts in platform_texts.values() for t in texts).lower()
    words = [w for w in _WORD_RE.findall(blob) if w not in _STOPWORDS]
    interests = [w for w, _ in Counter(words).most_common(20)]
    return {"user_hash": user_hash, "interests": interests}


def install_smoke_patches(monkeypatch_target) -> None:
    """Injecte le profil heuristique à la place de l'entraînement LoRA réel."""
    import evaluation.baselines as baselines

    def smoke_run(self, platform_texts, user_hash="exp_user"):
        plan = self.fragment_plan(platform_texts)
        merged = {"_merged": [t for texts in plan.values() for t in texts]}
        return _smoke_profile(merged, user_hash)

    baselines.BaselineConfig.run_pipeline = smoke_run


def _smoke_recommender(catalog: list[dict]):
    """Reco factice : classe le catalogue par recouvrement de mots-clés."""

    def recommend(profile, k):
        interests = set(profile.get("interests", []))
        ranked = sorted(
            catalog,
            key=lambda c: len(interests & set(c["description"].split())),
            reverse=True,
        )
        return [{"item_id": c["id"]} for c in ranked[:k]]

    return recommend


# --------------------------------------------------------------------------- #
# Exécution des campagnes
# --------------------------------------------------------------------------- #
def run_campaigns(platform_texts, holdout, persona, mode, tracker, only=None):
    from evaluation.baselines import CentralizedConfig, FederatedConfig
    from evaluation.experiments.exp_01_comparison import Exp01Comparison
    from evaluation.experiments.exp_02_fragments import Exp02Fragments
    from evaluation.experiments.exp_03_recommendation import Exp03Recommendation
    from evaluation.experiments.exp_04_lora_rank import Exp04LoraRank
    from evaluation.experiments.exp_05_dp import Exp05DifferentialPrivacy

    def selected(exp_id: str) -> bool:
        return only is None or exp_id in only

    results: dict = {}

    if selected("exp_01"):
        print("-> EXP-01 : fédéré vs centralisé vs mono-source")
        results["exp_01"] = Exp01Comparison(
            platform_texts, holdout, tracker=tracker
        ).run()

    if selected("exp_02"):
        print("-> EXP-02 : impact du nombre de fragments {1, 2, 3}")
        results["exp_02"] = Exp02Fragments(
            platform_texts, holdout, tracker=tracker
        ).run()

    if selected("exp_04"):
        print("-> EXP-04 : ablation du rang LoRA {4, 8, 16, 32}")
        results["exp_04"] = Exp04LoraRank(
            platform_texts, holdout, tracker=tracker
        ).run()

    if selected("exp_05"):
        print("-> EXP-05 : compromis privacy/utility (Differential Privacy)")
        results["exp_05"] = Exp05DifferentialPrivacy(
            platform_texts, holdout, tracker=tracker
        ).run()

    if selected("exp_03"):
        print("-> EXP-03 : qualité de recommandation (fédéré vs centralisé)")
        catalog, relevant = build_catalog(persona["name"])
        profiles_by_config = {
            "federated": FederatedConfig().run_pipeline(platform_texts),
            "centralized": CentralizedConfig().run_pipeline(platform_texts),
        }
        exp03 = Exp03Recommendation(
            profiles_by_config, catalog, relevant, tracker=tracker
        )
        if mode == "smoke":
            exp03._recommend = _smoke_recommender(catalog)
        results["exp_03"] = exp03.run()

    return results


# --------------------------------------------------------------------------- #
# Vérification de la pile ML
# --------------------------------------------------------------------------- #
def ai_stack_available() -> bool:
    return all(
        importlib.util.find_spec(m) is not None
        for m in ("torch", "transformers", "peft")
    )


def provenance() -> dict:
    """Traçabilité d'une campagne : commit du code, arbre modifié, matériel."""
    import platform
    import subprocess

    def git(*cmd: str) -> str:
        try:
            out = subprocess.run(
                ["git", *cmd], cwd=_REPO, capture_output=True, text=True, timeout=10
            )
        except (OSError, subprocess.SubprocessError):
            return ""
        return out.stdout.strip() if out.returncode == 0 else ""

    device = "cpu"
    if importlib.util.find_spec("torch") is not None:
        import torch

        if torch.cuda.is_available():
            device = torch.cuda.get_device_name(0)
    return {
        "git_commit": git("rev-parse", "--short", "HEAD") or None,
        "git_dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
        "device": device,
        "python": platform.python_version(),
        "argv": sys.argv[1:],
    }


def _print_summary(results: dict) -> None:
    print("\n================ RÉSUMÉ DES MÉTRIQUES ================")
    print(json.dumps(results, ensure_ascii=False, indent=2, default=str))


def save_results(
    results: dict,
    mode: str,
    seed: int,
    per_user: dict | None = None,
    extra: dict | None = None,
) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = OUT_DIR / f"results_{mode}_{ts}.json"
    payload = {
        "mode": mode,
        "seed": seed,
        **(extra or {}),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "SMOKE = câblage seulement, chiffres non scientifiques"
            if mode == "smoke"
            else "campagne réelle (entraînement LoRA)"
        ),
        "results": results,
    }
    if per_user is not None:
        payload["per_user"] = per_user
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    return path


def _checkpoint_path(mode: str) -> Path:
    return OUT_DIR / f"checkpoint_{mode}.json"


def save_checkpoint(path: Path, signature: dict, per_user: dict) -> None:
    """Sauvegarde atomique des résultats par utilisateur (métriques seules)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {"signature": signature, "per_user": per_user},
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    tmp.replace(path)


def load_checkpoint(path: Path, signature: dict) -> dict:
    """Résultats déjà calculés si le checkpoint correspond à la même campagne."""
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("signature") != json.loads(json.dumps(signature, default=str)):
        print("           [resume] checkpoint d'une autre configuration : ignoré")
        return {}
    return payload.get("per_user", {})


def main() -> int:
    # console Windows (cp1252) : forcer l'UTF-8 pour les symboles (≈, ±, …)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Runner des campagnes EXP-01..05.")
    parser.add_argument(
        "--mode",
        choices=("smoke", "real"),
        default="smoke",
        help="smoke = câblage (défaut) ; real = entraînement LoRA (GPU requis)",
    )
    parser.add_argument("--seed", type=int, default=42, help="graine reproductible")
    parser.add_argument("--user", default="user_0", help="utilisateur synthétique")
    parser.add_argument(
        "--n-per-persona",
        type=int,
        default=0,
        help="N utilisateurs par persona (6 personas) + tests de Wilcoxon. "
        "0 (défaut) = un seul utilisateur (--user).",
    )
    parser.add_argument(
        "--no-mlflow", action="store_true", help="désactive MLflow (mode real)"
    )
    parser.add_argument(
        "--base-model",
        default=None,
        help="modèle de base (défaut : Mistral-7B). Ex. Qwen/Qwen2.5-0.5B-Instruct",
    )
    parser.add_argument(
        "--epochs", type=int, default=1, help="epochs d'entraînement (mode real)"
    )
    parser.add_argument(
        "--max-seq", type=int, default=256, help="longueur max de séquence (mode real)"
    )
    parser.add_argument(
        "--grad-accum",
        type=int,
        default=8,
        help="accumulation de gradient (batch effectif ; 1 = plus de pas sur CPU)",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=-1,
        help="plafond de pas d'entraînement par fragment (validation rapide)",
    )
    parser.add_argument(
        "--grad-ckpt",
        action="store_true",
        help="gradient checkpointing (moins de VRAM, ~30%% plus lent)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="reprend une campagne interrompue (checkpoint par utilisateur)",
    )
    parser.add_argument(
        "--only",
        default=None,
        help="campagnes à exécuter (CSV), ex. 'exp_01' ou 'exp_01,exp_03'. "
        "Défaut : toutes.",
    )
    args = parser.parse_args()
    only = {c.strip() for c in args.only.split(",") if c.strip()} if args.only else None

    if args.mode == "real":
        # Réglages adaptés à un petit GPU (8 Go) : batch 1, seq courte, 4-bit.
        # Contourne le backend Xet de HuggingFace (téléchargements instables).
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        import evaluation.baselines as baselines

        baselines.RUNTIME_TRAINING_CFG = {
            "num_train_epochs": args.epochs,
            "per_device_train_batch_size": 1,
            "gradient_accumulation_steps": args.grad_accum,
            "max_seq_length": args.max_seq,
            "fp16": True,
            "gradient_checkpointing": args.grad_ckpt,
            "load_in_4bit": True,
        }
        if args.max_steps > 0:
            baselines.RUNTIME_TRAINING_CFG["max_steps"] = args.max_steps
        if args.base_model:
            baselines.RUNTIME_TRAINING_CFG["base_model"] = args.base_model
        if ai_stack_available():
            import torch

            if not torch.cuda.is_available():
                # Pas de CUDA : LoRA classique fp32 (bitsandbytes 4-bit et fp16
                # exigent un GPU). Lent — réservé aux petits modèles.
                print("           [real] CUDA indisponible -> LoRA fp32 sur CPU")
                baselines.RUNTIME_TRAINING_CFG.update(
                    {"load_in_4bit": False, "fp16": False}
                )
        print(f"           [real] training_cfg = {baselines.RUNTIME_TRAINING_CFG}")

    if args.mode == "real" and not ai_stack_available():
        print(
            "[stop] Mode 'real' demandé mais la pile [ai] est absente "
            "(torch/transformers/peft).\n"
            "       Installe-la et relance sur GPU :\n"
            "         pip install -e '.[ai]'\n"
            "       Puis suis RUNBOOK.md (accès Mistral-7B via HUGGINGFACE_TOKEN).\n"
            "       Pour vérifier le câblage sans GPU : --mode smoke",
            file=sys.stderr,
        )
        return 1

    users = (
        pick_users(args.seed, args.n_per_persona)
        if args.n_per_persona > 0
        else [args.user]
    )
    print(
        f"[run_all_experiments] mode={args.mode} seed={args.seed} "
        f"users={len(users)}"
    )

    if args.mode == "smoke":
        install_smoke_patches(None)

    import evaluation.baselines as baselines

    tracker = _make_tracker(args.mode, use_mlflow=not args.no_mlflow)
    # Checkpoint après chaque utilisateur : une interruption (veille, arrêt)
    # ne perd que l'utilisateur en cours ; --resume reprend là où on s'est arrêté.
    signature = {
        "mode": args.mode,
        "seed": args.seed,
        "users": users,
        "only": sorted(only) if only else None,
        "training_cfg": baselines.RUNTIME_TRAINING_CFG,
    }
    ckpt = _checkpoint_path(args.mode)
    per_user: dict = load_checkpoint(ckpt, signature) if args.resume else {}
    # état du code AU LANCEMENT (il peut changer pendant une longue campagne)
    prov = provenance()
    if per_user:
        prov["resumed_users"] = len(per_user)
        print(f"           [resume] {len(per_user)} utilisateur(s) déjà calculé(s)")
    for i, user in enumerate(users, 1):
        if user in per_user:
            continue
        platform_texts, holdout, persona = prepare_data(args.seed, user)
        print(
            f"\n== [{i}/{len(users)}] {user} · persona = {persona['name']} "
            f"· holdout = {len(holdout)} tokens",
            flush=True,
        )
        per_user[user] = run_campaigns(
            platform_texts, holdout, persona, args.mode, tracker, only=only
        )
        baselines.clear_cache()  # Δθ/profils de cet utilisateur : libérés
        save_checkpoint(ckpt, signature, per_user)

    from evaluation.statistics import evaluate_hypotheses, summarize

    if len(users) == 1:
        results = per_user[users[0]]
        extra = {"users": users, "provenance": prov}
        _print_summary(results)
    else:
        results = summarize(list(per_user.values()))
        extra = {
            "users": users,
            "hypotheses": evaluate_hypotheses(list(per_user.values())),
            "provenance": prov,
        }
        _print_summary({"summary": results, "hypotheses": extra["hypotheses"]})
    path = save_results(
        results,
        args.mode,
        args.seed,
        per_user=per_user if len(users) > 1 else None,
        extra=extra,
    )
    ckpt.unlink(missing_ok=True)  # campagne terminée : checkpoint inutile
    print(f"\n[ok] résumé écrit dans {path.relative_to(_REPO)}")
    if args.mode == "smoke":
        print(
            "[note] Mode SMOKE : chiffres non scientifiques (câblage seulement).\n"
            "       Pour les vrais résultats : --mode real sur GPU (RUNBOOK.md)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
