# Maha These

## Profilage utilisateur fédéré et recommandation marketing

Maha These est une application de thèse qui combine plusieurs sources utilisateur,
l'entraînement LoRA fédéré, l'agrégation des poids, la génération de profils et
les recommandations marketing. Elle a été développée par Maha Rammeh sous la
direction du Pr. Ahmed Hadj Kacem, ReDCAD, FSEG Sfax.

> Principe fondateur : les données brutes ne sont jamais enregistrées sur disque.
> Elles transitent en mémoire dans un `SessionBuffer`, sont anonymisées avec
> SHA-256 et masquage des PII, puis sont effacées à la fin de la session.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Installation depuis zéro](#installation-depuis-zéro)
- [Lancer l'application légère](#lancer-lapplication-légère)
- [Peupler le dashboard](#peupler-le-dashboard)
- [Lancer le pipeline réel](#lancer-le-pipeline-réel)
- [Lancer les campagnes expérimentales](#lancer-les-campagnes-expérimentales)
- [Tests](#tests)
- [Build du dashboard](#build-du-dashboard)
- [Variables d'environnement](#variables-denvironnement)
- [Dépannage](#dépannage)
- [Documentation associée](#documentation-associée)

## Fonctionnalités

- Collecte multi-plateformes : Reddit, LinkedIn et Amazon.
- Anonymisation immédiate et tampon RAM isolé par session.
- Fragmentation LoRA/QLoRA : un adaptateur entraîné par plateforme.
- Agrégation FedAvg, FedProx, Secure Aggregation et confidentialité différentielle.
- Génération d'un profil utilisateur unifié.
- Recommandation content-based avec Sentence-BERT.
- Segmentation marketing et ciblage de campagnes.
- API FastAPI et dashboard React/Vite.
- Campagnes scientifiques EXP-01 à EXP-05 et tests statistiques.

## Architecture

```text
Crawlers multi-plateformes
         |
         v
Anonymisation + SessionBuffer RAM
         |
         v
Prétraitement + fragments F1/F2/F3
         |
         v
Entraînement local LoRA/QLoRA
         |
         v
Poids Delta theta
         |
         v
FedAvg / FedProx / Secure Aggregation
         |
         v
Profil global anonymisé
         |
         v
API FastAPI <----> Dashboard React
         |
         v
Recommandation + ciblage marketing
```

| Couche | Emplacement | Rôle |
|---|---|---|
| Cœur | `src/maha_these/core/` | agents, Pydantic, anonymisation, RAM |
| Couche 1 | `src/maha_these/layer1_crawling/` | collecte Reddit, LinkedIn, Amazon |
| Couche 2 | `src/maha_these/layer2_federated/` | fragments, LoRA, entraînement |
| Couche 3 | `src/maha_these/layer3_profile/` | agrégation, profil, store RAM |
| Couche 4 | `src/maha_these/layer4_recommendation/` | embeddings et recommandation |
| Couche 5 | `src/maha_these/layer5_api/` | API FastAPI |
| Évaluation | `evaluation/` | métriques, baselines, expériences |
| Dashboard | `frontend/` | interface React/Vite |

## Prérequis

### Pour le mode léger : API, dashboard et recommandations

- Windows, Linux ou macOS
- Python 3.11 ou 3.12
- Node.js 18 ou supérieur
- npm
- environ 2 Go d'espace disque
- Git optionnel pour cloner le dépôt

### Pour le pipeline réel

- GPU NVIDIA recommandé : 8 Go VRAM minimum
- 16 Go RAM recommandés
- dépendances `[ai]`
- dépendances `[crawl]`
- identifiants Reddit
- token HuggingFace et licence acceptée pour Mistral-7B

## Installation depuis zéro

Ouvrir PowerShell dans le dossier du projet.

Pour installer les dépendances du mode léger, compiler le dashboard et lancer
l'API et l'interface automatiquement sous Windows, exécuter depuis la racine :

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Le script utilise Python 3.11/3.12 et Node.js 18+. Si l'un manque, il affiche
et ouvre les pages officielles de téléchargement. Les extras IA et crawling
du pipeline réel restent optionnels ; voir la section correspondante ci-dessous.

### 1. Vérifier Python et Node

```powershell
python --version
node --version
npm --version
```

Python doit être en version 3.11 ou 3.12. Node.js doit être en version 18 ou
supérieure.

### 2. Créer l'environnement virtuel Python

```powershell
python -m venv .venv
```

Si Python n'est pas reconnu, utiliser le chemin complet installé sur la machine,
par exemple :

```powershell
& "C:\Users\NOM_UTILISATEUR\AppData\Local\Programs\Python\Python311\python.exe" -m venv .venv
```

### 3. Autoriser l'environnement pour la session PowerShell

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Puis activer :

```powershell
.\.venv\Scripts\Activate.ps1
```

Le prompt doit commencer par `(.venv)`.

Si PowerShell bloque encore les scripts, activer uniquement pour la session avec :

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 4. Installer le projet de base

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Cette commande installe le package `maha_these`, les dépendances nécessaires à
l'API, les outils de test et les bibliothèques scientifiques de base.

### 5. Installer le dashboard

```powershell
cd frontend
npm install
cd ..
```

### 6. Configurer les variables d'environnement

```powershell
Copy-Item .env.example .env
```

Pour le mode léger, aucune valeur secrète n'est obligatoire. Le fichier peut
conserver les valeurs factices. Pour Reddit ou HuggingFace, renseigner les vraies
valeurs comme expliqué plus loin.

## Lancer l'application légère

Ce mode lance l'API, le dashboard et les recommandations sans crawler réel ni
entraînement GPU.

### Terminal 1 : API FastAPI

Depuis la racine du projet, environnement `.venv` activé :

```powershell
python -m uvicorn maha_these.layer5_api.main:app --host 127.0.0.1 --port 8000
```

Vérifier :

- API : http://127.0.0.1:8000
- Documentation Swagger : http://127.0.0.1:8000/docs
- Santé : http://127.0.0.1:8000/health

Réponse attendue de `/health` :

```json
{"status":"ok"}
```

### Terminal 2 : dashboard React

```powershell
cd frontend
npx vite --host 127.0.0.1 --port 5173
```

Le dashboard est disponible sur http://127.0.0.1:5173.

Alternative habituelle :

```powershell
npm run dev
```

Dans ce cas, Vite utilise normalement l'adresse http://localhost:5173.

## Peupler le dashboard

Le registre des profils est en mémoire. Il est vidé au redémarrage de l'API.

### Option A : profils de démonstration

Depuis Swagger ou PowerShell :

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/dev/seed"
```

Cette requête ajoute les profils de démonstration au registre RAM.

### Option B : profils synthétiques

```powershell
$body = @{ count = 20; seed = 42 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/dev/synthetic" `
  -ContentType "application/json" -Body $body
```

Ces profils sont reproductibles et ne proviennent d'aucun scraping réel.

### Option C : vrais profils dérivés d'avis Amazon publics

Dans le dashboard, ouvrir la Vue d'ensemble puis cliquer sur
**Charger 50 profils réels**.

Cette option télécharge/charge les données nécessaires depuis le catalogue
Amazon Reviews 2023 configuré dans `.env`. Elle ne lance aucun entraînement
LoRA et ne stocke aucune donnée brute sur disque.

## Lancer les campagnes légères

Le mode smoke vérifie le câblage complet mais ne produit pas de résultats
scientifiques.

```powershell
python scripts/run_all_experiments.py --mode smoke --n-per-persona 1
```

Les résultats dérivés sont écrits dans `reports/experiments/`.

## Lancer le pipeline réel

Le pipeline complet nécessite les extras IA et crawling.

### 1. Installer la pile IA

```powershell
python -m pip install -e ".[ai]"
```

Pour utiliser CUDA sous Windows, installer d'abord PyTorch avec CUDA 12.4 :

```powershell
python -m pip install --index-url https://download.pytorch.org/whl/cu124 "torch>=2.4,<2.7"
python -m pip install -e ".[ai]"
```

Vérifier CUDA :

```powershell
python -c "import torch; print('CUDA:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

### 2. Installer les crawlers

```powershell
python -m pip install -e ".[crawl]"
python -m playwright install chromium
```

### 3. Configurer Reddit

Créer une application Reddit de type `script`, puis renseigner `.env` :

```dotenv
REDDIT_CLIENT_ID=xxxxxxxx
REDDIT_CLIENT_SECRET=xxxxxxxxxxxxxxxx
REDDIT_USER_AGENT=FederatedProfiler/1.0
```

### 4. Configurer HuggingFace

Créer un token HuggingFace, accepter la licence du modèle Mistral-7B, puis
renseigner :

```dotenv
HUGGINGFACE_TOKEN=hf_xxxxxxxxx
```

### 5. Option A : lancer le pipeline en ligne de commande

```powershell
python scripts/run_pipeline.py --reddit votre_pseudo_reddit `
  --linkedin "https://www.linkedin.com/in/votre-profil/" `
  --amazon ""
```

Le profil n'est pas enregistré dans le registre du processus API. Cette option
affiche uniquement le résumé du script.

### 6. Option B : lancer le pipeline depuis l'API

Démarrer l'API avec `.venv` actif :

```powershell
python -m uvicorn maha_these.layer5_api.main:app --host 127.0.0.1 --port 8000
```

Puis déclencher le pipeline :

```powershell
$body = @{
  reddit_username = "votre_pseudo_reddit"
  linkedin_url = ""
  amazon_profile_url = ""
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/crawl" `
  -ContentType "application/json" -Body $body
```

L'API renvoie immédiatement un `job_id` et un `user_hash`. Le profil devient
accessible lorsque l'entraînement est terminé :

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/api/v1/profile/USER_HASH"
```

## Lancer les campagnes expérimentales

Toutes les campagnes peuvent être lancées avec le runner unique.

### Mode smoke, sans GPU

```powershell
python scripts/run_all_experiments.py --mode smoke --n-per-persona 2
```

### Mode réel, GPU disponible

```powershell
$env:HF_HUB_DISABLE_XET = "1"
python scripts/run_all_experiments.py --mode real --n-per-persona 1 `
  --only exp_01,exp_02 --epochs 1 --max-seq 128 --no-mlflow
```

### Toutes les campagnes pour une campagne de référence

```powershell
python scripts/run_all_experiments.py --mode real --n-per-persona 3 `
  --epochs 3 --grad-accum 1 --max-seq 128 --no-mlflow --resume
```

Le runner utilise les données synthétiques reproductibles. Il ne collecte pas
des comptes utilisateurs réels.

### Générer les rapports et figures

```powershell
python scripts/summarize_results.py
python scripts/make_figures.py
```

Les sorties sont écrites dans `reports/experiments/` et `reports/figures/`.

## Tests

### Tous les tests

```powershell
python -m pytest -q
```

### Tests ciblés

```powershell
python -m pytest tests/unit/test_api_endpoints.py -q
python -m pytest tests/unit/test_session_buffer.py -q
python -m pytest tests/unit/test_fedavg.py -q
```

### Qualité du code

```powershell
ruff check .
black --check .
```

## Build du dashboard

```powershell
cd frontend
npm install
npm run build
npm run preview
cd ..
```

Le build de production est généré dans `frontend/dist/`.

## Variables d'environnement

Les variables principales sont documentées dans `.env.example`.

| Variable | Défaut | Rôle |
|---|---|---|
| `REDDIT_CLIENT_ID` | vide | identifiant de l'application Reddit |
| `REDDIT_CLIENT_SECRET` | vide | secret Reddit |
| `REDDIT_USER_AGENT` | `FederatedProfiler/1.0` | identification PRAW |
| `HUGGINGFACE_TOKEN` | vide | accès au modèle HuggingFace |
| `CORS_ORIGINS` | localhost Vite | origines autorisées |
| `PROFILE_STORE_BACKEND` | `memory` | `memory` ou `redis` |
| `REDIS_URL` | `redis://localhost:6379/0` | connexion Redis |
| `DEV_SEED_ON_START` | vide | nombre de profils injectés au démarrage |
| `AMAZON_CATALOG_CATEGORY` | catégories mixtes | catalogue de recommandation |
| `AMAZON_CATALOG_LIMIT` | `1500` | limite par catégorie |

### Redis optionnel en RAM uniquement

Redis partage les profils entre plusieurs processus, mais ne doit pas persister.

```powershell
redis-server --save "" --appendonly no
$env:PROFILE_STORE_BACKEND = "redis"
$env:REDIS_URL = "redis://localhost:6379/0"
```

## Dépannage

### `No module named maha_these`

Le package n'est pas installé ou le mauvais Python est utilisé.

```powershell
python -m pip install -e ".[dev]"
python -c "import maha_these; print(maha_these.__file__)"
```

### `uvicorn` utilise un autre Python

Utiliser l'exécutable du venv directement :

```powershell
.\.venv\Scripts\python.exe -m uvicorn maha_these.layer5_api.main:app --host 127.0.0.1 --port 8000
```

### Le dashboard indique l'API déconnectée

- vérifier que l'API tourne sur le port 8000
- ouvrir http://127.0.0.1:8000/health
- vérifier `CORS_ORIGINS` dans `.env`
- redémarrer les deux processus après toute modification du `.env`

### `npm` indique que `package.json` est introuvable

Se placer dans `frontend/` :

```powershell
cd frontend
npm install
npm run dev
```

### CUDA indisponible sous Windows

Vérifier les pilotes NVIDIA et installer une compilation PyTorch compatible avec
la carte :

```powershell
python -c "import torch; print(torch.__version__, torch.version.cuda)"
python -c "import torch; print(torch.cuda.is_available())"
```

Sans GPU NVIDIA, utiliser le mode smoke, le mode CPU avec un petit modèle ou
désactiver `load_in_4bit` dans `config/config.yaml`.

### Erreur HuggingFace ou téléchargement interrompu

```powershell
$env:HF_HUB_DISABLE_XET = "1"
$env:HUGGINGFACE_TOKEN = "hf_xxxxxxxxx"
```

Accepter aussi la licence du modèle sur HuggingFace avant le premier
entraînement.

### Port déjà utilisé

API sur un autre port :

```powershell
python -m uvicorn maha_these.layer5_api.main:app --host 127.0.0.1 --port 8001
```

Dashboard sur un autre port :

```powershell
npx vite --host 127.0.0.1 --port 5174
```

Il faut alors mettre à jour les origines CORS si nécessaire.

## Documentation associée

- `ETAT_DU_PROJET.md` : état réel des modules et travaux restants.
- `RUNBOOK.md` : exécution détaillée du pipeline GPU.
- `CAHIER_DES_CHARGES.md` : traçabilité du cahier des charges.
- `REDACTION.md` : plan de rédaction de la thèse.
- `frontend/README.md` : documentation détaillée du dashboard.
- `CHANGELOG.md` : historique des modifications.
