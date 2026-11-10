# Maha These — Fusion Fédérée de Profils Utilisateurs + Recommandation Marketing

Système de profilage utilisateur **fédéré** (multi-plateformes, préservant la
confidentialité) et de **recommandation marketing**, développé dans le cadre
d'une thèse de doctorat (Maha Rammeh · Pr. Ahmed Hadj Kacem · ReDCAD, FSEG Sfax).

Architecture en 5 couches : crawling multi-plateformes → fragmentation fédérée
(LLM + LoRA) → agrégation (FedAvg) & profil global → moteur de recommandation
→ API REST + dashboard.

> **Principe fondateur — ne pas enregistrer les données.** Les données
> collectées ne sont **jamais** écrites sur disque (ni base, ni CSV, ni JSON,
> ni cache). Elles transitent uniquement en RAM via un `SessionBuffer` isolé
> par session, sont anonymisées immédiatement (SHA-256 + masquage PII), et
> seuls des artefacts dérivés quittent la session : les Δθ (poids LoRA) vers
> l'agrégateur fédéré, et le profil final anonymisé.

## Mise en place

1. Créer l'environnement virtuel:

```powershell
"C:/Users/Nadhir bh/AppData/Local/Programs/Python/Python311/python.exe" -m venv .venv
```

2. Activer l'environnement:

```powershell
.\.venv\Scripts\Activate.ps1
```

3. Installer les dépendances:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
```

Pour la pile IA complète, installez aussi:

```powershell
pip install -r requirements-ai.txt
```

4. Enregistrer le noyau Jupyter:

```powershell
python -m ipykernel install --user --name maha_these --display-name "Python (maha_these)"
```

5. Lancer Jupyter Lab:

```powershell
jupyter lab
```

Pour les couches spécialisées, installez les extras correspondants :

```powershell
pip install -e ".[ai]"          # LLM + LoRA + FedAvg + Sentence-BERT
pip install -e ".[crawl]"       # PRAW + Playwright + BeautifulSoup
```

Le dashboard est une application **React (Vite)** dans `frontend/` — voir
`frontend/README.md` (`npm install` puis `npm run dev`).

## Architecture (5 couches)

Le code des couches vit dans le package installable `maha_these` :

- `src/maha_these/core/` — abstractions communes : `BaseAgent`,
  `OrchestrationAgent` (Workflow Manager), modèles Pydantic, `DataAnonymizer`
  (SHA-256 + nettoyage PII), et **`SessionBuffer`** (tampon RAM isolé par
  session — aucune écriture disque).
- `src/maha_these/layer1_crawling/` — **Couche 1** : crawlers Reddit /
  LinkedIn / Amazon, `RateLimiter`, client MCP. Chaque crawler anonymise
  immédiatement puis **stream** les données dans le `SessionBuffer` (RAM).
- `src/maha_these/layer2_federated/` — **Couche 2** : prétraitement,
  fragments HuggingFace, config LoRA, `TrainerAgent`, export des Δθ.
- `src/maha_these/layer3_profile/` — **Couche 3** : `FederatedAggregator`
  (FedAvg / FedProx / Secure Aggregation + DP), `ProfileGenerator`,
  `ProfileStore` (registre RAM).
- `src/maha_these/layer4_recommendation/` — **Couche 4** : encodeur
  Sentence-BERT, content-based, LLM matching, clustering de segments.
- `src/maha_these/layer5_api/` — **Couche 5** : application FastAPI et routeurs.

Autres répertoires (racine du dépôt) :

- `config/` — `config.yaml`, `platforms.yaml`, `experiments.yaml`.
- `evaluation/` — baselines, métriques, campagnes EXP-01..05, tracking MLflow.
- `frontend/` — dashboard **React + Vite** (5 onglets) consommant l'API REST.
- `tests/` — tests unitaires (dont invariants de confidentialité) + intégration.
- `data/` — **rien n'est persisté** : données brutes ET profils générés
  vivent uniquement en RAM (`SessionBuffer` + `ProfileStore` en mémoire) et
  sont effacés en fin de session. Pour partager les profils entre process /
  workers sans disque, un backend **Redis RAM-only** est activable via
  `PROFILE_STORE_BACKEND=redis` (voir RUNBOOK §8).
- `models/` — modèle de base + poids LoRA (gitignorés — seuls artefacts disque).

### Lancer les services

```powershell
# API REST (port 8000)
uvicorn maha_these.layer5_api.main:app --reload

# Dashboard React (port 5173) — dans un autre terminal
cd frontend; npm install; npm run dev

# Tests
pytest
```

### Dashboard

| Onglet | Rôle |
|---|---|
| **Vue d'ensemble** | architecture 5 couches, indicateurs, garanties de confidentialité, chargement de 50 profils réels (avis Amazon) en un clic |
| **Profil** | registre RAM navigable, profil unifié (intérêts, professionnel, consommation), lien direct vers ses recommandations |
| **Recommandation** | Axe 1 — items réels du catalogue Amazon Reviews 2023 pour un profil (Sentence-BERT, doublons de titres écartés) |
| **Ciblage marketing** | Axe 2 — segments affinitaires d'une campagne, intérêts dominants de chaque segment, exemples prêts à l'emploi |
| **Évaluation** | dernière campagne réelle : verdicts H1/H2/H3, moyenne ± écart-type, courbes EXP-02/04/05, EXP-03 |

Thème clair/sombre, lien direct par onglet (`/#eval`), mise en page mobile.

### Statut de développement

- **Phases 0-2** (réalisées) : 5 couches câblées de bout en bout, API +
  dashboard React, moteur de recommandation actif (Sentence-BERT), FedAvg /
  FedProx / Secure Aggregation (masquage par paires) / DP.
- **Validation** : invariants de confidentialité testés (anonymisation, RAM
  only, **aucune écriture disque** sur un pipeline complet) ; pipeline ML réel
  exécuté (QLoRA Mistral-7B sur GPU 8 Go, LoRA Qwen 0.5B sur CPU).
- **Phase 3** : campagnes EXP-01..05 multi-utilisateurs avec tests de
  Wilcoxon (`scripts/run_all_experiments.py --n-per-persona N`) ; le rapport
  chiffré est **généré** depuis le JSON brut de la campagne
  (`scripts/summarize_results.py` → `reports/experiments/RESULTS.md`), les
  figures par `scripts/make_figures.py`.

État détaillé : [`ETAT_DU_PROJET.md`](ETAT_DU_PROJET.md) · exécution :
[`RUNBOOK.md`](RUNBOOK.md).
