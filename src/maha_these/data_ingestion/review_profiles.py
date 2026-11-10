"""Construction de profils utilisateurs RÉELS à partir d'avis Amazon.

Pipeline conforme au principe **RAM-only** : les avis sont streamés depuis le
dataset (jamais tout en mémoire), groupés par utilisateur, puis **chaque
utilisateur est traité un à un dans un ``SessionBuffer``** (RAM) — profil
construit, buffer effacé. Seul le profil dérivé (anonymisé) subsiste.

Le profil d'un utilisateur est dérivé de ce qu'il a noté/commenté : catégories
et titres des items (via l'index catalogue) + texte de ses avis → centres
d'intérêt, habitudes de consommation.

Les mots-clés sont classés par **TF-IDF** : la fréquence documentaire est
calculée sur les utilisateurs de l'échantillon (statistique agrégée mot →
nombre d'utilisateurs, jamais persistée), si bien que les formules communes à
tous les avis (« great », « love it ») s'effacent devant ce qui distingue chacun.

Note sur le volume : ``max_records`` borne le nombre d'avis lus (échantillon
streamé). Pour un passage à l'échelle complet (571 M d'avis), on trierait les
avis par utilisateur en amont ; ici on borne pour rester léger et reproductible.
"""

from __future__ import annotations

import html
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from maha_these.core.anonymizer import DataAnonymizer
from maha_these.core.session_buffer import SessionBuffer
from maha_these.layer3_profile.heuristic_profile import (
    _STOPWORDS,
    _WORD_RE,
    REVIEW_NOISE,
    HeuristicProfileBuilder,
)

from .amazon_reviews import stream_reviews

_TAG_RE = re.compile(r"<[^>]+>")

#: Avis rédigés en anglais : liste scikit-learn (318 mots) + bruit d'avis,
#: sans « fire » / « system », qui peuvent désigner un centre d'intérêt.
REVIEW_STOPWORDS = frozenset(
    _STOPWORDS | REVIEW_NOISE | (ENGLISH_STOP_WORDS - {"fire", "system"})
)
#: Mots en « -ly » qui ne sont pas des adverbes.
_LY_NOUNS = frozenset({"family", "butterfly", "assembly", "supply", "jelly", "italy"})


def _clean(text: str) -> str:
    """Texte d'avis brut → texte lisible (entités HTML décodées, balises ôtées)."""
    return _TAG_RE.sub(" ", html.unescape(text or ""))


def _review_text(review: dict, catalog_index: dict[str, dict[str, Any]]) -> str:
    """Nom de l'item (compté deux fois : signal d'intérêt le plus net, sans
    coquille) + titre + texte de l'avis."""
    name = catalog_index.get(review["parent_asin"], {}).get("name", "")
    title, text = review.get("title", ""), review.get("text", "")
    return _clean(f"{name} {name} {title} {text}").strip()


def _is_candidate(word: str) -> bool:
    """Mot porteur d'intérêt : hors stopwords et hors adverbe en « -ly »."""
    if word in REVIEW_STOPWORDS:
        return False
    return not (word.endswith("ly") and len(word) >= 5 and word not in _LY_NOUNS)


def _idf(token_sets: list[set[str]], min_df: int = 2) -> dict[str, float]:
    """IDF lissé (formule scikit-learn) : ``ln((1 + N) / (1 + df)) + 1``.

    Seuls les mots employés par au moins ``min_df`` utilisateurs forment le
    vocabulaire : coquilles et mots isolés n'y entrent pas.
    """
    df = Counter(token for tokens in token_sets for token in tokens)
    n = len(token_sets)
    return {
        token: math.log((1 + n) / (1 + count)) + 1
        for token, count in df.items()
        if count >= min_df
    }


def build_profiles_from_reviews(
    reviews_path: str | Path,
    catalog_index: dict[str, dict[str, Any]] | None = None,
    max_records: int = 200_000,
    max_users: int = 100,
    min_reviews: int = 3,
) -> list[dict[str, Any]]:
    """Construit des profils réels à partir des avis (streamé, RAM par user).

    Args:
        reviews_path: fichier JSONL d'avis (``download_reviews``).
        catalog_index: ``{parent_asin: {"name", "category"}}`` pour enrichir.
        max_records: nombre max d'avis lus (borne mémoire).
        max_users: nombre max de profils produits.
        min_reviews: nombre min d'avis pour retenir un utilisateur.

    Returns:
        Liste de profils (mêmes champs que ``HeuristicProfileBuilder.build``).
    """
    catalog_index = catalog_index or {}
    anonymizer = DataAnonymizer()

    # 1) grouper les avis par utilisateur (borné par max_records)
    by_user: dict[str, list[dict]] = defaultdict(list)
    for review in stream_reviews(reviews_path, max_records=max_records):
        if review["user_id"]:
            by_user[review["user_id"]].append(review)
    eligible = {u: r for u, r in by_user.items() if len(r) >= min_reviews}

    # 2) fréquence documentaire sur les utilisateurs retenus (agrégat en RAM)
    idf = _idf(
        [
            {
                w
                for r in reviews
                for w in _WORD_RE.findall(_review_text(r, catalog_index).lower())
                if _is_candidate(w)
            }
            for reviews in eligible.values()
        ]
    )
    # population trop petite (aucun mot partagé) : l'IDF n'a pas de sens →
    # classement par fréquence (idf=None)
    builder = HeuristicProfileBuilder(idf=idf or None, extra_stopwords=REVIEW_STOPWORDS)

    # 3) un utilisateur à la fois en RAM → profil → effacement
    profiles: list[dict[str, Any]] = []
    for user_id, reviews in eligible.items():
        with SessionBuffer() as buf:  # RAM only, vidé à la sortie du bloc
            session_reviews = [
                {
                    "product": catalog_index.get(r["parent_asin"], {}).get("name")
                    or r["title"]
                    or "item",
                    "category": catalog_index.get(r["parent_asin"], {}).get(
                        "category", "Amazon"
                    ),
                    "text": _review_text(r, catalog_index),
                }
                for r in reviews
            ]
            data = anonymizer.anonymize(
                {"username": user_id, "reviews": session_reviews}
            )
            buf.write("amazon", data)
            profiles.append(builder.build(buf.read("amazon"), data["user_hash"]))
        if len(profiles) >= max_users:
            break
    return profiles
