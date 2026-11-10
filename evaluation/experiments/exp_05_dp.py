"""EXP-05 — Differential Privacy (optionnel).

Fait varier l'écart-type du bruit gaussien ``sigma`` ajouté à θ_global avant
génération, et mesure le compromis **privacy / utility** : plus sigma est élevé,
plus la confidentialité augmente mais plus l'utilité (qualité du profil) risque
de baisser. Le bruit DP est appliqué dans ``BaselineConfig._aggregate`` via
``fed_cfg["dp_noise_sigma"]``.
"""

from __future__ import annotations

from typing import Any, Sequence

from evaluation.baselines import FederatedConfig
from evaluation.metrics.profile_metrics import profile_quality
from evaluation.mlflow_tracker import MLflowTracker


class Exp05DifferentialPrivacy:
    """Runner de l'expérience optionnelle EXP-05."""

    # Bruit absolu ajouté à chaque poids LoRA : les matrices A sont de l'ordre
    # de 1e-2 (init. Kaiming) et les B, nulles à l'init., restent bien plus
    # petites ; σ ≥ 0,05 noie donc entièrement le signal (utilité
    # nulle dès le premier niveau lors de la campagne du 10/11). Échelle
    # logarithmique couvrant la zone de transition + 0,05 comme borne haute.
    SIGMAS = (0.0, 0.001, 0.0025, 0.005, 0.01, 0.02, 0.05)

    def __init__(
        self,
        platform_texts: dict[str, list[str]],
        holdout: Sequence[Any],
        user_hash: str = "exp_user",
        tracker: Any | None = None,
    ) -> None:
        self.platform_texts = platform_texts
        self.holdout = holdout
        self.user_hash = user_hash
        self.tracker = tracker or MLflowTracker()

    def run(self) -> dict[float, dict[str, float]]:
        """Boucle sur les niveaux de bruit DP et mesure le compromis."""
        results: dict[float, dict[str, float]] = {}
        baseline: float | None = None  # utilité sans bruit (σ = 0)
        with self.tracker.run("EXP-05-dp"):
            for sigma in self.SIGMAS:
                config = FederatedConfig(
                    fed_cfg={"algorithm": "fedavg", "dp_noise_sigma": sigma}
                )
                profile = config.run_pipeline(self.platform_texts, self.user_hash)
                quality = profile_quality(profile, self.holdout)
                # utilité = NDCG@10 souple (profil généré en langage naturel)
                utility = quality["soft_ndcg_at_10"]
                if sigma == 0:
                    baseline = utility
                # part de l'utilité sans bruit conservée (1 = aucune perte) ;
                # l'ancien « ratio » utilité/σ dépassait 1 et n'était pas lisible
                retention = utility / baseline if sigma > 0 and baseline else None

                self.tracker.log_params({"dp_sigma": sigma})
                logged = {"utility_ndcg_at_10": utility}
                if retention is not None:
                    logged["utility_retention"] = retention
                self.tracker.log_metrics(logged)

                results[sigma] = {
                    **quality,
                    "utility_ndcg_at_10": utility,
                    "utility_retention": retention,
                }
        return results
