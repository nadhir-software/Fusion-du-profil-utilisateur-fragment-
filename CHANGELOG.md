# Changelog

Toutes les évolutions notables du projet. Format inspiré de
[Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) ; versionnage
[SemVer](https://semver.org/lang/fr/).

## [Non publié] — Protocole v2 et dashboard

### Corrigé
- **EXP-05** : les niveaux σ ∈ {0,05 ; 0,1 ; 0,2} détruisaient toute l'utilité
  (campagne du 10/11 : 0,94 → 0,06 dès σ = 0,05), faute de calibrage sur
  l'échelle des poids LoRA → σ ∈ {0 ; 0,001 ; 0,0025 ; 0,005 ; 0,01 ; 0,02 ;
  0,05}. Le champ `ratio` (utilité / σ, > 1, illisible) devient
  `utility_retention` = utilité / utilité sans bruit.
- **EXP-03** : effet plafond — 3 items pertinents par persona plafonnaient P@5
  à 0,6 et donnaient NDCG = 1,0 à toute configuration. Catalogue porté à 6
  items par persona (dont 3 décrits sans le vocabulaire du persona) + 8
  distracteurs génériques.
- **Données LinkedIn synthétiques** : 1 seul texte par utilisateur → fragment
  non entraînable (perte bloquée à 5,15). 8 entrées (résumé + publications).
- **Onglet Évaluation** : « Internal Server Error » — le fichier choisi était le
  dernier par ordre alphabétique (`smoke` > `real`) et le format multi-
  utilisateurs `{mean, std, n}` n'était pas lu.
- **Profils issus des avis Amazon** : les intérêts affichés étaient des formules
  d'avis (« kidding », « five », « really »), des entités HTML (« quot ») ou des
  coquilles. Mots-clés désormais classés par **TF-IDF** sur la population
  d'utilisateurs (nom de l'item compté double, vocabulaire = mots partagés par
  ≥ 2 utilisateurs, stopwords scikit-learn + bruit d'avis, adverbes en « -ly »
  écartés, HTML décodé). Le chemin des données synthétiques — et donc les
  figures de la thèse — est inchangé.
- **Recommandation** : un même titre vendu sous plusieurs ASIN (durées
  d'abonnement) occupait plusieurs rangs du top-K → doublons de titres écartés.
- **Figure du protocole** : annonçait un découpage holdout 80/20 et des
  métriques (ROUGE-L, cohérence-BERT) que le protocole n'utilise pas ; elle
  décrit maintenant la vérité terrain réelle et les tests H1/H2/H3.
- **Dashboard** : un lien `#onglet` collé dans la page ouverte ne changeait pas
  d'onglet (écoute de `hashchange`) ; favicon manquante (404).

### Ajouté
- Dashboard : page « Vue d'ensemble » (architecture 5 couches, indicateurs,
  garanties de confidentialité, démarrage rapide), onglet Évaluation avec
  graphiques (moyenne ± écart-type), cartes de verdict H1/H2/H3, courbes
  EXP-02/04/05 ; bascule de thème clair/sombre ; lien direct par onglet (`#eval`).
- Dashboard : profil sélectionné partagé entre les onglets Profil et
  Recommandation (« Voir ses recommandations »), autocomplétion des hash,
  profil professionnel en champs lisibles, ciblage avec exemples cliquables et
  intérêts dominants par segment ; graphiques SVG dessinés à la largeur réelle
  (lisibles sur mobile, libellés repliés).
- API : `/evaluate/comparison` expose écarts-types, hypothèses, nombre
  d'utilisateurs et campagnes EXP-02..05.
- `scripts/summarize_results.py` : rapport Markdown (`RESULTS.md`) **généré**
  depuis le JSON brut d'une campagne — verdicts, moyenne ± écart-type — pour ne
  jamais recopier un chiffre à la main.
- `make_figures.py` : figures `fig_ablations` (EXP-02/04), `fig_dp_tradeoff`
  (EXP-05) et `fig_reco_campaign` (EXP-03), lues dans la dernière campagne
  réelle (non produites s'il n'y en a pas).
- Runner : **provenance** enregistrée dans le JSON de résultats (commit, arbre
  modifié, GPU, commande).

## [1.0.0] — 2026-11-09 — Validation scientifique

### Corrigé
- **Critique — θ_global n'était jamais appliqué.** `load_global_model` (et la
  reprise de `TrainerAgent`) chargeaient les poids LoRA par
  `model.load_state_dict(theta, strict=False)` ; or les clés issues de
  `get_peft_model_state_dict` n'ont pas le nom d'adaptateur (« .default ») →
  **192/192 tenseurs ignorés en silence** : tous les profils générés jusque-là
  provenaient du modèle de base, sans l'apport de l'entraînement fédéré.
  Corrigé par `WeightsExporter.apply` (`set_peft_model_state_dict` + erreur si
  une clé n'est pas reconnue) ; test de régression sur un mini-Llama.
- **Format de prompt spécifique au modèle** : `[INST] … [/INST]` (Mistral)
  était codé en dur ; les autres modèles (Qwen…) le lisaient comme du texte.
  Entraînement et sondage partagent désormais `prompt_format` (gabarit de chat
  du tokenizer, repli `[INST]`).
- **Évaluation de la voie LLM** : la première campagne réelle donnait 0 sur
  toutes les métriques. Trois causes corrigées :
  - `ProfileGenerator` ne promptait le modèle qu'avec le `user_hash` → il
    **sonde** désormais le modèle adapté avec les prompts des fragments (format
    identique à l'entraînement) et synthétise le profil à partir de ces
    observations générées (profil toujours dérivé des **seuls poids**) ;
  - parsing JSON fragile → extraction robuste (blocs ```json, texte autour,
    objets imbriqués) + repli explicite (`generation_status`) ;
  - correspondance **exacte** des intérêts → métriques à correspondance
    lexicale souple (`soft_precision_at_5`, `soft_ndcg_at_10`,
    `holdout_recall_at_10`) + indicateur `generation_ok`.
- **FedProx** : le serveur soustrayait le scalaire μ/2·‖θ‖² à chaque poids de
  θ_global. Le terme proximal est désormais appliqué **côté client** dans la
  perte locale (Li et al., 2020) ; l'agrégation serveur est une moyenne pondérée.
- `TrainerAgent` laissait des répertoires dans `./tmp/` → répertoire de travail
  éphémère supprimé en fin d'entraînement.

### Ajouté
- `evaluation/statistics.py` : résumé multi-utilisateurs (moyenne ± écart-type)
  et tests de Wilcoxon appariés — **H1** en non-infériorité (marge 0,05),
  **H2** (3 sources > 1), **H3** (fédéré > mono-source).
- `run_all_experiments.py` : `--n-per-persona N` (N utilisateurs par persona),
  `--max-steps`, bascule automatique en LoRA fp32 sans CUDA (validation CPU).
- `TrainerAgent` : quantification 4-bit désactivable (`load_in_4bit: false`).
- `fig_exp_comparison` lit les résultats réels (`reports/experiments/`) au lieu
  de valeurs d'exemple codées en dur.
- Test d'invariant : le pipeline complet n'écrit **aucun fichier** sur disque.
- Tests : métriques souples, parsing du générateur, statistiques, FedProx,
  sélection des utilisateurs.
- `CORS_ORIGINS` configurable ; `.pre-commit-config.yaml` ; CI : lint de
  `scripts/`, campagne smoke multi-utilisateurs, rapport de couverture.

### Modifié
- API : `on_event("startup")` (déprécié) → gestionnaire `lifespan`.
- Documentation (README, RUNBOOK, ETAT_DU_PROJET) alignée sur l'état réel ;
  portée des crawlers vs données synthétiques clarifiée.

## [0.3.0] — 2026-10-26
- Runner unique des campagnes EXP-01..05 (modes smoke / real).
- Dashboard React : composants partagés, onglets revus.
- Cahier des charges, brouillon d'article, présentation.

## [0.2.0] — 2026-07 → 2026-09
- Crawlers Reddit / LinkedIn / Amazon, store de profils (mémoire / Redis
  RAM-only), ingestion Amazon Reviews 2023, entraînement QLoRA validé sur GPU
  8 Go, Secure Aggregation par masquage, Differential Privacy.

## [0.1.0] — 2026-07-21
- Architecture de base en 5 couches, `SessionBuffer` (RAM only), anonymiseur.
