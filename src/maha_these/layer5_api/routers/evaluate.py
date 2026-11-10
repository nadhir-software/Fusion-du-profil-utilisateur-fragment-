"""GET /api/v1/evaluate/comparison — métriques comparatives des configs.

Lit le dernier résumé écrit par ``scripts/run_all_experiments.py`` dans
``reports/experiments/results_*.json`` et le transpose au format attendu par le
dashboard (onglet Évaluation). Tant qu'aucune campagne n'a tourné, renvoie une
structure vide (``status="not_computed"``).
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1", tags=["evaluate"])

# src/maha_these/layer5_api/routers/evaluate.py → remonter à la racine du dépôt
_REPO = Path(__file__).resolve().parents[4]
_RESULTS_DIR = _REPO / "reports" / "experiments"

_EMPTY = {
    "configs": ["federated", "centralized", "mono_source"],
    "metrics": {
        "precision_at_5": {},
        "ndcg_at_10": {},
        "precision_at_1": {},
    },
    "status": "not_computed",
}


def _latest_results_file() -> Path | None:
    if not _RESULTS_DIR.is_dir():
        return None
    # campagne réelle la plus récente en priorité, sinon la dernière smoke
    # (tri par horodatage : « smoke » > « real » en ordre alphabétique)
    for pattern in ("results_real_*.json", "results_*.json"):
        files = sorted(_RESULTS_DIR.glob(pattern), key=lambda p: p.stem[-16:])
        if files:
            return files[-1]
    return None


def _transpose(exp: dict) -> tuple[dict, dict]:
    """{config: {metric: v | {mean, std, n}}} -> (moyennes, écarts-types).

    Chacun au format ``{metric: {config: valeur}}`` ; les écarts-types ne sont
    présents que pour les résultats multi-utilisateurs.
    """
    means: dict[str, dict[str, float]] = {}
    stds: dict[str, dict[str, float]] = {}
    for config, config_metrics in exp.items():
        for metric, value in (config_metrics or {}).items():
            std = None
            if isinstance(value, dict):  # format multi-utilisateurs
                value, std = value.get("mean"), value.get("std")
            if value is None:
                continue
            means.setdefault(metric, {})[config] = round(float(value), 4)
            if std is not None:
                stds.setdefault(metric, {})[config] = round(float(std), 4)
    return means, stds


def _to_comparison(payload: dict) -> dict:
    """Transpose ``results.exp_01`` -> {configs, metrics[metric][config]}.

    Expose aussi les autres campagnes (``experiments``), les tests
    d'hypothèses et le nombre d'utilisateurs, pour l'onglet Évaluation.
    """
    results = payload.get("results") or {}
    exp01 = results.get("exp_01") or {}
    if not exp01:
        return _EMPTY

    metrics, std = _transpose(exp01)
    experiments = {}
    for exp_id, exp in results.items():
        if exp_id != "exp_01" and isinstance(exp, dict):
            means, stds = _transpose(exp)
            experiments[exp_id] = {"configs": list(exp), "metrics": means, "std": stds}

    return {
        "configs": list(exp01.keys()),
        "metrics": metrics,
        "std": std,
        "experiments": experiments,
        "hypotheses": payload.get("hypotheses") or {},
        "users": len(payload.get("users") or []),
        "status": "computed",
        "mode": payload.get("mode", "unknown"),
        "note": payload.get("note", ""),
        "generated_at": payload.get("generated_at", ""),
    }


@router.get("/evaluate/comparison")
async def get_comparison_metrics() -> dict:
    """Tableau comparatif fédéré vs centralisé vs mono-source (EXP-01)."""
    latest = _latest_results_file()
    if latest is None:
        return _EMPTY
    try:
        payload = json.loads(latest.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return _EMPTY
    return _to_comparison(payload)
