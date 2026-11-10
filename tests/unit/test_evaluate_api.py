"""Tests — GET /evaluate/comparison : choix du fichier et format multi-utilisateurs."""

from maha_these.layer5_api.routers import evaluate


def test_latest_results_prefers_real_campaign(tmp_path, monkeypatch):
    for name in (
        "results_real_20261109T100000Z.json",
        "results_real_20261110T100000Z.json",
        "results_smoke_20261111T100000Z.json",  # plus récent mais « smoke »
    ):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(evaluate, "_RESULTS_DIR", tmp_path)

    assert evaluate._latest_results_file().name == "results_real_20261110T100000Z.json"


def test_comparison_reads_mean_std_and_other_experiments():
    payload = {
        "mode": "real",
        "users": ["u0", "u1"],
        "hypotheses": {"H1": {"supported": False}},
        "results": {
            "exp_01": {
                "federated": {"soft_ndcg_at_10": {"mean": 0.9, "std": 0.1, "n": 2}}
            },
            "exp_04": {"16": {"soft_ndcg_at_10": {"mean": 0.8, "std": 0.0, "n": 2}}},
        },
    }
    out = evaluate._to_comparison(payload)

    assert out["metrics"]["soft_ndcg_at_10"]["federated"] == 0.9
    assert out["std"]["soft_ndcg_at_10"]["federated"] == 0.1
    assert out["experiments"]["exp_04"]["metrics"]["soft_ndcg_at_10"]["16"] == 0.8
    assert out["users"] == 2 and out["hypotheses"]["H1"]["supported"] is False


def test_comparison_keeps_single_run_scalar_format():
    out = evaluate._to_comparison({"results": {"exp_01": {"federated": {"p": 0.5}}}})
    assert out["metrics"]["p"]["federated"] == 0.5 and out["std"] == {}
