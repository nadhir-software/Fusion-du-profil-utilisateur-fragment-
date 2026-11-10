"""Tests — rapport Markdown des campagnes (scripts/summarize_results.py)."""

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "summarize_results.py"
_spec = importlib.util.spec_from_file_location("summarize_results", _SCRIPT)
summary = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(summary)


def _stat(mean, std=0.1, n=2):
    return {"mean": mean, "std": std, "n": n}


PAYLOAD = {
    "mode": "real",
    "seed": 42,
    "users": ["u0", "u1"],
    "generated_at": "2026-11-10T00:00:00+00:00",
    "hypotheses": {
        "metric": "soft_ndcg_at_10",
        "alpha": 0.05,
        "H1": {
            "n": 2,
            "mean_a": 0.9,
            "mean_b": 0.8,
            "mean_diff": 0.1,
            "p_value": 0.01,
            "margin": 0.05,
            "supported": True,
            "two_sided": {"p_value": 0.5},
        },
    },
    "results": {
        "exp_01": {
            "federated": {"soft_ndcg_at_10": _stat(0.9)},
            "centralized": {"soft_ndcg_at_10": _stat(0.8)},
        },
        "exp_04": {
            "16": {"soft_ndcg_at_10": _stat(0.7)},
            "4": {"soft_ndcg_at_10": _stat(0.6)},
        },
        "exp_05": {
            "0.0": {"utility_ndcg_at_10": _stat(0.9)},
            "0.01": {
                "utility_ndcg_at_10": _stat(0.45),
                "utility_retention": _stat(0.5),
            },
        },
        "exp_03": {"federated": {"precision_at_5": _stat(1.0, 0.0)}},
    },
}


def test_fmt_handles_summary_scalar_and_missing():
    assert summary.fmt({"mean": 0.9466, "std": 0.065}) == "0.947 ± 0.065"
    assert summary.fmt(0.5) == "0.500"
    assert summary.fmt(None) == "—" and summary.fmt({"mean": None}) == "—"


def test_render_reports_verdicts_tables_and_ordering():
    md = summary.render(PAYLOAD, "reports/experiments/results_real_x.json")

    assert "| H1 | Fédéré non inférieur au centralisé (EXP-01, marge 0.05)" in md
    assert "**soutenue**" in md and "p = 0.5000" in md  # bilatéral descriptif
    assert "| NDCG@10 (souple) | 0.900 ± 0.100 | 0.800 ± 0.100 |" in md
    assert md.index("| 4 |") < md.index("| 16 |")  # rangs en ordre numérique
    assert "Utilité conservée (vs σ = 0)" in md and "| 0.01 | 0.450" in md
    assert "| P@5 | 1.000 ± 0.000 |" in md


def test_latest_results_ignores_smoke_runs(tmp_path):
    for name in (
        "results_real_20261110T100000Z.json",
        "results_smoke_20261111T100000Z.json",
    ):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    assert summary.latest_results(tmp_path).name == "results_real_20261110T100000Z.json"
    assert summary.latest_results(tmp_path / "vide") is None
