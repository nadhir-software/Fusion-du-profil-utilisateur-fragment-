"""Agrégation multi-utilisateurs et tests d'hypothèses (H1/H2/H3).

Les campagnes EXP-01..05 sont exécutées pour **plusieurs utilisateurs** (un ou
plusieurs par persona) ; ce module :

- résume chaque métrique par ``moyenne ± écart-type`` (``summarize``) ;
- teste les hypothèses par **test de Wilcoxon apparié** sur les utilisateurs
  (``evaluate_hypotheses``) :

  * **H1** — fédéré ≈ centralisé : test de **non-infériorité** — Wilcoxon
    unilatéral sur ``fédéré + margin`` vs ``centralisé`` ; H1 est *soutenue* si
    p < α (le fédéré n'est pas pire que le centralisé de plus de ``margin``).
    Le test bilatéral classique est aussi rapporté (``two_sided``) à titre
    descriptif — une absence de différence significative ne prouve pas
    l'équivalence.
  * **H2** — 3 sources > 1 source (EXP-02) : test unilatéral « greater ».
  * **H3** — fédéré > mono-source (EXP-01) : test unilatéral « greater ».

Pur Python + SciPy (aucune pile ML).
"""

from __future__ import annotations

import math
from statistics import mean, stdev
from typing import Any

#: Métrique principale des tests (profil généré en langage naturel).
PRIMARY_METRIC = "soft_ndcg_at_10"


def summarize(per_user: list[dict]) -> dict:
    """``{exp: {config: {metric: {mean, std, n}}}}`` sur tous les utilisateurs."""
    acc: dict = {}
    for user_results in per_user:
        for exp, by_config in user_results.items():
            for config, metrics in by_config.items():
                for metric, value in (metrics or {}).items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        acc.setdefault(exp, {}).setdefault(str(config), {}).setdefault(
                            metric, []
                        ).append(float(value))
    return {
        exp: {
            config: {
                metric: {
                    "mean": mean(values),
                    "std": stdev(values) if len(values) > 1 else 0.0,
                    "n": len(values),
                }
                for metric, values in metrics.items()
            }
            for config, metrics in by_config.items()
        }
        for exp, by_config in acc.items()
    }


def _paired(per_user: list[dict], exp: str, a: Any, b: Any, metric: str):
    xs, ys = [], []
    for user_results in per_user:
        by_config = {str(k): v for k, v in user_results.get(exp, {}).items()}
        ma, mb = by_config.get(str(a)), by_config.get(str(b))
        if ma and mb and metric in ma and metric in mb:
            xs.append(float(ma[metric]))
            ys.append(float(mb[metric]))
    return xs, ys


def wilcoxon_paired(xs: list[float], ys: list[float], alternative: str) -> dict:
    """Test de Wilcoxon apparié robuste (différences toutes nulles, petit n)."""
    n = len(xs)
    diffs = [x - y for x, y in zip(xs, ys)]
    result = {
        "n": n,
        "mean_a": mean(xs) if xs else None,
        "mean_b": mean(ys) if ys else None,
        "mean_diff": mean(diffs) if diffs else None,
        "statistic": None,
        "p_value": None,
        "alternative": alternative,
    }
    if n == 0:
        result["note"] = "aucune paire"
        return result
    if all(d == 0 for d in diffs):
        result["p_value"] = 1.0
        result["note"] = "différences toutes nulles"
        return result
    if n < 6:
        result["note"] = "n < 6 : puissance statistique insuffisante"
    from scipy.stats import wilcoxon  # import paresseux

    stat, p = wilcoxon(xs, ys, alternative=alternative, zero_method="zsplit")
    result["statistic"] = float(stat)
    result["p_value"] = float(p) if not math.isnan(p) else None
    return result


def evaluate_hypotheses(
    per_user: list[dict],
    metric: str = PRIMARY_METRIC,
    alpha: float = 0.05,
    margin: float = 0.05,
) -> dict:
    """Teste H1/H2/H3 sur ``metric`` ; renvoie test + verdict par hypothèse."""
    out: dict = {"metric": metric, "alpha": alpha}

    xs, ys = _paired(per_user, "exp_01", "federated", "centralized", metric)
    h1 = wilcoxon_paired([x + margin for x in xs], ys, "greater")
    if xs:  # moyennes rapportées sans la marge
        h1["mean_a"] = mean(xs)
        h1["mean_diff"] = mean(x - y for x, y in zip(xs, ys))
    h1["margin"] = margin
    h1["two_sided"] = wilcoxon_paired(xs, ys, "two-sided")
    h1["supported"] = h1["p_value"] is not None and h1["p_value"] < alpha
    h1["claim"] = "fédéré non inférieur au centralisé (marge %.2f)" % margin
    out["H1"] = h1

    xs, ys = _paired(per_user, "exp_02", 3, 1, metric)
    h2 = wilcoxon_paired(xs, ys, "greater")
    h2["supported"] = h2["p_value"] is not None and h2["p_value"] < alpha
    h2["claim"] = "3 sources fédérées > 1 source"
    out["H2"] = h2

    xs, ys = _paired(per_user, "exp_01", "federated", "mono_source", metric)
    h3 = wilcoxon_paired(xs, ys, "greater")
    h3["supported"] = h3["p_value"] is not None and h3["p_value"] < alpha
    h3["claim"] = "fédéré multi-sources > mono-source"
    out["H3"] = h3
    return out
