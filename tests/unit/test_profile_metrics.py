"""Tests — métriques de profil à correspondance lexicale souple."""

from evaluation.metrics.profile_metrics import (
    holdout_recall_at_k,
    precision_at_k,
    profile_quality,
    soft_match,
    soft_ndcg_at_k,
    soft_precision_at_k,
)

HOLDOUT = ["cycling", "nutrition", "machine learning", "bikes"]


def test_soft_match_accepts_phrases_containing_a_term():
    assert soft_match("Road cycling and endurance", HOLDOUT)
    assert soft_match("Sports Nutrition", HOLDOUT)  # insensible à la casse
    assert soft_match("vintage bike", HOLDOUT)  # pluriel simple « bikes »


def test_soft_match_requires_all_tokens_of_multiword_term():
    assert soft_match("applied machine learning", HOLDOUT)
    assert not soft_match("machine shop", HOLDOUT)  # « learning » absent
    assert not soft_match("", HOLDOUT)


def test_exact_metric_misses_llm_phrases_but_soft_metric_does_not():
    predicted = ["Road cycling", "Sports nutrition", "Gardening"]
    assert precision_at_k(predicted, HOLDOUT, k=3) == 0.0
    assert soft_precision_at_k(predicted, HOLDOUT, k=3) == 2 / 3


def test_soft_ndcg_rewards_relevant_items_ranked_first():
    good = soft_ndcg_at_k(["cycling", "nutrition", "gardening"], HOLDOUT, k=3)
    bad = soft_ndcg_at_k(["gardening", "nutrition", "cycling"], HOLDOUT, k=3)
    assert good > bad
    assert soft_ndcg_at_k(["cycling", "nutrition"], HOLDOUT, k=10) == 1.0
    assert soft_ndcg_at_k([], HOLDOUT, k=10) == 0.0


def test_holdout_recall_counts_covered_terms():
    assert holdout_recall_at_k(["cycling tips", "bike repair"], HOLDOUT, k=10) == 0.5


def test_profile_quality_flags_generation_failures():
    failed = profile_quality({"interests": [], "error": "json_parse_failed"}, HOLDOUT)
    assert failed["generation_ok"] == 0.0
    ok = profile_quality({"interests": ["cycling"]}, HOLDOUT)
    assert ok["generation_ok"] == 1.0
    assert ok["soft_precision_at_5"] == 1.0
