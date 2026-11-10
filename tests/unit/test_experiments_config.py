"""config/experiments.yaml (descriptif) ne doit pas dériver du code des campagnes."""

import inspect
from pathlib import Path

import yaml

from evaluation import statistics
from evaluation.experiments.exp_02_fragments import Exp02Fragments
from evaluation.experiments.exp_03_recommendation import Exp03Recommendation
from evaluation.experiments.exp_04_lora_rank import Exp04LoraRank
from evaluation.experiments.exp_05_dp import Exp05DifferentialPrivacy

CONFIG = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "config" / "experiments.yaml").read_text(
        encoding="utf-8"
    )
)


def test_grids_match_the_experiment_runners():
    assert tuple(CONFIG["exp_02_fragments"]["fragment_counts"]) == (
        Exp02Fragments.FRAGMENT_COUNTS
    )
    assert tuple(CONFIG["exp_03_recommendation"]["top_k"]) == Exp03Recommendation.TOP_K
    assert tuple(CONFIG["exp_04_lora_rank"]["lora_ranks"]) == Exp04LoraRank.LORA_RANKS
    assert (
        tuple(CONFIG["exp_05_dp"]["dp_noise_sigma"]) == Exp05DifferentialPrivacy.SIGMAS
    )


def test_statistical_protocol_matches_evaluate_hypotheses():
    defaults = inspect.signature(statistics.evaluate_hypotheses).parameters
    assert CONFIG["common"]["primary_metric"] == statistics.PRIMARY_METRIC
    assert CONFIG["common"]["alpha"] == defaults["alpha"].default
    assert (
        CONFIG["exp_01_comparison"]["non_inferiority_margin"]
        == defaults["margin"].default
    )
