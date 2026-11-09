"""Invariant fondateur — « ne pas enregistrer les data ».

Exécute le pipeline fédéré complet (crawl synthétique → preprocess → fragments
→ entraînement → agrégation → profil → store) et vérifie qu'AUCUN fichier n'est
créé ou modifié, ni dans le répertoire de travail ni via ``open()`` en écriture.
Les étapes ML sont remplacées par des doublures (hors pile ``[ai]``).
"""

import builtins
from types import SimpleNamespace

from maha_these.core.data_models import TrainerOutput
from maha_these.core.session_buffer import SessionBuffer
from maha_these.data_generation.synthetic import (
    SyntheticAmazonCrawler,
    SyntheticLinkedInCrawler,
    SyntheticRedditCrawler,
)
from maha_these.layer3_profile.profile_store import ProfileStore
from maha_these.pipeline import FederatedProfilingPipeline


class _NoMLPipeline(FederatedProfilingPipeline):
    def _build_fragment(self, platform, texts, user_hash):
        return (texts, SimpleNamespace(fragment_id=f"F_{platform}"))

    def _train_fragment(self, fragment_id, dataset):
        return TrainerOutput(
            agent_id=fragment_id, lora_weights={"w": 1.0}, dataset_size=len(dataset)
        )

    def _aggregate(self, outputs):
        return {"w": 1.0}

    def _generate_profile(self, theta_global, user_hash, platforms):
        return {"user_hash": user_hash, "interests": ["ml"]}


def _snapshot(root):
    return {p.relative_to(root): p.stat().st_mtime_ns for p in root.rglob("*")}


def test_full_pipeline_writes_nothing_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    written = []
    real_open = builtins.open

    def guarded_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in ("w", "a", "x", "+")):
            written.append(str(file))
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guarded_open)
    ProfileStore.clear()
    before = _snapshot(tmp_path)

    pipe = _NoMLPipeline(
        {
            "reddit": SyntheticRedditCrawler(),
            "linkedin": SyntheticLinkedInCrawler(),
            "amazon": SyntheticAmazonCrawler(),
        }
    )
    result = pipe.run({"reddit": "u1", "linkedin": "u1", "amazon": "u1"})

    assert result["status"] == "success" and result["n_fragments"] == 3
    assert written == []  # aucun open() en écriture
    assert _snapshot(tmp_path) == before  # aucun fichier créé / modifié
    assert SessionBuffer._registry == {}  # RAM effacée
    # seul le profil anonymisé subsiste, en RAM, indexé par le hash unifié
    profile = ProfileStore.load(result["user_hash"])
    assert profile and "u1" not in str(profile)
    ProfileStore.clear()
