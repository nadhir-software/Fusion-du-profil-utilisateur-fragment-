"""Tests HeuristicProfileBuilder — profil dérivé des signaux Reddit (sans LLM)."""

from maha_these.layer3_profile.heuristic_profile import HeuristicProfileBuilder

SESSION_DATA = {
    "user_hash": "h1",
    "posts": [
        {
            "title": "Best machine learning framework",
            "body": "pytorch tensorflow comparison",
            "subreddit": "MachineLearning",
        }
    ],
    "comments": [
        {"body": "cycling is great exercise", "subreddit": "cycling"},
        {"body": "more machine learning stuff", "subreddit": "MachineLearning"},
    ],
}


def test_build_extracts_subreddits_and_keywords():
    profile = HeuristicProfileBuilder().build(SESSION_DATA, "h1")

    assert profile["user_hash"] == "h1"
    assert profile["profile_version"] == "heuristic"
    assert profile["platforms_covered"] == ["reddit"]

    # subreddit le plus fréquent en tête des intérêts et des segments
    assert "MachineLearning" in profile["interests"]
    assert "MachineLearning" in profile["marketing_segments"]

    # mots-clés extraits (stopwords filtrés, 'machine'/'learning'/'pytorch')
    assert any(kw in profile["interests"] for kw in ("machine", "learning", "pytorch"))
    # les stopwords ne doivent pas apparaître
    assert "the" not in profile["interests"]
    assert "and" not in profile["interests"]


def test_build_handles_empty_data():
    profile = HeuristicProfileBuilder().build({"user_hash": "h2"}, "h2")
    assert profile["interests"] == []
    assert profile["marketing_segments"] == []
    assert profile["platforms_covered"] == ["reddit"]


def test_build_multiplatform():
    data = {
        "user_hash": "h3",
        "posts": [
            {
                "title": "cycling training",
                "body": "endurance ride",
                "subreddit": "cycling",
            }
        ],
        "reviews": [{"category": "sports", "text": "running shoes comfortable"}],
        "profile": [{"headline": "Coach sportif", "text": "nutrition coaching"}],
        "skills": [{"name": "Coaching"}, {"name": "Nutrition"}],
    }
    profile = HeuristicProfileBuilder().build(data, "h3")

    assert set(profile["platforms_covered"]) == {"reddit", "amazon", "linkedin"}
    assert "sports" in profile["consumption"]["preferred_categories"]
    assert profile["professional"]["headline"] == "Coach sportif"
    assert "Coaching" in profile["professional"]["skills"]
    assert "cycling" in profile["interests"]


def test_idf_ranking_demotes_words_everyone_uses():
    # « magazine »-like : employé partout → idf faible ; « recipes » : distinctif
    data = {"reviews": [{"text": "lovely lovely lovely recipes"}]}
    idf = {"lovely": 1.0, "recipes": 4.0}

    by_freq = HeuristicProfileBuilder().build(data, "h")["interests"]
    by_tfidf = HeuristicProfileBuilder(idf=idf).build(data, "h")["interests"]

    assert by_freq[0] == "lovely"  # 3 occurrences
    assert by_tfidf[0] == "recipes"  # 1 × 4.0 > 3 × 1.0


def test_idf_defines_vocabulary_and_extra_stopwords_apply():
    data = {"reviews": [{"text": "gteat tea tea kidding"}]}
    profile = HeuristicProfileBuilder(
        idf={"tea": 2.0, "kidding": 2.0}, extra_stopwords={"kidding"}
    ).build(data, "h")

    # coquille hors vocabulaire + stopword additionnel écartés
    assert profile["interests"] == ["tea"]
