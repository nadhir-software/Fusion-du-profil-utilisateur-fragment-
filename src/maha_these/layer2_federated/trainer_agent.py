"""TrainerAgent — entraînement LoRA local sur un fragment.

Charge le modèle de base (QLoRA 4-bit), applique LoRA, s'initialise
éventuellement avec les poids globaux (θ_global), entraîne via SFTTrainer,
puis exporte UNIQUEMENT les poids LoRA (Δθ) dans un ``TrainerOutput``.

Dépendances lourdes (transformers, peft, trl, torch) importées paresseusement
pour que le reste du package s'importe sans la pile IA installée.
"""

from __future__ import annotations

import tempfile
import time
from typing import Any

from maha_these.core.base_agent import BaseAgent
from maha_these.core.data_models import TrainerOutput
from .lora_config import DEFAULT_LORA_CFG, LoRAConfigurator
from .prompt_format import format_instruction
from .system_prompts import PROMPT_DEFAULT
from .weights_exporter import WeightsExporter


class TrainerAgent(BaseAgent):
    """Agent d'entraînement local d'un fragment fédéré."""

    def __init__(
        self,
        fragment_id: str,
        system_prompt: str,
        lora_cfg: dict[str, Any] | None = None,
        base_model_name: str = "mistralai/Mistral-7B-Instruct-v0.3",
        training_cfg: dict[str, Any] | None = None,
    ) -> None:
        self.fragment_id = fragment_id
        self.name = f"trainer_{fragment_id}"
        # prompt vide -> prompt générique, identique à celui du sondage
        self.system_prompt = system_prompt or PROMPT_DEFAULT
        self.lora_cfg = lora_cfg or dict(DEFAULT_LORA_CFG)
        self.base_model_name = base_model_name
        self.training_cfg = training_cfg or {}

    def _load_model(self, global_weights: dict | None = None):
        import torch  # imports paresseux
        from peft import get_peft_model, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, BitsAndBytesConfig

        # QLoRA : quantification 4-bit NF4 + double-quant (mémoire réduite,
        # adapté aux petits GPU type 8 Go). Calcul en fp16. Désactivable
        # (``load_in_4bit: false``) pour un LoRA classique, ex. sur CPU.
        quantize = self.training_cfg.get("load_in_4bit", True)
        bnb = None
        if quantize:
            bnb = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
            )
        model = AutoModelForCausalLM.from_pretrained(
            self.base_model_name,
            quantization_config=bnb,
            device_map="auto",
        )
        model.config.use_cache = False  # requis avec gradient checkpointing
        if quantize:
            model = prepare_model_for_kbit_training(
                model,
                use_gradient_checkpointing=self.training_cfg.get(
                    "gradient_checkpointing", True
                ),
            )
        model = get_peft_model(model, LoRAConfigurator(self.lora_cfg).build())
        if global_weights:  # initialiser avec les poids globaux (θ_global)
            WeightsExporter.apply(model, global_weights)
        return model

    def run(self, local_dataset, global_weights: dict | None = None) -> TrainerOutput:
        """Entraîne LoRA localement et renvoie Δθ (poids LoRA seuls)."""
        from peft import get_peft_model_state_dict
        from transformers import AutoTokenizer
        from trl import SFTConfig, SFTTrainer

        tokenizer = AutoTokenizer.from_pretrained(self.base_model_name)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        tokenizer.padding_side = "right"  # évite les débordements en fp16

        model = self._load_model(global_weights)
        start = time.time()

        tcfg = self.training_cfg
        system_prompt = self.system_prompt

        def formatting_func(batch):
            # batch["text"] est une liste de chaînes (map batché de trl)
            # gabarit de chat du modèle (repli [INST]) — même format au sondage
            return [
                format_instruction(tokenizer, system_prompt, t) for t in batch["text"]
            ]

        # Répertoire de travail éphémère : aucun artefact d'entraînement ne
        # subsiste sur disque (save_strategy="no" + suppression en fin de run).
        workdir = tempfile.TemporaryDirectory(prefix=f"maha_{self.fragment_id}_")
        sft = SFTConfig(
            output_dir=workdir.name,
            num_train_epochs=tcfg.get("num_train_epochs", 1),
            max_steps=tcfg.get("max_steps", -1),  # -1 = piloté par les epochs
            per_device_train_batch_size=tcfg.get("per_device_train_batch_size", 1),
            gradient_accumulation_steps=tcfg.get("gradient_accumulation_steps", 8),
            learning_rate=tcfg.get("learning_rate", 2e-4),
            fp16=tcfg.get("fp16", True),
            gradient_checkpointing=tcfg.get("gradient_checkpointing", True),
            gradient_checkpointing_kwargs={"use_reentrant": False},
            max_seq_length=tcfg.get("max_seq_length", 256),
            seed=tcfg.get("seed", 42),
            lr_scheduler_type=tcfg.get("lr_scheduler_type", "cosine"),
            warmup_ratio=tcfg.get("warmup_ratio", 0.1),
            logging_steps=5,
            save_strategy="no",
            report_to=[],
        )
        mu = float(tcfg.get("fedprox_mu", 0.0))
        trainer_cls = SFTTrainer
        if mu > 0 and global_weights:
            trainer_cls = _fedprox_trainer_cls(SFTTrainer)
        trainer = trainer_cls(
            model=model,
            args=sft,
            train_dataset=local_dataset,
            tokenizer=tokenizer,
            formatting_func=formatting_func,
        )
        if trainer_cls is not SFTTrainer:
            trainer.setup_proximal(global_weights, mu)
        try:
            trainer.train()
        finally:
            workdir.cleanup()

        log = trainer.state.log_history[-1] if trainer.state.log_history else {}
        # Δθ ramenés sur CPU pour que l'agrégation ne retienne pas la VRAM.
        weights = {
            k: v.detach().cpu() for k, v in get_peft_model_state_dict(model).items()
        }
        output = TrainerOutput(
            agent_id=self.fragment_id,
            lora_weights=weights,  # Δθ UNIQUEMENT
            dataset_size=len(local_dataset),
            training_loss=float(log.get("train_loss", 0.0)),
            training_duration_sec=time.time() - start,
        )
        # Libère le modèle + le cache CUDA : indispensable pour enchaîner
        # plusieurs entraînements sur un petit GPU (8 Go) sans OOM. On supprime
        # les références LOCALES puis on vide le cache pour rendre la VRAM.
        import gc

        import torch

        del trainer, model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        return output


def _fedprox_trainer_cls(base_cls):
    """Sous-classe de ``SFTTrainer`` ajoutant le terme proximal FedProx.

    Perte locale : L(θ) + (μ/2)·Σ‖θ_k − θ_global,k‖² sur les seuls paramètres
    LoRA entraînables (Li et al., 2020). Créée paresseusement (trl optionnel).
    """

    class FedProxTrainer(base_cls):
        def setup_proximal(self, global_weights: dict, mu: float) -> None:
            self._prox_mu = mu
            self._prox_ref = {}
            for name, param in self.model.named_parameters():
                if not param.requires_grad:
                    continue
                ref = _match_global(name, global_weights)
                if ref is not None:
                    self._prox_ref[name] = ref.detach().to(param.device, param.dtype)

        def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
            out = super().compute_loss(model, inputs, return_outputs, **kwargs)
            loss, rest = (out[0], out[1:]) if return_outputs else (out, None)
            prox = 0.0
            for name, param in model.named_parameters():
                ref = self._prox_ref.get(name)
                if ref is not None:
                    prox = prox + ((param - ref) ** 2).sum()
            loss = loss + self._prox_mu / 2 * prox
            return (loss, *rest) if return_outputs else loss

    return FedProxTrainer


def _match_global(param_name: str, global_weights: dict):
    """Retrouve dans θ_global le tenseur d'un paramètre LoRA du modèle.

    ``get_peft_model_state_dict`` retire le nom d'adaptateur (« .default ») :
    on compare donc les noms normalisés.
    """
    normalized = param_name.replace(".default", "")
    for key, value in global_weights.items():
        if key.replace(".default", "") == normalized:
            return value
    return None
