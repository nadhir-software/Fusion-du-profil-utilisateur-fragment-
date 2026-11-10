"""Rapport Markdown d'une campagne → ``reports/experiments/RESULTS.md``.

Lit le dernier ``results_real_*.json`` (ou le fichier passé en argument) et
produit des tableaux prêts à citer — moyenne ± écart-type par configuration,
tests de Wilcoxon H1/H2/H3 — **sans recopie manuelle des chiffres** : la thèse
cite ce rapport, lui-même dérivé du JSON brut de la campagne.

Usage :
    python scripts/summarize_results.py                  # dernière campagne réelle
    python scripts/summarize_results.py chemin/results.json --out RESULTS.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
EXP_DIR = _REPO / "reports" / "experiments"

CONFIG_LABELS = {
    "federated": "Fédéré",
    "centralized": "Centralisé",
    "mono_source": "Mono-source",
}
METRIC_LABELS = {
    "soft_ndcg_at_10": "NDCG@10 (souple)",
    "soft_precision_at_5": "Précision@5 (souple)",
    "holdout_recall_at_10": "Rappel holdout@10",
    "precision_at_1": "Précision@1 (exacte)",
    "precision_at_5": "Précision@5 (exacte)",
    "ndcg_at_10": "NDCG@10 (exact)",
    "generation_ok": "Génération réussie",
    "utility_ndcg_at_10": "Utilité (NDCG@10 souple)",
    "utility_retention": "Utilité conservée (vs σ = 0)",
    "ratio": "Ratio utilité / σ (ancien format)",
}
#: Colonnes des tableaux d'ablation (EXP-02, EXP-04).
ABLATION_METRICS = ("soft_ndcg_at_10", "soft_precision_at_5", "holdout_recall_at_10")
RECO_METRICS = (
    "precision_at_5",
    "ndcg_at_5",
    "precision_at_10",
    "ndcg_at_10",
    "precision_at_20",
    "ndcg_at_20",
)
HYPOTHESES = {
    "H1": ("Fédéré non inférieur au centralisé", "EXP-01"),
    "H2": ("3 sources fédérées > 1 source", "EXP-02"),
    "H3": ("Fédéré multi-sources > mono-source", "EXP-01"),
}


def latest_results(exp_dir: Path = EXP_DIR) -> Path | None:
    """Campagne réelle la plus récente (horodatage du nom de fichier)."""
    files = sorted(exp_dir.glob("results_real_*.json"), key=lambda p: p.stem[-16:])
    return files[-1] if files else None


def fmt(value) -> str:
    """``{mean, std, n}`` → « 0.947 ± 0.065 » ; scalaire → « 0.947 »."""
    if isinstance(value, dict):
        if value.get("mean") is None:
            return "—"
        std = value.get("std")
        return f"{value['mean']:.3f}" + (f" ± {std:.3f}" if std is not None else "")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.3f}"
    return "—"


def table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def _ordered(configs) -> list[str]:
    """Clés numériques (« 4 », « 0.001 ») dans l'ordre croissant."""
    try:
        return sorted(configs, key=float)
    except ValueError:
        return list(configs)


def _hypotheses_section(hyp: dict) -> list[str]:
    alpha = hyp.get("alpha", 0.05)
    rows = []
    for key, (claim, exp) in HYPOTHESES.items():
        h = hyp.get(key)
        if not h:
            continue
        verdict = (
            "**soutenue**" if h.get("supported") else f"non soutenue (α = {alpha})"
        )
        margin = f", marge {h['margin']}" if h.get("margin") is not None else ""
        rows.append(
            [
                key,
                f"{claim} ({exp}{margin})",
                f"{h['mean_a']:.3f}",
                f"{h['mean_b']:.3f}",
                f"{h['mean_diff']:+.3f}",
                str(h.get("n", "—")),
                f"{h['p_value']:.4f}",
                verdict,
            ]
        )
    out = [
        "## Hypothèses — tests de Wilcoxon appariés",
        "",
        f"Métrique : `{hyp.get('metric', '?')}` · seuil α = {alpha} · "
        "un utilisateur = une paire d'observations.",
        "",
        table(["", "Énoncé", "A", "B", "Δ (A − B)", "n", "p", "Verdict"], rows),
    ]
    two_sided = (hyp.get("H1") or {}).get("two_sided")
    if two_sided:
        out += [
            "",
            "H1 est un test de **non-infériorité** (unilatéral, fédéré + marge vs "
            f"centralisé). Test bilatéral classique, descriptif : p = "
            f"{two_sided['p_value']:.4f} — une absence de différence significative "
            "ne prouve pas l'équivalence.",
        ]
    return out


def _exp01_section(exp01: dict) -> list[str]:
    configs = [c for c in CONFIG_LABELS if c in exp01]
    metrics = [m for m in METRIC_LABELS if any(m in exp01[c] for c in configs)]
    rows = [
        [METRIC_LABELS[m]] + [fmt(exp01[c].get(m)) for c in configs] for m in metrics
    ]
    return [
        "## EXP-01 — fédéré vs centralisé vs mono-source",
        "",
        table(["Métrique"] + [CONFIG_LABELS[c] for c in configs], rows),
    ]


def _ablation_section(title: str, exp: dict, key_header: str) -> list[str]:
    metrics = [m for m in ABLATION_METRICS if any(m in v for v in exp.values())]
    rows = [[k] + [fmt(exp[k].get(m)) for m in metrics] for k in _ordered(exp)]
    headers = [key_header] + [METRIC_LABELS[m] for m in metrics]
    return [title, "", table(headers, rows)]


def _reco_label(metric: str) -> str:
    """``precision_at_5`` → « P@5 » ; ``ndcg_at_10`` → « NDCG@10 »."""
    name, _, k = metric.partition("_at_")
    return f"{'P' if name == 'precision' else name.upper()}@{k}"


def _dp_section(exp05: dict) -> list[str]:
    cols = [
        m
        for m in ("utility_ndcg_at_10", "utility_retention", "ratio")
        if any(m in v for v in exp05.values())
    ]
    rows = [[k] + [fmt(exp05[k].get(m)) for m in cols] for k in _ordered(exp05)]
    return [
        "## EXP-05 — compromis confidentialité / utilité (bruit DP sur θ_global)",
        "",
        table(["σ"] + [METRIC_LABELS[m] for m in cols], rows),
    ]


def _reco_section(exp03: dict) -> list[str]:
    configs = [c for c in CONFIG_LABELS if c in exp03]
    metrics = [m for m in RECO_METRICS if any(m in exp03[c] for c in configs)]
    rows = [[_reco_label(m)] + [fmt(exp03[c].get(m)) for c in configs] for m in metrics]
    return [
        "## EXP-03 — qualité de recommandation (Sentence-BERT, catalogue étiqueté)",
        "",
        table(["Métrique"] + [CONFIG_LABELS[c] for c in configs], rows),
    ]


def render(payload: dict, source: str) -> str:
    """Rapport Markdown complet d'une campagne (pur : aucun accès disque)."""
    results = payload.get("results") or {}
    users = payload.get("users") or []
    out = [
        f"# Résultats — campagne `{payload.get('mode', '?')}`",
        "",
        "> Rapport **généré automatiquement** par `scripts/summarize_results.py` "
        "à partir du JSON brut de la campagne — ne pas éditer à la main.",
        "",
        f"- **Source** : `{source}`",
        f"- **Date** : {payload.get('generated_at', '?')}",
        f"- **Utilisateurs** : {len(users)} · seed = {payload.get('seed', '?')}",
        f"- **Note** : {payload.get('note', '')}",
    ]
    prov = payload.get("provenance") or {}
    if prov:
        dirty = " (arbre modifié)" if prov.get("git_dirty") else ""
        out.append(
            f"- **Code** : commit `{prov.get('git_commit', '?')}`{dirty} · "
            f"{prov.get('device', '?')}"
        )
    if payload.get("mode") == "smoke":
        out += ["", "> ⚠ Mode SMOKE : câblage seulement, chiffres non scientifiques."]
    if len(users) > 1:
        out += ["", "Valeurs : moyenne ± écart-type sur les utilisateurs."]
    if payload.get("hypotheses"):
        out += [""] + _hypotheses_section(payload["hypotheses"])
    if "exp_01" in results:
        out += [""] + _exp01_section(results["exp_01"])
    if "exp_02" in results:
        out += [""] + _ablation_section(
            "## EXP-02 — nombre de sources fédérées", results["exp_02"], "Sources"
        )
    if "exp_04" in results:
        out += [""] + _ablation_section(
            "## EXP-04 — rang LoRA", results["exp_04"], "Rang r"
        )
    if "exp_05" in results:
        out += [""] + _dp_section(results["exp_05"])
    if "exp_03" in results:
        out += [""] + _reco_section(results["exp_03"])
    return "\n".join(out) + "\n"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Rapport Markdown d'une campagne.")
    parser.add_argument("results", nargs="?", help="fichier results_*.json")
    parser.add_argument(
        "--out", default=str(EXP_DIR / "RESULTS.md"), help="fichier Markdown produit"
    )
    args = parser.parse_args()

    path = Path(args.results) if args.results else latest_results()
    if path is None or not path.exists():
        print(
            "[stop] aucune campagne réelle dans reports/experiments/", file=sys.stderr
        )
        return 1
    payload = json.loads(path.read_text(encoding="utf-8"))
    try:
        source = path.resolve().relative_to(_REPO).as_posix()
    except ValueError:
        source = path.name
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(payload, source), encoding="utf-8")
    print(f"[ok] {out} ← {source}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
