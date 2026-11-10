# Dashboard React — Federated User Profiling

Interface React (Vite) pour l'API FastAPI. Cinq onglets : **Vue d'ensemble**,
**Profil**, **Recommandation**, **Ciblage Marketing**, **Évaluation**.

## Prérequis

- Node.js ≥ 18
- L'API FastAPI lancée en parallèle :

  ```bash
  # HF_HUB_OFFLINE=1 : utilise le modèle Sentence-BERT en cache sans
  # vérification en ligne (évite une erreur si le Hub est injoignable)
  HF_HUB_OFFLINE=1 uvicorn maha_these.layer5_api.main:app --reload   # http://localhost:8000
  ```

## Démarrer

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Le proxy Vite redirige `/api` et `/health` vers `http://localhost:8000`, donc
aucune configuration CORS n'est nécessaire en développement. (Le backend
autorise tout de même `localhost:5173` via CORS pour les setups sans proxy.)

Premier lancement : bouton **« Charger 50 profils réels »** de la vue
d'ensemble (avis publics Amazon Reviews 2023, sans GPU ni identifiants), puis
onglet Profil → « Voir ses recommandations ».

## Onglets

| Onglet | Contenu |
|---|---|
| Vue d'ensemble | architecture 5 couches, indicateurs (profils en RAM, dernière campagne), garanties de confidentialité, démarrage rapide |
| Profil | registre RAM filtrable et paginé, profil unifié (radar d'intérêts, champs professionnels, consommation), crawl Reddit réel (identifiants requis) |
| Recommandation | items réels du catalogue Amazon pour le profil sélectionné (lancées à l'arrivée), autocomplétion des hash, catalogue JSON manuel |
| Ciblage Marketing | description de campagne (exemples cliquables), seuil d'affinité, segments classés avec leurs intérêts dominants |
| Évaluation | dernière campagne réelle : verdicts H1/H2/H3, KPI moyenne ± écart-type, graphiques EXP-01..05, tableau complet |

Chaque onglet a son ancre (`/#eval`, `/#ciblage`…) : lien direct partageable.
Le profil choisi dans l'onglet Profil est conservé d'un onglet à l'autre.

## Build de production

```bash
npm run build      # génère frontend/dist/
npm run preview    # sert le build localement
```

## Structure

```
frontend/
├── index.html
├── public/favicon.svg
├── vite.config.js          # plugin React + proxy vers l'API
├── package.json
└── src/
    ├── main.jsx            # point d'entrée React
    ├── App.jsx             # shell : header, statut API, thème, onglets (ancre d'URL), profil partagé
    ├── api.js              # client fetch de l'API
    ├── styles.css          # design system + thème clair/sombre
    ├── dashboard.css       # vue d'ensemble, KPI, hypothèses, graphiques, segments
    └── components/
        ├── ui.jsx               # primitives : Icon (SVG), Spinner, Notice, EmptyState, Chips
        ├── charts.jsx           # barres groupées ± σ et courbes ± σ (SVG, infobulles)
        ├── OverviewTab.jsx
        ├── ProfileTab.jsx
        ├── RecommendationTab.jsx
        ├── TargetingTab.jsx
        ├── EvaluationTab.jsx
        ├── RadarChart.jsx        # radar SVG (sans dépendance)
        └── RecommendationCard.jsx
```

## Design

Design system maison (variables CSS), **sans librairie UI ni icônes externes** :
icônes SVG inline (`ui.jsx`), thème clair/sombre (préférence système ou bascule
manuelle mémorisée), états de chargement (spinner), vides (`EmptyState`) et
erreurs (`Notice`) unifiés, indicateur d'état de l'API en direct dans l'en-tête.

Graphiques : palette catégorielle validée (3 séries, variantes claire et
sombre), barres et courbes avec écart-type, valeurs affichées directement,
infobulle au survol ou au focus clavier. Les SVG sont dessinés à la largeur
réelle de leur conteneur : le texte reste lisible sur mobile (vérifié à 390 px,
aucun débordement horizontal).

> Rappel confidentialité : le dashboard ne fait que consommer l'API. Les
> données brutes ne sont jamais persistées (RAM only côté backend).
