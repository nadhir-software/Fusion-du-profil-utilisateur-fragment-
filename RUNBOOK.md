# RUNBOOK — Lancer le pipeline fédéré réel

Procédure complète pour exécuter le pipeline **crawl → preprocess → fragment →
train (LoRA) → agrégation (FedAvg) → génération de profil**, et peupler le
dashboard avec de vrais profils.

> Rappel confidentialité : les données brutes ne touchent jamais le disque
> (RAM only via `SessionBuffer`). Seuls les Δθ (poids LoRA) et le profil final
> anonymisé quittent la session.

---

## 1. Prérequis matériels

| Ressource | Recommandé | Raison |
|---|---|---|
| GPU | NVIDIA ≥ 8 Go VRAM (12 Go confortable) | QLoRA 4-bit sur Mistral-7B |
| RAM | ≥ 16 Go | chargement modèle + tokenisation |
| Disque | ~20 Go libres | poids Mistral-7B (~15 Go) + caches |

Sur CPU seul, l'entraînement est **très** lent (heures) — un GPU CUDA est
fortement conseillé. `bitsandbytes` (4-bit) requiert CUDA sous Linux/WSL ; sous
Windows natif, préférez WSL2 ou désactivez `load_in_4bit` (config `training`).

---

## 2. Installer les dépendances

> ⚠️ **torch d'abord, depuis l'index CUDA** — sinon pip installe la version CPU
> (`+cpu`, `cuda.is_available() == False`) et le GPU n'est jamais utilisé.

```powershell
# Depuis la racine du dépôt, environnement virtuel activé

# 1) torch AVEC CUDA (adapter cu124 à ton driver ; cu121/cu126 possibles)
pip install --index-url https://download.pytorch.org/whl/cu124 "torch>=2.4,<2.7"

# 2) le reste de la pile IA (torch déjà présent n'est pas réinstallé)
pip install -e ".[ai]"      # transformers, peft, trl, bitsandbytes, protobuf…
pip install -e ".[crawl]"   # praw, playwright, beautifulsoup4 (crawlers)
python -m playwright install chromium
```

Vérifier le GPU : `python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"`.

### Setup GPU **validé** (RTX 4060 Laptop, 8 Go, Windows)

Combinaison testée de bout en bout (entraînement QLoRA réel de Mistral-7B) :
`torch 2.6.0+cu124` · `transformers 4.45` · `huggingface-hub 0.36` (**< 1.0**) ·
`peft 0.20` · `trl 0.11` · `bitsandbytes 0.50` · `protobuf 5.29`.

Points qui ont demandé un correctif (déjà figés dans `pyproject.toml`) :
- **`huggingface-hub` doit rester `< 1.0`** (transformers 4.45 l'exige) ;
- **`protobuf`** requis par le tokenizer SentencePiece de Mistral ;
- **`HF_HUB_DISABLE_XET=1`** pour un téléchargement stable sur connexion lente ;
- **bitsandbytes fonctionne sous Windows natif** (≥ 0.43), pas besoin de WSL.

**Résultat mesuré** : Mistral-7B en QLoRA 4-bit s'entraîne sur **8 Go** avec un
**pic VRAM ≈ 5,1 Go** (batch 1, seq 128, gradient checkpointing).

---

## 3. Identifiants & accès

### 3.1 Reddit (crawler)
1. Aller sur https://www.reddit.com/prefs/apps → **create app** → type **script**.
2. Noter le `client_id` (sous le nom de l'app) et le `client_secret`.

### 3.2 HuggingFace + Mistral-7B
1. Créer un token : https://huggingface.co/settings/tokens
2. Accepter la licence du modèle :
   https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3
3. `huggingface-cli login` (ou variable `HUGGINGFACE_TOKEN`).

### 3.3 Fichier `.env`
Copier `.env.example` → `.env` et renseigner :

```dotenv
REDDIT_CLIENT_ID=xxxxxxxx
REDDIT_CLIENT_SECRET=xxxxxxxxxxxxxxxx
REDDIT_USER_AGENT=FederatedProfiler/1.0
HUGGINGFACE_TOKEN=hf_xxxxx
```

---

## 4. Lancer le pipeline

### Option A — CLI (exécution autonome, affiche le profil)

```powershell
python scripts/run_pipeline.py --reddit spez `
  --linkedin "https://www.linkedin.com/in/xxxx/" `
  --amazon   "https://www.amazon.com/gp/profile/xxxx/"
```

Affiche le résumé JSON + le `user_hash` unifié. ⚠️ Le profil est généré dans le
process du script (RAM) : cette commande **ne peuple pas** le dashboard.

### Option B — Via l'API (peuple le dashboard)

Le pipeline doit tourner **dans le process de l'API** pour que le profil
atterrisse dans le registre RAM lu par le dashboard.

```powershell
# 1. Lancer l'API (charge le .env)
uvicorn maha_these.layer5_api.main:app --reload   # http://localhost:8000

# 2. Déclencher le pipeline (tâche de fond dans le process API)
curl -X POST http://localhost:8000/api/v1/crawl `
  -H "Content-Type: application/json" `
  -d '{"reddit_username":"spez","linkedin_url":"https://www.linkedin.com/in/xxx/","amazon_profile_url":""}'
# -> {"status":"started","job_id":"...","user_hash":"<HASH>"}

# 3. Une fois l'entraînement terminé (voir logs uvicorn), récupérer le profil
curl http://localhost:8000/api/v1/profile/<HASH>
```

Dans le dashboard (http://localhost:5173), onglet **Profil**, saisir `<HASH>`.

> Le `user_hash` est renvoyé immédiatement par `POST /crawl` ; le profil, lui,
> n'est disponible qu'à la fin de l'entraînement (plusieurs minutes selon GPU).

---

## 5. Paramétrage

Tous les hyperparamètres sont dans `config/config.yaml` :
- `lora` (r, alpha, dropout, cibles), `training` (epochs, lr, `load_in_4bit`…)
- `federated` (`algorithm`: fedavg | fedprox | secure ; `mu` ; `dp_noise_sigma`)

---

## 5bis. Campagnes expérimentales (EXP-01..05) — runner unique

Les cinq campagnes scientifiques s'enchaînent en **une seule commande**. Deux
modes :

```powershell
# Câblage sans GPU (données → fragments → métriques → MLflow → JSON).
# Chiffres NON scientifiques : valide seulement que la chaîne tient.
python scripts/run_all_experiments.py --mode smoke

# Campagne réelle : entraînement LoRA sur GPU (pile [ai] requise, cf. §2-3).
# Réglages 8 Go injectés automatiquement (batch 1, seq courte, 4-bit).
$env:HF_HUB_DISABLE_XET=1
python scripts/run_all_experiments.py --mode real --only exp_01 --epochs 1 --max-seq 128 --no-mlflow

# Validation statistique (H1/H2/H3) : N utilisateurs PAR persona (6 personas)
# -> moyenne ± écart-type + tests de Wilcoxon appariés dans le JSON.
python scripts/run_all_experiments.py --mode real --n-per-persona 2 --only exp_01,exp_02 --no-mlflow

# Options utiles (mode real) :
#   --only exp_01[,exp_03]   campagnes à exécuter (défaut : toutes)
#   --n-per-persona N        N utilisateurs par persona + tests d'hypothèses
#   --base-model <hf_id>     ex. Qwen/Qwen2.5-0.5B-Instruct (petit GPU / test rapide)
#   --epochs / --max-seq     intensité d'entraînement
#   --max-steps N            plafond de pas par fragment (validation rapide)
# Sans CUDA, le mode real bascule automatiquement en LoRA fp32 (sans 4-bit) :
# utilisable sur CPU avec un petit modèle (Qwen 0.5B ≈ 25 s/pas).
```

> **Sur 8 Go**, chaque config recharge Mistral-7B (~20 s) puis entraîne/génère.
> Mesuré sur RTX 4060 Laptop (QLoRA 4-bit, 3 epochs, batch 1, séquences de 128,
> sans gradient checkpointing, ≈ 2,8 pas/s) : **≈ 29 min par utilisateur** pour
> la campagne complète EXP-01..05 — les entraînements sont mémoïsés entre
> campagnes, la génération des profils domine. 18 utilisateurs ≈ 9 h.

### Campagne de référence (thèse) et rapport

```powershell
# 18 utilisateurs (3 par persona), toutes les campagnes, reprise possible
$env:HF_HUB_OFFLINE=1; $env:HF_HUB_DISABLE_XET=1; $env:PYTHONIOENCODING="utf-8"
python scripts/run_all_experiments.py --mode real --no-mlflow --epochs 3 `
  --grad-accum 1 --max-seq 128 --n-per-persona 3 --resume

# Interrompue (veille, arrêt) ? Relancer EXACTEMENT la même commande :
# --resume reprend après le dernier utilisateur terminé
# (reports/experiments/checkpoint_real.json).

# Une fois terminée : rapport Markdown + figures, dérivés du JSON brut
python scripts/summarize_results.py   # -> reports/experiments/RESULTS.md
python scripts/make_figures.py        # -> reports/figures/*.png|pdf
```

Le JSON de résultats enregistre sa **provenance** (commit du code, arbre
modifié ou non, GPU, commande) : un chiffre de la thèse est relié au code qui
l'a produit.

Suivre l'avancement (Git Bash) :

```bash
tail -f run.log | tr '\r' '\n' | grep --line-buffered -E "^== |^-> |train_runtime|Traceback"
nvidia-smi --query-gpu=utilization.gpu,memory.used,temperature.gpu --format=csv -l 5
```

> **Protocole d'évaluation de la voie LLM** (corrigé après la première
> campagne réelle, qui donnait 0 partout) :
> 1. **Sondage du modèle adapté** — `ProfileGenerator` interroge θ_global avec
>    les prompts système des fragments (format identique à l'entraînement) ;
>    les textes générés, qui reflètent ce que les adaptateurs LoRA ont appris,
>    alimentent la synthèse du profil JSON. Le profil reste dérivé des **seuls
>    poids** (aucune donnée brute dans le prompt).
> 2. **Parsing robuste** + repli explicite (`generation_status` =
>    `llm_json` | `fallback_keywords` | `failed`) ; la métrique
>    `generation_ok` distingue un échec de génération d'un score nul.
> 3. **Correspondance lexicale souple** (`soft_precision_at_5`,
>    `soft_ndcg_at_10`, `holdout_recall_at_10`) : un intérêt en langage naturel
>    (« Road cycling ») est pertinent s'il contient un terme de la vérité
>    terrain. Les métriques exactes restent rapportées pour traçabilité.
> 4. **Tests d'hypothèses multi-utilisateurs** (`evaluation/statistics.py`) :
>    H1 = non-infériorité fédéré vs centralisé (Wilcoxon unilatéral, marge
>    0,05) ; H2 = 3 sources > 1 ; H3 = fédéré > mono-source.
> 5. **Génération stochastique** : les sondes sont échantillonnées
>    (température 0,7), donc deux générations d'un même modèle diffèrent. Une
>    configuration = un échantillon par utilisateur ; la variance qui en
>    résulte est absorbée par le test apparié sur les utilisateurs, mais elle
>    domine EXP-05 aux faibles σ (cf. limites dans `REDACTION.md`).

- Le mode `real` s'arrête proprement (avec la marche à suivre) si `torch` /
  `transformers` / `peft` sont absents — aucune exécution partielle silencieuse.
- Les métriques sont journalisées dans **MLflow** (`mlflow ui` pour visualiser)
  et un **résumé JSON dérivé** est écrit dans `reports/experiments/`
  (métriques uniquement — jamais de données brutes ; dossier gitignoré).
- Données synthétiques reproductibles (`--seed 42`, `--user user_0` ou
  `--n-per-persona N`).

Détail des campagnes : EXP-01 (fédéré vs centralisé vs mono-source), EXP-02
(nombre de fragments), EXP-03 (qualité de recommandation), EXP-04 (rang LoRA),
EXP-05 (compromis privacy/utility, Differential Privacy).

---

## 6. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `ImportError: praw / playwright / peft` | extra non installé | `pip install -e ".[ai]"` / `".[crawl]"` |
| `OSError: ... Mistral-7B ... gated` | licence HF non acceptée | accepter la licence + `huggingface-cli login` |
| `bitsandbytes` échoue (Windows) | CUDA/4-bit non supporté | utiliser WSL2, ou `load_in_4bit: false` |
| `generation_status: fallback_keywords` fréquent | sortie LLM non-JSON (petit modèle) | normal pour Qwen 0.5B ; vérifier avec Mistral-7B |
| `generation_ok = 0` | génération vide | augmenter `--max-steps` / `--epochs`, vérifier la perte |
| `GET /profile/<hash>` → 404 | pipeline pas terminé / process séparé | attendre la fin ; utiliser l'Option B (API) |
| `all-mpnet-base-v2 is not a valid model identifier` alors que le modèle est en cache | vérification en ligne du Hub refusée (jeton expiré, réseau) | lancer l'API avec `HF_HUB_OFFLINE=1` |
| `torch.cuda.is_available()` = `False` alors que le GPU existe | process lancé dans un bac à sable / session sans accès au pilote | lancer depuis un terminal normal ; vérifier `nvidia-smi` |
| `address already in use` (8000 / 5173) | un serveur tourne déjà | réutiliser l'existant, ou l'arrêter (`Ctrl+C`) avant de relancer |

---

## 7. Recommandation seule (sans entraînement)

Pour activer uniquement les onglets **Recommandation** / **Ciblage** (moteur
content-based), `sentence-transformers` suffit — pas besoin de Mistral ni
d'entraînement :

```powershell
pip install sentence-transformers
```

Le premier appel télécharge le modèle `all-mpnet-base-v2` (~400 Mo).

Pour peupler le dashboard de **vrais profils** sans GPU ni identifiants :
`POST /api/v1/dev/reviews-profiles` (ou le bouton « Charger 50 profils réels »
de la vue d'ensemble) construit des profils depuis les avis publics Amazon
Reviews 2023. Les mots-clés y sont classés par **TF-IDF** sur la population
d'utilisateurs (nom de l'item compté double, vocabulaire = mots partagés par
au moins deux utilisateurs) ; tout reste en RAM.

---

## 8. Store de profils partagé (multi-process / multi-workers)

Par défaut, les profils vivent dans un registre RAM **local au process**
(`PROFILE_STORE_BACKEND=memory`). Le CLI et l'API ne le partagent donc pas, et
lancer l'API avec plusieurs workers casserait la cohérence.

Pour partager les profils entre le CLI, l'API et **N** workers — tout en
respectant le « no disk » — utiliser **Redis en mode RAM-only** (persistance
désactivée : ni RDB, ni AOF) :

```bash
# Lancer Redis SANS persistance (rien n'est écrit sur disque)
redis-server --save "" --appendonly no
# ...ou via Docker :
docker run --rm -p 6379:6379 redis:7 redis-server --save "" --appendonly no
```

Installer le client et activer le backend :

```powershell
pip install -e ".[redis]"
```

Dans `.env` :

```dotenv
PROFILE_STORE_BACKEND=redis
REDIS_URL=redis://localhost:6379/0
```

L'interface est identique (`ProfileStore.save/load/load_all/clear`) : aucun
autre changement de code. On peut alors lancer plusieurs workers :

```powershell
uvicorn maha_these.layer5_api.main:app --workers 4
```

> Vérifier que Redis est bien sans persistance : `redis-cli config get save`
> doit renvoyer une valeur vide, et `appendonly` doit être `no`. Ainsi aucune
> donnée n'atterrit sur disque.
