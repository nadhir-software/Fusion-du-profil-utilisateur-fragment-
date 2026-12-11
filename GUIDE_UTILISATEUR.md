# Guide d'utilisation — Maha These

Ce guide explique comment démarrer l'application, charger des données de démonstration,
utiliser les deux moteurs de recommandation et vérifier les résultats en interface ou
via l'API.

> Toutes les commandes ci-dessous sont conçues pour Windows PowerShell.
> L'application doit tourner sur `http://127.0.0.1:8000` et le dashboard sur
> `http://127.0.0.1:5173`.

## Sommaire

1. [Démarrage rapide](#1-démarrage-rapide)
2. [Démo 1 — Charger des profils](#2-démo-1--charger-des-profils)
3. [Démo 2 — Consulter un profil](#3-démo-2--consulter-un-profil)
4. [Démo 3 — Recommander des produits](#4-démo-3--recommander-des-produits)
5. [Démo 4 — Cibler une campagne](#5-démo-4--cibler-une-campagne)
6. [Démo 5 — Lire les résultats expérimentaux](#6-démo-5--lire-les-résultats-expérimentaux)
7. [Utiliser entièrement l'interface](#7-utiliser-entièrement-linterface)
8. [Commandes utiles](#8-commandes-utiles)
9. [Arrêt et redémarrage](#9-arrêt-et-redémarrage)

---

## 1. Démarrage rapide

### Prérequis

- Python 3.11 ou 3.12
- Node.js 18 ou supérieur
- PowerShell
- Connexion Internet au premier téléchargement des dépendances ou modèles

### Premier lancement

Depuis la racine du projet :

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env

cd frontend
npm install
cd ..
```

### Terminal 1 — API

```powershell
.\.venv\Scripts\python.exe -m uvicorn maha_these.layer5_api.main:app `
  --host 127.0.0.1 --port 8000
```

Vérification :

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
```

Résultat attendu :

```json
{"status":"ok"}
```

Documentation interactive : http://127.0.0.1:8000/docs

### Terminal 2 — Dashboard

```powershell
cd frontend
npx vite --host 127.0.0.1 --port 5173
```

Dashboard : http://127.0.0.1:5173

> Pour une présentation sans connexion ni téléchargement, les démos 3 et 4 peuvent
> utiliser des résultats simulés ci-dessous. Ils sont explicitement marqués
> `FAKE_DEMO` et ne représentent aucune prédiction réelle de Sentence-BERT.
> Le mode réel reste disponible avec `sentence-transformers/all-mpnet-base-v2`
> lorsqu'une connexion, le cache HuggingFace ou le modèle local est disponible.

---

## 2. Démo 1 — Charger des profils

Cette démonstration confirme que l'API peut peupler son registre RAM.

### Option A — Profils de démonstration

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/dev/seed"
```

Résultat attendu : une réponse indiquant `status = "seeded"` et un nombre de profils.

### Option B — Profils synthétiques reproductibles

```powershell
$body = @{ count = 20; seed = 42 } | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/dev/synthetic" `
  -ContentType "application/json" `
  -Body $body
```

Cette option utilise un générateur déterministe : le même `seed` produit les
mêmes personas et données synthétiques.

### Vérifier dans l'API

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/profiles"
```

Résultat attendu :

```json
{
  "count": 20,
  "profiles": [
    {
      "user_hash": "synthetic_user_hash",
      "interests": ["..."],
      "sector": "Tech",
      "segments": ["..."],
      "platforms": ["reddit", "linkedin", "amazon"]
    }
  ]
}
```

### Confirmation dans le dashboard

1. Ouvrir `http://127.0.0.1:5173/#profil`.
2. Vérifier que le registre affiche les profils chargés.
3. Ouvrir un profil pour confirmer ses intérêts, son secteur et ses plateformes.

### Critère de réussite

- `count` est supérieur à zéro;
- chaque profil possède un `user_hash`;
- aucun texte brut n'est retourné par l'écran de synthèse;
- les profils disparaissent après redémarrage de l'API.

---

## 3. Démo 2 — Consulter un profil

Après la Démo 1, récupérer une liste de profils :

```powershell
$profiles = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/profiles"

$userHash = $profiles.profiles[0].user_hash
$userHash
```

Afficher son profil complet :

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/profile/$userHash"
```

Le résultat contient normalement :

- `interests` : centres d'intérêt;
- `needs` : besoins professionnels ou implicites;
- `professional` : secteur et compétences;
- `consumption` : préférences d'achat;
- `marketing_segments` : segments associés;
- `platforms_covered` : sources représentées;
- `profile_version` : version fédérée ou heuristique;
- `user_hash` : identifiant pseudonyme.

### Tester une absence de profil

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/profile/inconnu"
```

Résultat attendu : une erreur HTTP 404 avec `Profile not found`.

### Confirmation dans le dashboard

1. Aller dans l'onglet **Profil**.
2. Sélectionner un hash dans la liste.
3. Vérifier le radar d'intérêts et les informations professionnelles.
4. Cliquer sur le lien vers les recommandations.

### Critère de réussite

- un hash valide retourne un profil;
- un hash inconnu retourne 404;
- le profil sélectionné reste disponible lors du changement d'onglet.

---

## 4. Démo 3 — Recommander des produits

Cette démonstration peut être présentée en deux modes : réel avec Sentence-BERT,
ou simulation locale pour les supports de soutenance. Pour éviter tout téléchargement,
utiliser uniquement l'exemple simulé ci-dessous.

### Exemple simulé FAKE_DEMO — aucune exécution modèle

```json
{
  "mode": "FAKE_DEMO",
  "user_hash": "demo_alice",
  "recommendations": [
    { "item_id": "gpu", "item_name": "Carte graphique", "relevance_score": 0.91, "rank": 1 },
    { "item_id": "bike", "item_name": "Vélo carbone", "relevance_score": 0.84, "rank": 2 },
    { "item_id": "camera", "item_name": "Appareil photo", "relevance_score": 0.78, "rank": 3 }
  ],
  "disclaimer": "Scores illustratifs — aucune inférence Sentence-BERT exécutée"
}
```

L'utilisateur peut expliquer oralement que ces scores illustrent le classement
attendu d'un moteur content-based. Ils ne doivent pas être cités comme résultats
scientifiques, comparés à une baseline ou utilisés dans l'article.

### Préparation

Une fois un profil chargé :

```powershell
$profiles = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/profiles"

$userHash = $profiles.profiles[0].user_hash
```

### Option A — Catalogue Amazon réel du projet

```powershell
$body = @{ user_hash = $userHash; top_k = 10 } | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/recommend/catalog" `
  -ContentType "application/json" `
  -Body $body
```

Cette route charge le catalogue configuré dans `.env`, encode les items avec
Sentence-BERT puis retourne les résultats les plus proches du profil.

Informations du catalogue :

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/catalog/info"
```

### Option B — Catalogue fourni manuellement

```powershell
$body = @{
  user_hash = $userHash
  top_k = 5
  catalog = @(
    @{ id = "bike"; name = "Vélo carbone"; description = "Cyclisme route endurance cadence"; category = "sport" },
    @{ id = "gpu"; name = "Carte graphique"; description = "Deep learning IA programmation GPU"; category = "electronique" },
    @{ id = "knife"; name = "Couteau de cuisine"; description = "Cuisine recette ingrédients"; category = "cuisine" },
    @{ id = "book"; name = "Livre de finance"; description = "Investissement portefeuille économie"; category = "livres" }
  )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/recommend/user" `
  -ContentType "application/json" `
  -Body $body
```

### Confirmation dans le dashboard

1. Aller dans **Recommandation**.
2. Vérifier que le profil courant est sélectionné.
3. Charger les recommandations du catalogue.
4. Confirmer que les items sont ordonnés du plus pertinent au moins pertinent.

### Critère de réussite

- la requête retourne une liste non vide;
- aucune erreur de modèle Sentence-BERT n'apparaît;
- les items les mieux classés correspondent sémantiquement aux intérêts du profil;
- le nombre d'items ne dépasse pas `top_k`.

---

## 5. Démo 4 — Cibler une campagne

Cette démonstration peut être présentée avec des segments simulés afin d'éviter
Sentence-BERT, le modèle réseau et toute exécution. Les valeurs suivantes sont
strictement illustratives et doivent être identifiées comme `FAKE_DEMO`.

### Exemple simulé FAKE_DEMO — aucune exécution modèle

```json
{
  "mode": "FAKE_DEMO",
  "campaign": "Produits durables pour randonnée et cyclisme",
  "segments": [
    { "segment": "eco-conscious", "count": 4, "affinity": 0.92 },
    { "segment": "fitness-lover", "count": 5, "affinity": 0.88 },
    { "segment": "traveler", "count": 3, "affinity": 0.74 }
  ],
  "disclaimer": "Segmentation illustrative — aucun clustering ni modèle exécuté"
}
```

Cette simulation sert uniquement à présenter l'interface du ciblage. Elle ne
permet aucune conclusion sur l'efficacité réelle de la campagne.

### Exemple de campagne

```powershell
$campaign = @{
  name = "Campagne plein air"
  description = "Produits durables pour randonnée, cyclisme et activités extérieures"
  target_category = "sport"
}

$body = @{
  campaign = $campaign
  threshold = 0.5
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/recommend/campaign" `
  -ContentType "application/json" `
  -Body $body
```

Voir tous les segments présents dans le registre :

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/profiles/segments"
```

### Interpréter le seuil

- un seuil plus bas cible plus de profils;
- un seuil plus élevé exige une affinité plus forte;
- la liste dépend des profils actuellement chargés en RAM;
- cette démonstration ne constitue pas une preuve statistique d'efficacité marketing.

### Confirmation dans le dashboard

1. Aller dans **Ciblage Marketing**.
2. Choisir un exemple de campagne ou saisir une description.
3. Modifier le seuil d'affinité.
4. Vérifier les segments proposés, leurs intérêts dominants et leur volume.

### Critère de réussite

- `total_profiles_analyzed` correspond au nombre de profils du registre;
- les segments retournés sont cohérents avec la campagne;
- modifier le seuil modifie la sélection;
- une réponse valide est obtenue même avec un petit nombre de profils.

---

## 6. Démo 5 — Lire les résultats expérimentaux

Cette démonstration vérifie que l'API charge un fichier de campagne existant.

### Générer une campagne smoke

Depuis la racine :

```powershell
python scripts/run_all_experiments.py --mode smoke --n-per-persona 2
python scripts/summarize_results.py
python scripts/make_figures.py
```

> Le mode smoke vérifie le câblage du système. Ses chiffres ne sont pas présentés
> comme des résultats scientifiques réels.

### Lire la dernière campagne disponible

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/v1/evaluate/comparison"
```

La réponse peut contenir :

- `status = "computed"` : une campagne a été trouvée;
- `status = "not_computed"` : aucun fichier utilisable n'a été trouvé;
- `mode` : `real` ou `smoke`;
- `configs` : fédéré, centralisé, mono-source;
- `metrics` : moyennes des métriques;
- `std` : écarts-types;
- `hypotheses` : verdicts H1/H2/H3;
- `experiments` : données EXP-02 à EXP-05.

### Résultats disponibles dans le dépôt

Les rapports JSON sont dans `reports/experiments/`. Les figures sont dans
`reports/figures/`.

Avant toute présentation scientifique, vérifier :

- mode `real` ou `smoke`;
- nombre d'utilisateurs;
- nombres de signes statistiques;
- date de la campagne;
- valeurs exactes dans le JSON source;
- limitation des données synthétiques.

### Confirmation dans le dashboard

1. Aller dans **Évaluation**.
2. Vérifier les verdicts H1/H2/H3.
3. Consulter les courbes EXP-01 à EXP-05 disponibles.
4. Distinguer les métriques réelles des modes smoke.

### Critère de réussite

- l'endpoint ne retourne pas une liste vide après une campagne générée;
- les valeurs correspondantes sont présentes dans le JSON;
- la figure et le dashboard utilisent la même campagne;
- aucune valeur smoke n'est annoncée comme résultat réel.

---

## 7. Utiliser entièrement l'interface

### Vue d'ensemble

- Vérifier les cinq couches;
- confirmer l'indicateur API;
- charger les 50 profils réels ou les profils de démonstration;
- accéder aux autres onglets depuis les boutons rapides.

### Onglet Profil

- Parcourir les profils du registre;
- rechercher un `user_hash`;
- ouvrir les intérêts, le secteur et la consommation;
- ouvrir les recommandations du profil.

### Onglet Recommandation

- Sélectionner un profil;
- utiliser le catalogue Amazon configuré;
- vérifier les items et leurs scores;
- éviter les doublons de titres.

### Onglet Ciblage Marketing

- Décrire une campagne;
- ajuster le seuil;
- identifier les segments dominants;
- comparer plusieurs campagnes sur les mêmes profils.

### Onglet Évaluation

- Lire les moyennes et écarts-types;
- consulter les courbes;
- distinguer le mode réel du mode smoke;
- confirmer les hypothèses depuis le JSON source.

---

## 8. Commandes utiles

### Santé des services

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/profiles"
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/profiles/segments"
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/catalog/info"
```

### Lister les résultats

```powershell
Get-ChildItem reports/experiments/results_*.json |
  Sort-Object Name |
  Select-Object Name, Length
```

### Lancer les tests

```powershell
python -m pytest -q
ruff check .
black --check .
```

### Réinitialiser les profils

```powershell
Invoke-RestMethod -Method Delete `
  -Uri "http://127.0.0.1:8000/api/v1/dev/seed"
```

Cette commande vide uniquement le registre des profils en mémoire.

---

## 9. Arrêt et redémarrage

Dans chaque terminal, appuyer sur `Ctrl+C`.

Redémarrer l'API vide le registre mémoire. Les étapes suivantes sont nécessaires
après chaque redémarrage :

1. relancer l'API;
2. relancer le dashboard si nécessaire;
3. utiliser **Démo 1** pour recharger les profils;
4. refaire les démos 2 à 4 selon le besoin.

Les données brutes ne sont pas restaurées depuis le disque. Elles doivent être
reconstituées depuis les données synthétiques, les données Amazon autorisées ou
une nouvelle collecte conforme.

---

## Résumé des cinq démonstrations

| Démo | Objectif | Vérification principale | Statut |
|---|---|---|---|
| 1 | Charger des profils | `/api/v1/profiles` retourne une liste | Confirmée avec 16 profils démo |
| 2 | Lire un profil | `/api/v1/profile/{hash}` retourne les champs | Confirmée avec `demo_alice` |
| 3 | Recommander des items | `/api/v1/recommend/catalog` retourne les meilleurs items | Simulation sans modèle disponible |
| 4 | Cibler une campagne | `/api/v1/recommend/campaign` retourne des segments | Simulation sans modèle disponible |
| 5 | Consulter l'évaluation | `/api/v1/evaluate/comparison` charge les campagnes | Confirmée en mode réel |

Cette séquence permet une démonstration complète en moins de dix minutes, sans
GPU, sans identifiants Reddit et sans scraping live. Les démos 1, 2 et 5 ont été
validées contre l'API live. Les démos 3 et 4 disposent d'un mode `FAKE_DEMO`
pour la présentation, clairement séparé des résultats scientifiques réels.
