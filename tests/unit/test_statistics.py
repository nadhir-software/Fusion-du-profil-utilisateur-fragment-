"""Tests — agrégation multi-utilisateurs et tests d'hypothèses H1/H2/H3."""

from evaluation.statistics import evaluate_hypotheses, summarize, wilcoxon_paired


def _user(fed, cen, mono, one, three):
    m = "soft_ndcg_at_10"
    return {
        "exp_01": {
            "federated": {m: fed},
            "centralized": {m: cen},
            "mono_source": {m: mono},
        },
        "exp_02": {1: {m: one}, 3: {m: three}},
    }


def test_summarize_computes_mean_std_n():
    summary = summarize(
        [_user(0.8, 0.8, 0.4, 0.4, 0.8), _user(0.6, 0.6, 0.2, 0.2, 0.6)]
    )
    fed = summary["exp_01"]["federated"]["soft_ndcg_at_10"]
    assert round(fed["mean"], 6) == 0.7 and fed["n"] == 2 and fed["std"] > 0
    assert "3" in summary["exp_02"]  # clés normalisées en str (JSON)


def test_wilcoxon_handles_all_zero_differences():
    res = wilcoxon_paired([0.5, 0.5], [0.5, 0.5], "two-sided")
    assert res["p_value"] == 1.0 and res["mean_diff"] == 0.0


def test_hypotheses_detect_clear_effects():
    users = [
        _user(0.80 + i / 100, 0.81 + i / 100, 0.30 + i / 200, 0.30, 0.80 + i / 100)
        for i in range(12)
    ]
    hyp = evaluate_hypotheses(users)
    # écart constant -0.01 : significatif en bilatéral, mais dans la marge 0.05
    assert hyp["H1"]["supported"]
    assert hyp["H1"]["two_sided"]["p_value"] < 0.05
    assert round(hyp["H1"]["mean_diff"], 6) == -0.01
    assert hyp["H3"]["supported"] and hyp["H3"]["p_value"] < 0.05
    assert hyp["H2"]["supported"]


def test_h1_rejected_when_federated_clearly_worse():
    users = [_user(0.3 + i / 100, 0.8 + i / 100, 0.2, 0.2, 0.3) for i in range(12)]
    hyp = evaluate_hypotheses(users)
    assert not hyp["H1"]["supported"]
    assert hyp["H1"]["mean_diff"] < -0.4
