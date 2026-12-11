# Maha These

## Plateforme fédérée de profilage utilisateur, recommandation marketing et évaluation scientifique

> **Document de présentation professionnelle**  
> Doctorante : Maha Rammeh · Directeur : Pr. Ahmed Hadj Kacem · ReDCAD, FSEG Sfax  
> Version : 1.0 · Décembre 2026

[![Architecture du système](reports/figures/fig_architecture.png)](reports/figures/fig_architecture.png)

## Résumé exécutif

Maha These est un prototype de recherche visant à construire un profil utilisateur
unifié à partir de signaux provenant de plusieurs plateformes, tout en conservant
les données personnelles sur les périphériques locaux.

Le système utilise trois familles de signaux :

- **Reddit** : centres d'intérêt et communautés.
- **LinkedIn** : secteur professionnel, compétences et expériences.
- **Amazon** : préférences de consommation et habitudes d'achat.

Pour chaque source, un adaptateur LoRA est entraîné localement. Seules les mises
à jour des poids LoRA sont agrégées avec FedAvg, FedProx ou Secure Aggregation.
Le modèle global est ensuite utilisé pour produire un profil anonymisé exploité
par deux moteurs :

1. **Recommandation personnalisée** : proposer des produits correspondant à un profil.
2. **Ciblage marketing** : identifier les segments les plus pertinents pour une campagne.

Le système est livré avec une API FastAPI, un dashboard React/Vite, des campagnes
EXP-01 à EXP-05, des métriques, des tests statistiques et des figures scientifiques.

> **Principe fondateur — Privacy by Design** : aucune donnée brute utilisateur
> n'est enregistrée sur disque. Les données circulent dans une mémoire RAM isolée,
> sont anonymisées immédiatement, puis effacées à la fin de chaque session.

---

## Problématique

Les plateformes numériques produisent des informations complémentaires sur les
utilisateurs, mais leur centralisation pose plusieurs difficultés :

- risques de fuite ou d'utilisation abusive des données personnelles;
- dispersion des signaux entre plusieurs silos;
- faiblesse des profils construits à partir d'une seule plateforme;
- difficulté à expliquer et reproduire les recommandations;
- exigences croissantes de conformité au RGPD et de minimisation des données.

Maha These propose une réponse technique fondée sur l'apprentissage fédéré :
conserver les données de chaque source au plus près de leur origine, apprendre des
adaptateurs locaux, puis fusionner uniquement les poids dérivés.

## Objectifs scientifiques

Les objectifs du projet sont :

1. comparer une approche fédérée à une approche centralisée;
2. comparer une approche multi-sources à une approche mono-source;
3. analyser l'effet du nombre de fragments fédérés;
4. étudier l'effet du rang LoRA;
5. mesurer l'effet du bruit de confidentialité différentielle;
6. évaluer la qualité des recommandations;
7. garantir que les données brutes ne quittent jamais la mémoire vive;
8. fournir une démonstration reproductible via API et dashboard.

---

## Architecture globale

```mermaid
flowchart LR
    R[Reddit] --> O[OrchestrationAgent]
    L[LinkedIn] --> O
    A[Amazon] --> O

    O --> B[SessionBuffer RAM]
    B --> P[Prétraitement]
    P --> F1[Fragment F1 - Reddit]
    P --> F2[Fragment F2 - LinkedIn]
    P --> F3[Fragment F3 - Amazon]

    F1 --> T1[LoRA local]
    F2 --> T2[LoRA local]
    F3 --> T3[LoRA local]

    T1 --> D1[Delta theta 1]
    T2 --> D2[Delta theta 2]
    T3 --> D3[Delta theta 3]

    D1 --> AG[FedAvg / FedProx / Secure]
    D2 --> AG
    D3 --> AG

    AG --> M[Modele global theta]
    M --> PG[Generateur de profil]
    PG --> PS[ProfileStore RAM]

    PS --> API[API FastAPI]
    PS --> REC[Recommender Sentence-BERT]
    API --> UI[Dashboard React]
```

### Couche 1 — Collecte

La couche de collecte contient les crawlers, le limiteur de débit, l'orchestrateur
et le tampon mémoire.

| Composant | Technologie | Responsabilité |
|---|---|---|
| `RedditCrawlerAgent` | PRAW | postes publics et commentaires |
| `LinkedInCrawlerAgent` | Playwright + BeautifulSoup | profil et publications |
| `AmazonCrawlerAgent` | Playwright + BeautifulSoup | avis publics |
| `DataAnonymizer` | SHA-256, nettoyage PII | pseudonymisation immédiate |
| `SessionBuffer` | Python RAM | isolation et effacement garanti |
| `OrchestrationAgent` | agents injectables | coordination des sources |

### Couche 2 — Fragmentation fédérée

La couche 2 prépare les données locales et entraîne les adaptateurs LoRA.

| Composant | Rôle |
|---|---|
| `PreprocessorAgent` | nettoyage, normalisation et filtrage |
| `FragmentBuilder` | création des jeux locaux |
| `LoRAConfigurator` | rang, alpha, dropout et modules ciblés |
| `TrainerAgent` | entraînement local QLoRA |
| `WeightsExporter` | extraction des seuls poids LoRA Δθ |

### Couche 3 — Agrégation et profil

La couche 3 reçoit les mises à jour locales et construit le profil global.

| Méthode | Formule | Usage |
|---|---|---|
| FedAvg | Moyenne pondérée des Δθ par la taille des fragments | agrégation standard |
| FedProx | FedAvg serveur + terme proximal côté client | données hétérogènes |
| Secure | Masques additifs par paires | agrégat sans contribution individuelle en clair |
| DP | Ajout de bruit gaussien | protection expérimentale du modèle global |

> La Secure Aggregation actuelle utilise des masques reproductibles par paires.
> Elle ne couvre pas encore la tolérance aux abandons avec Shamir; elle est donc
> documentée comme prototype, pas comme solution cryptographique complète.

### Couche 4 — Recommandation

Le moteur de recommandation fournit deux axes :

- **Axe utilisateur** : profil vers catalogue;
- **Axe marketeur** : campagne vers segments ciblés.

Le texte du profil est constitué des intérêts, besoins implicites, secteur
professionnel et catégories de consommation. Il est encodé avec
`all-mpnet-base-v2`, puis comparé aux items avec une similarité cosinus.

### Couche 5 — API et dashboard

L'API expose notamment :

| Endpoint | Fonction |
|---|---|
| `GET /health` | état du service |
| `POST /api/v1/crawl` | démarrage du pipeline complet |
| `POST /api/v1/reddit/profile` | profil heuristique depuis Reddit |
| `GET /api/v1/profile/{hash}` | lecture d'un profil |
| `POST /api/v1/recommend/user` | recommandation utilisateur |
| `POST /api/v1/recommend/campaign` | ciblage marketing |
| `GET /api/v1/evaluate/comparison` | résultats d'évaluation |
| `POST /api/v1/dev/seed` | profils de démonstration |

Le dashboard React contient cinq vues : Vue d'ensemble, Profil, Recommandation,
Ciblage Marketing et Évaluation.

---

## Modèles utilisés

| Modèle | Rôle | Statut |
|---|---|---|
| Mistral-7B-Instruct-v0.3 | modèle de base pour le profilage LLM | utilisé dans les campagnes réelles |
| QLoRA 4-bit NF4 | entraînement à faible mémoire | utilisé sur GPU 8 Go |
| LoRA | adaptateurs locaux légers | implanté |
| FedAvg | agrégation centrale des Δθ | testé |
| FedProx | régularisation proximale côté client | implanté et corrigé |
| Secure Aggregation | masques additifs par paires | prototype testé |
| DP gaussienne | bruit sur θ_global | câblée, sans garantie formelle complète |
| `all-mpnet-base-v2` | embeddings profils/items | moteur actif |
| KMeans | segmentation des profils | implanté |
| Qwen2.5-0.5B-Instruct | modèle léger de test CPU/GPU | option d'évaluation |

### Pourquoi Mistral-7B

Mistral-7B a été choisi pour sa capacité de génération et sa compatibilité avec
QLoRA 4-bit. Avec une quantification NF4, un double-quant et des séquences limitées,
l'entraînement a été réalisé sur une RTX 4060 Laptop 8 Go.

### Pourquoi Sentence-BERT

`all-mpnet-base-v2` transforme le profil et les descriptions produit dans un
espace vectoriel commun. Cette approche permet :

- une recommandation sans recherche exacte de mots-clés;
- une comparaison sémantique des centres d'intérêt;
- un clustering de segments;
- une exécution locale sans appel à une API externe.

### Configuration LoRA

```yaml
r: 16
lora_alpha: 32
lora_dropout: 0.05
target_modules:
  - q_proj
  - v_proj
  - k_proj
  - o_proj
bias: none
```

La configuration est centralisée dans `config/config.yaml` et peut être modifiée
pour les expériences d'ablation.

---

## Collecte et scraping des données

### Stratégie de données

Le projet distingue trois sources de données :

1. **Crawlers réels** : implémentés pour démontrer l'intégration technique;
2. **Données synthétiques** : utilisées pour les campagnes expérimentales;
3. **Catalogue Amazon public** : utilisé pour tester la recommandation.

Cette séparation est importante : elle permet de valider l'architecture sans
transformer un démonstrateur de thèse en système de collecte réelle non autorisée.

### Reddit

Le crawler Reddit utilise PRAW et l'API officielle avec des identifiants de
compte script. Il collecte :

- jusqu'à 100 postes récents;
- jusqu'à 200 commentaires récents;
- titre, texte, subreddit, score et horodatage.

Les identifiants Reddit ne sont jamais inclus dans le code. Ils proviennent du
fichier `.env`.

### LinkedIn

Le crawler LinkedIn utilise Playwright pour le rendu et BeautifulSoup pour
l'extraction. La collecte live nécessite une session autorisée et dépend de la
structure HTML de la plateforme.

Les données implémentées restent une démonstration technique. Elles ne sont pas
utilisées comme données d'évaluation sans consentement explicite.

### Amazon

Le crawler Amazon utilise une page de profil public, Playwright et BeautifulSoup.
Il extrait les produits, catégories, notes et textes des avis publics. Amazon est
soumis aux restrictions CGU et anti-bot; la version réelle doit être limitée,
autorisée et conforme au RGPD.

### Dataset Amazon Reviews 2023

Pour la recommandation, le projet utilise le dataset public de recherche
Amazon Reviews 2023. Il ne s'agit pas d'un scraping lancé depuis l'application.
Les profils d'avis sont dérivés en mémoire à partir des interactions publiques,
avec TF-IDF sur la population, puis stockés uniquement dans `ProfileStore`.

### Pipeline de confidentialité

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant C as Crawler
    participant A as Anonymiseur
    participant B as SessionBuffer
    participant T as Trainer LoRA
    participant S as Serveur fédéré

    U->>C: Identifiant utilisateur
    C->>A: Texte brut collecté
    A->>A: SHA-256 + masquage PII
    A->>B: Texte anonymisé
    B->>T: Fragments locaux
    T->>S: Delta theta uniquement
    S->>T: Theta global
    T->>B: Génération du profil
    B-->>C: Effacement RAM
```

Les garanties mises en œuvre sont :

- aucun `open(..., 'w')` sur les données utilisateur;
- suppression du texte brut à la fin de la session;
- `TrainerOutput` contenant uniquement Δθ;
- profil indexé par `user_hash`, jamais par nom;
- profil store mémoire par défaut;
- Redis configurable uniquement en mode sans persistance disque.

---

## Pipeline étape par étape

### Étape 1 — Réception de la cible

La requête fournit les identifiants ou URL des plateformes. L'orchestrateur ignore
les plateformes sans cible.

### Étape 2 — Collecte multi-plateformes

Chaque crawler écrit ses données dans un `SessionBuffer` unique. Les données ne
sont pas centralisées sur disque.

### Étape 3 — Anonymisation

Les identités sont transformées en hash SHA-256. Les adresses, URLs, mentions,
téléphones et autres PII détectables sont nettoyés avant la persistance logique.

### Étape 4 — Prétraitement

Le texte est nettoyé, normalisé, limité et divisé en fragments selon la plateforme.
Chaque fragment porte un identifiant fédéré :

- F1_Reddit : signal d'intérêt;
- F2_LinkedIn : signal professionnel;
- F3_Amazon : signal de consommation.

### Étape 5 — Entraînement local

Chaque agent charge le modèle de base, applique les paramètres LoRA puis entraîne
uniquement les adaptateurs locaux. Un répertoire temporaire est utilisé et supprimé.

### Étape 6 — Export des poids

Le modèle brut et les textes ne sont pas envoyés au serveur. La sortie contient
uniquement les valeurs Δθ, la taille du jeu local et les métadonnées d'entraînement.

### Étape 7 — Agrégation fédérée

Les contributions sont pondérées selon leur taille locale. FedAvg produit θ_global.
FedProx ajoute le terme proximal dans la perte locale. Secure utilise des masques
dont la somme vaut zéro.

### Étape 8 — Génération du profil

Le modèle global est chargé avec les poids agrégés puis sondé pour produire un
profil JSON : intérêts, besoins, secteur professionnel, consommation et segments.

### Étape 9 — Stockage mémoire

Le profil est enregistré dans le store mémoire ou Redis RAM-only sous son hash.
Le tampon source est effacé dans tous les cas, même en cas d'exception.

### Étape 10 — Recommandation et ciblage

Les embeddings du profil sont comparés aux items du catalogue. Les profils peuvent
aussi être regroupés par KMeans pour identifier les segments d'une campagne.

---

## Protocole expérimental

Le protocole utilise 6 personas synthétiques :

- Tech / ML;
- Fitness / Cyclisme;
- Cuisine / Gastronomie;
- Finance / Investissement;
- Gaming / Technologie;
- Écologie / Plein air.

Chaque utilisateur synthétique reçoit des données provenant de trois plateformes.
La graine globale est fixée à 42 pour garantir la reproductibilité.

[![Protocole expérimental](reports/figures/fig_protocol.png)](reports/figures/fig_protocol.png)

### EXP-01 — Comparaison des architectures

Compare :

- fédéré : adaptateurs locaux + FedAvg;
- centralisé : données fusionnées dans un même entraînement;
- mono-source : Reddit uniquement.

Hypothèses :

- H1 : le fédéré n'est pas inférieur au centralisé avec une marge de 0,05;
- H3 : le fédéré multi-sources dépasse une source unique.

### EXP-02 — Nombre de fragments

Compare les configurations utilisant 1, 2 ou 3 plateformes.

Hypothèse : H2 — trois sources sont meilleures qu'une seule.

### EXP-03 — Qualité de recommandation

Compare le classement de 6 items pertinents contre 8 distracteurs pour chaque persona.

Métriques :

- Precision@K;
- NDCG@K;
- cohérence sémantique.

### EXP-04 — Rang LoRA

Compare les rangs `r ∈ {4, 8, 16, 32}`.

Objectif : mesurer le compromis entre qualité, nombre de paramètres et coût.

### EXP-05 — Confidentialité différentielle

Étudie les niveaux de bruit gaussien :

```text
0 ; 0.001 ; 0.0025 ; 0.005 ; 0.01 ; 0.02 ; 0.05
```

Cette expérience mesure la retenue d'utilité. Elle ne constitue pas à elle seule
une garantie `(ε, δ)` complète, car la configuration ne réalise pas encore
l'écrêtage et la comptabilité de budget différentielle au niveau requis.

**Remarque sur la figure du compromis confidentialité / utilité**

- L'axe horizontal représente l'écart-type `σ` du bruit gaussien ajouté aux poids
  agrégés `θ_global`. Il s'agit d'une échelle ordinale/sensibilité expérimentale,
  et non d'une valeur directe de budget de confidentialité.
- Le point `σ = 0` est la baseline sans bruit. Il sert uniquement de référence
  pour mesurer la perte d'utilité; il ne représente aucune garantie DP.
- Sur la campagne réelle disponible, le NDCG@10 souple moyen passe d'environ
  `0.942 ± 0.066` à `σ = 0` à `0.061 ± 0.098` à `σ = 0.05`. Le bruit élevé
  détruit donc nettement le signal utile.
- À mesure que `σ` augmente, la courbe doit être interprétée comme une zone de
  compromis : plus de protection potentielle mais moins de qualité de profil.
  Les barres d'écart-type montrent surtout que l'effet peut être instable avec un
  petit échantillon.
- Aucun niveau `σ` ne doit être présenté comme « privé » ou « non privé » sans
  paramètres `(ε, δ)`, seuil d'écrêtage, taille de l'échantillon, nombre de
  requêtes et mécanisme de comptabilité du budget.
- Cette figure valide donc une sensibilité empirique de l'utilité au bruit. Elle
  ne valide pas encore une implémentation complète de confidentialité différentielle.
  Pour un résultat publication-ready, il faudra ajouter la courbe ε/δ correspondante,
  le budget consommé et l'intervalle de confiance associé.

### Méthodologie statistique

Chaque utilisateur est traité comme une observation indépendante. Les comparaisons
appariées utilisent le test de Wilcoxon unilatéral. Les hypothèses utilisent une
seuil α = 0,05.

Les métriques principales sont :

- soft precision@5;
- soft recall@10;
- soft NDCG@10;
- precision@K;
- NDCG@K;
- taux de génération valide;
- silhouette des segments;
- Davies-Bouldin;
- privacy/utility ratio.

---

## Résultats obtenus

### Statut des résultats

| Résultat | Statut |
|---|---|
| Architecture 5 couches | implémentée |
| API et dashboard | actifs |
| FedAvg numérique | testé |
| Moteur Sentence-BERT | testé sur données et catalogue réels |
| Clustering de personas | réel sur profils synthétiques |
| Campagnes smoke | réussies |
| Entraînement LoRA réel | effectué sur GPU 8 Go |
| Hypothèses H1/H2/H3 | non toutes validées |
| Taux de scraping live | hors périmètre d'évaluation |

### Clustering sémantique

La séparation des personas a été évaluée dans l'espace des embeddings.

[![Clusters de personas](reports/figures/fig_persona_clusters.png)](reports/figures/fig_persona_clusters.png)

Valeurs documentées :

- silhouette = 0.74;
- Davies-Bouldin = 0.36;
- 60 profils synthétiques;
- 6 personas.

Cette séparation valide la cohérence sémantique des profils heuristiques et
Sentence-BERT, pas encore une supériorité de l'entraînement fédéré LoRA.

### Similarité entre personas

[![Matrice de similarité](reports/figures/fig_similarity_matrix.png)](reports/figures/fig_similarity_matrix.png)

La diagonale atteint environ 1.00. Les similarités hors-diagonale se situent
principalement entre 0.23 et 0.45, indiquant des personas distincts tout en
conservant quelques thèmes proches.

### Qualité de recommandation

[![Qualité de recommandation](reports/figures/fig_reco_quality.png)](reports/figures/fig_reco_quality.png)

Sur le catalogue étiqueté par persona :

- NDCG@5 = 1.00;
- P@3 = 0.89;
- P@5 = 0.56;
- classement des items pertinents en tête.

La précision@5 reste plafonnée lorsque le nombre d'items pertinents est inférieur
au nombre de recommandations demandées. Le NDCG est donc plus informatif dans ce
protocole.

### Campagne réelle LoRA

Une campagne réelle a été exécutée avec un échantillon de 6 utilisateurs issus
de plusieurs personas. Le fichier `results_real_20261110T131333Z.json` rapporte :

| Configuration | Soft NDCG@10 | Soft précision@5 |
|---|---:|---:|
| Fédéré | 0.947 ± 0.065 | 0.967 ± 0.082 |
| Centralisé | 0.920 ± 0.077 | 0.933 ± 0.103 |
| Mono-source | 0.975 ± 0.039 | 1.000 ± 0.000 |

Résultats des hypothèses :

- H1 : non validée avec p = 0.078 dans cet échantillon;
- H2 : non validée;
- H3 : non validée.

Ces résultats ne permettent pas d'affirmer qu'une troisième source améliore
la qualité sur les données synthétiques actuelles. Ils montrent au contraire que
les signaux synthétiques sont parfois redondants et que l'échantillon est trop
petit pour établir une supériorité statistique.

### Comparaison EXP-01

[![Comparaison expérimentale](reports/figures/fig_exp_comparison.png)](reports/figures/fig_exp_comparison.png)

Le graphique doit être lu avec les limites ci-dessus. Il ne remplace pas
une campagne multicentres ni une collecte conforme de données réelles.

### Effet du nombre de sources

[![Qualité selon les fragments](reports/figures/fig_fragments_quality.png)](reports/figures/fig_fragments_quality.png)

Observation : sur les données synthétiques, une source peut déjà saturer les
métriques. Cela indique que les personas sont fortement distincts, mais que les
plateformes ne sont pas suffisamment complémentaires.

---

## Forces du projet

- architecture modulaire en cinq couches;
- principe RAM-only appliqué aux données brutes;
- package Python installable avec imports paresseux;
- plusieurs algorithmes fédérés implémentés;
- analyse scientifique reproductible;
- API et dashboard opérationnels;
- tests unitaires, intégration, confidentialité et absence d'écriture disque;
- séparation explicite entre démonstration, smoke test et résultats réels;
- documentation de l'état réel du projet plutôt que promesses non vérifiées;
- dashboard responsive avec thèmes clair/sombre.

## Limites actuelles

- crawling live Reddit, LinkedIn et Amazon encore dépendant des identifiants;
- évaluation principale réalisée sur données synthétiques;
- Secure Aggregation sans tolérance aux abandons;
- DP sans comptabilité formelle epsilon/delta;
- LLM recommender encore incomplet;
- MCP Reddit/LinkedIn à brancher sur un transport réel;
- échantillons expérimentaux parfois insuffisants pour les tests statistiques;
- profils synthétiques potentiellement redondants entre plateformes;
- collecte réelle Amazon soumise aux CGU et protections anti-bot.

## Améliorations professionnelles proposées

### Court terme

- augmenter le nombre d'utilisateurs par persona;
- rendre les sources synthétiques complémentaires;
- ajouter une vraie extraction LinkedIn conforme;
- enrichir les métadonnées de traçabilité des expériences;
- générer automatiquement les rapports Markdown depuis les JSON.

### Moyen terme

- implémenter Diffie-Hellman ou un protocole sécurisé pour les masques;
- ajouter Shamir pour la tolérance aux abandons;
- intégrer epsilon/delta, écrêtage et accountant DP;
- ajouter une validation humaine des profils;
- brancher un MCP transport réel;
- rendre les expériences compatibles avec MLflow en environnement serveur.

### Long terme

- campagne multi-utilisateurs avec consentement;
- évaluation sur données longitudinales réelles;
- optimisation FLoRA, FedProx ou SCAFFOLD;
- explicabilité des recommandations;
- audit RGPD indépendant;
- déploiement Kubernetes avec Redis RAM-only.

---

## Stack technique

| Domaine | Technologies |
|---|---|
| Langage | Python 3.11/3.12 |
| API | FastAPI, Pydantic, Uvicorn |
| Frontend | React 18, Vite 5 |
| ML | PyTorch, Transformers, PEFT, TRL |
| Quantification | BitsAndBytes, NF4 4-bit |
| Embeddings | Sentence-Transformers, MPNet |
| Données | NumPy, Pandas, Polars, PyArrow |
| Statistiques | SciPy, statsmodels, Wilcoxon |
| Reco/clustering | scikit-learn, cosine similarity, KMeans |
| Crawling | PRAW, Playwright, BeautifulSoup |
| Stockage RAM | SessionBuffer, Redis optional sans persistance |
| Visualisation | Matplotlib, Seaborn, Plotly, SVG React |
| Tests | Pytest, Ruff, Black |
| Expériences | MLflow optionnel |

## Structure du dépôt

```text
maha_these/
├── src/maha_these/
│   ├── core/
│   ├── layer1_crawling/
│   ├── layer2_federated/
│   ├── layer3_profile/
│   ├── layer4_recommendation/
│   └── layer5_api/
├── evaluation/
├── frontend/
├── scripts/
├── config/
├── tests/
├── reports/
│   ├── experiments/
│   └── figures/
├── models/
└── data/
```

## Démarrage rapide

Pour une démonstration sans GPU :

```powershell
python -m pip install -e ".[dev]"
Copy-Item .env.example .env

python -m uvicorn maha_these.layer5_api.main:app --host 127.0.0.1 --port 8000
```

Dans un second terminal :

```powershell
cd frontend
npm install
npx vite --host 127.0.0.1 --port 5173
```

Puis ouvrir :

- Dashboard : http://127.0.0.1:5173
- API : http://127.0.0.1:8000
- Documentation : http://127.0.0.1:8000/docs

## Reproduction des expériences

```powershell
python scripts/run_all_experiments.py --mode smoke --n-per-persona 2
python scripts/summarize_results.py
python scripts/make_figures.py
```

Pour une campagne GPU :

```powershell
python scripts/run_all_experiments.py --mode real --n-per-persona 3 `
  --epochs 3 --grad-accum 1 --max-seq 128 --no-mlflow --resume
```

---

## Positionnement professionnel

Maha These ne doit pas être présenté comme un produit commercial final. Il s'agit
d'une plateforme de recherche reproductible qui démontre :

- comment fédérer des profils issus de plusieurs plateformes;
- comment préserver les données brutes dans une mémoire volatile;
- comment comparer des méthodes fédérées avec des baselines;
- comment relier apprentissage fédéré, recommandations et dashboard;
- comment conserver une séparation honnête entre résultats validés et travaux futurs.

Ce positionnement est plus professionnel qu'une présentation exclusivement
promotionnelle : il documente les résultats, les limites, les conditions
d'utilisation et les travaux nécessaires pour atteindre une validation réelle.

## Références du projet

- `README.md` — installation générale.
- `RUNBOOK.md` — exécution GPU et pipeline réel.
- `ETAT_DU_PROJET.md` — état vérifié des composants.
- `REDACTION.md` — plan de rédaction scientifique.
- `CAHIER_DES_CHARGES.md` — traçabilité des besoins.
- `config/experiments.yaml` — protocole expérimental.
- `reports/experiments/` — rapports machine des campagnes.
- `reports/figures/` — figures de présentation.
