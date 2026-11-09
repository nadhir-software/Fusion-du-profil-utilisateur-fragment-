"""Tests CRITIQUES — le TrainerOutput ne transporte QUE des Δθ (poids LoRA).

Vérifie l'invariant de confidentialité au niveau du modèle de données, sans
lancer un entraînement réel (pas de dépendance à la pile ML lourde).
"""

from maha_these.core.data_models import TrainerOutput


def test_trainer_output_carries_only_weights():
    """Aucun champ de données brutes / texte dans TrainerOutput."""
    output = TrainerOutput(
        agent_id="F1_reddit",
        lora_weights={"layer.q_proj": [0.1, 0.2]},
        dataset_size=100,
    )
    fields = set(output.model_dump().keys())
    assert "lora_weights" in fields
    assert "raw_data" not in fields
    assert "texts" not in fields
    assert "dataset" not in fields


def test_lora_export_roundtrip(tmp_path):
    """WeightsExporter sauvegarde puis recharge des Δθ à l'identique (torch)."""
    import pytest

    torch = pytest.importorskip("torch")
    from maha_these.layer2_federated.weights_exporter import WeightsExporter

    weights = {"w": torch.ones(4)}
    path = WeightsExporter.save(weights, tmp_path / "delta.pt")
    reloaded = WeightsExporter.load(path)
    assert torch.allclose(reloaded["w"], weights["w"])


def _tiny_peft_model():
    """Mini Llama aléatoire (aucun téléchargement) + LoRA du projet."""
    import pytest

    pytest.importorskip("peft")
    transformers = pytest.importorskip("transformers")
    from peft import get_peft_model

    from maha_these.layer2_federated.lora_config import LoRAConfigurator

    cfg = transformers.LlamaConfig(
        vocab_size=64,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        num_key_value_heads=2,
    )
    base = transformers.AutoModelForCausalLM.from_config(cfg)
    return get_peft_model(base, LoRAConfigurator({"r": 4, "lora_alpha": 8}).build())


def test_apply_loads_every_lora_tensor():
    """Régression : θ_global doit réellement atteindre le modèle.

    ``load_state_dict(strict=False)`` ignorait toutes les clés (« .default »
    manquant) : la génération utilisait le modèle de base sans adaptateur.
    """
    import torch

    from maha_these.layer2_federated.weights_exporter import WeightsExporter

    model = _tiny_peft_model()
    theta = {
        k: torch.full_like(v, 0.5) for k, v in WeightsExporter.extract(model).items()
    }
    WeightsExporter.apply(model, theta)
    reloaded = WeightsExporter.extract(model)
    assert set(reloaded) == set(theta)
    assert all(torch.equal(reloaded[k], theta[k]) for k in theta)


def test_apply_rejects_unknown_keys():
    import pytest
    import torch

    from maha_these.layer2_federated.weights_exporter import WeightsExporter

    with pytest.raises(ValueError):
        WeightsExporter.apply(_tiny_peft_model(), {"not.a.lora.key": torch.zeros(2)})
