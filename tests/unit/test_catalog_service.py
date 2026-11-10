"""Tests — CatalogService : un même titre (plusieurs ASIN) n'est recommandé qu'une fois."""

from maha_these.layer5_api.catalog_service import top_unique


def test_top_unique_skips_same_title_sold_under_several_asins():
    names = [
        "HGTV Magazine Print Magazine",
        "HGTV  magazine print magazine",  # autre ASIN, même titre
        "Martha Stewart Living",
        "Taste of Home",
    ]
    assert top_unique([0, 1, 2, 3], names, k=3) == [0, 2, 3]


def test_top_unique_groups_editions_of_the_same_title():
    names = [
        "HGTV Magazine All Access Print Magazine",
        "HGTV Magazine Digital Access Print Magazine",
        "Good Housekeeping All Access AR Print Magazine",
        "Print Magazine",  # que des mots d'édition : nom complet conservé
    ]
    assert top_unique([0, 1, 2, 3], names, k=4) == [0, 2, 3]


def test_top_unique_stops_at_k_and_keeps_rank_order():
    names = ["a", "b", "c", "d"]
    assert top_unique([3, 1, 0, 2], names, k=2) == [3, 1]
