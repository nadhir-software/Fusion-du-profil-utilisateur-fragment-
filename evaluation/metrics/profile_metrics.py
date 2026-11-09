"""Métriques orientées profil : Précision@K, cohérence sémantique, ROUGE-L.

Deux familles de correspondance intérêt ↔ vérité terrain :

- **exacte** (``precision_at_k``) : l'intérêt prédit doit être *identique* à un
  terme de la vérité terrain. Adaptée aux identifiants (items de catalogue).
- **lexicale souple** (``soft_*``) : un intérêt prédit (souvent une phrase
  générée par le LLM, ex. « Road cycling and endurance ») compte comme pertinent
  s'il **contient** un terme de la vérité terrain (comparaison par tokens,
  insensible à la casse, pluriels simples tolérés). C'est la métrique adaptée
  aux profils générés en langage naturel.
"""

from __future__ import annotations

import math
import re
from typing import Any, Sequence

_TOKEN_RE = re.compile(r"[a-zA-ZÀ-ÿ0-9]+")


def precision_at_k(predicted: Sequence[Any], relevant: Sequence[Any], k: int) -> float:
    """Proportion d'items pertinents parmi les K premières prédictions."""
    if k <= 0:
        return 0.0
    top_k = list(predicted)[:k]
    if not top_k:
        return 0.0
    relevant_set = set(relevant)
    hits = sum(1 for item in top_k if item in relevant_set)
    return hits / len(top_k)


def semantic_coherence(profile_text: str, source_texts: Sequence[str]) -> float:
    """Cosinus moyen entre l'embedding du profil et celui des sources.

    Mesure à quel point le profil généré reste fidèle aux données sources.
    """
    from sentence_transformers import SentenceTransformer, util  # import paresseux

    model = SentenceTransformer("all-mpnet-base-v2")
    prof_emb = model.encode(profile_text, convert_to_tensor=True)
    src_emb = model.encode(list(source_texts), convert_to_tensor=True)
    sims = util.cos_sim(prof_emb, src_emb)
    return float(sims.mean())


def rouge_l(profile_text: str, reference_text: str) -> float:
    """Score ROUGE-L (F-mesure) entre profil généré et référence."""
    from rouge_score import rouge_scorer  # import paresseux

    scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
    return scorer.score(reference_text, profile_text)["rougeL"].fmeasure


# --------------------------------------------------------------------------- #
# Correspondance lexicale souple (profils générés en langage naturel)
# --------------------------------------------------------------------------- #
def _norm_token(token: str) -> str:
    """Minuscule + pluriel simple retiré (« bikes » → « bike »)."""
    token = token.lower()
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        token = token[:-1]
    return token


def _tokens(text: Any) -> set[str]:
    return {_norm_token(t) for t in _TOKEN_RE.findall(str(text))}


def soft_match(item: Any, relevant: Sequence[Any]) -> bool:
    """Vrai si ``item`` contient (par tokens) au moins un terme pertinent.

    Un terme pertinent multi-mots (ex. « machine learning ») doit apparaître en
    entier (tous ses tokens) dans l'intérêt prédit.
    """
    item_tokens = _tokens(item)
    if not item_tokens:
        return False
    for term in relevant:
        term_tokens = _tokens(term)
        if term_tokens and term_tokens <= item_tokens:
            return True
    return False


def soft_precision_at_k(
    predicted: Sequence[Any], relevant: Sequence[Any], k: int
) -> float:
    """Précision@K avec correspondance lexicale souple (cf. ``soft_match``)."""
    if k <= 0:
        return 0.0
    top_k = list(predicted)[:k]
    if not top_k:
        return 0.0
    return sum(1 for item in top_k if soft_match(item, relevant)) / len(top_k)


def soft_ndcg_at_k(predicted: Sequence[Any], relevant: Sequence[Any], k: int) -> float:
    """NDCG@K à gains binaires, gain = ``soft_match`` (idéal = tous pertinents).

    L'idéal est calculé sur ``min(k, len(predicted))`` positions pertinentes :
    le score pénalise donc les intérêts non pertinents ET leur mauvais rang.
    """
    if k <= 0:
        return 0.0
    top_k = list(predicted)[:k]
    if not top_k:
        return 0.0
    gains = [1.0 if soft_match(item, relevant) else 0.0 for item in top_k]
    dcg = sum(g / math.log2(i + 2) for i, g in enumerate(gains))
    idcg = sum(1.0 / math.log2(i + 2) for i in range(len(top_k)))
    return dcg / idcg


def holdout_recall_at_k(
    predicted: Sequence[Any], relevant: Sequence[Any], k: int
) -> float:
    """Part des termes de la vérité terrain couverts par les K premiers intérêts."""
    relevant = [r for r in relevant if _tokens(r)]
    if k <= 0 or not relevant:
        return 0.0
    top_k = list(predicted)[:k]
    covered = sum(1 for term in relevant if any(soft_match(p, [term]) for p in top_k))
    return covered / len(relevant)


def profile_quality(profile: dict, holdout: Sequence[Any]) -> dict[str, float]:
    """Jeu de métriques commun aux campagnes EXP-01/02/04/05.

    - ``precision_at_{1,5}`` / ``ndcg_at_10`` : correspondance **exacte**
      (conservées pour la traçabilité — quasi nulles pour un LLM qui génère
      des phrases).
    - ``soft_precision_at_5`` / ``soft_ndcg_at_10`` / ``holdout_recall_at_10`` :
      correspondance **lexicale souple** — métriques principales.
    - ``generation_ok`` : 1.0 si le profil contient des intérêts exploitables,
      0.0 sinon (échec de génération / JSON invalide) — un 0 de métrique n'est
      ainsi jamais confondu avec un échec silencieux.
    """
    from .reco_metrics import ndcg_at_k  # import local (évite le cycle)

    interests = [i for i in profile.get("interests", []) if str(i).strip()]
    return {
        "precision_at_1": precision_at_k(interests, holdout, k=1),
        "precision_at_5": precision_at_k(interests, holdout, k=5),
        "ndcg_at_10": ndcg_at_k(interests, holdout, k=10),
        "soft_precision_at_5": soft_precision_at_k(interests, holdout, k=5),
        "soft_ndcg_at_10": soft_ndcg_at_k(interests, holdout, k=10),
        "holdout_recall_at_10": holdout_recall_at_k(interests, holdout, k=10),
        "generation_ok": 1.0 if interests else 0.0,
    }
