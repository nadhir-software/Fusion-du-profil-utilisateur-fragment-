"""ProfileGenerator — génération du profil global par inférence LLM.

À partir du modèle de base + θ_global (poids LoRA agrégés), génère un profil
JSON structuré pour un ``user_hash``. Ne stocke jamais l'identité réelle.
L'inférence (transformers) est importée paresseusement.

Génération en deux temps (le profil n'est dérivé QUE des poids, jamais des
données brutes) :

1. **Sondage** (``probe``) : le modèle adapté est interrogé avec les prompts
   système des fragments — exactement le format vu à l'entraînement (gabarit
   de chat du tokenizer, cf. ``prompt_format``). Les adaptateurs LoRA ayant appris à continuer
   ces prompts avec le comportement de l'utilisateur, les textes générés
   reflètent ce que θ_global a appris.
2. **Synthèse** : ces observations générées sont fournies au LLM qui produit le
   profil JSON. Si le JSON est invalide, un repli explicite extrait des
   mots-clés des observations (``generation_status = "fallback_keywords"``) —
   jamais d'échec silencieux.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Sequence

from maha_these.layer2_federated.prompt_format import format_instruction
from maha_these.layer2_federated.system_prompts import PROMPT_DEFAULT

SYSTEM_PROMPT = """Tu es expert en profilage utilisateur.
À partir des patterns comportementaux appris sur plusieurs plateformes (forums,
réseau professionnel, e-commerce), génère un profil unifié structuré couvrant :
centres d'intérêt, besoins implicites, profil professionnel, habitudes de
consommation, segments marketing. Réponds UNIQUEMENT en JSON valide."""

#: Gabarit de sortie imposé au LLM (clés alignées sur ``USER_PROFILE_SCHEMA``).
JSON_TEMPLATE = (
    '{"interests": ["mot-clé", "..."], '
    '"needs": {"implicit": ["..."], "explicit": ["..."]}, '
    '"professional": {"sector": "", "skills": ["..."], "seniority": ""}, '
    '"consumption": {"preferred_categories": ["..."], "price_sensitivity": ""}, '
    '"marketing_segments": ["..."]}'
)

_FENCE_RE = re.compile(r"```(?:json)?", re.IGNORECASE)


class ProfileGenerator:
    """Génère un profil unifié via inférence LLM."""

    def __init__(
        self,
        system_prompt: str = SYSTEM_PROMPT,
        n_probes: int = 2,
        probe_tokens: int = 96,
    ) -> None:
        self.system_prompt = system_prompt
        self.n_probes = n_probes  # échantillons par prompt de fragment
        self.probe_tokens = probe_tokens

    # ------------------------------------------------------------------ #
    # Entrée principale
    # ------------------------------------------------------------------ #
    def generate(
        self,
        model,
        tokenizer,
        user_hash: str,
        probe_prompts: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Génère et parse le profil JSON pour ``user_hash``.

        Args:
            probe_prompts: prompts système des fragments entraînés. S'ils sont
                fournis, le modèle adapté est sondé (étape 1) et ses
                observations alimentent la synthèse (étape 2).
        """
        observations = self.probe(model, tokenizer, probe_prompts or [])
        prompt = format_instruction(
            tokenizer, self._synthesis_prompt(user_hash, observations)
        )
        # Synthèse avec l'adaptateur DÉSACTIVÉ : θ_global a appris à « parler
        # comme l'utilisateur » et ne suit plus les consignes de format ; le
        # modèle instruct de base, lui, structure les observations en JSON.
        with self._adapter_disabled(model):
            raw = self._complete(model, tokenizer, prompt, max_new_tokens=384)
        return self._parse(raw, user_hash, observations)

    @staticmethod
    def _adapter_disabled(model):
        """``model.disable_adapter()`` pour un modèle PEFT, sinon contexte neutre."""
        import contextlib

        disable = getattr(model, "disable_adapter", None)
        return disable() if callable(disable) else contextlib.nullcontext()

    # ------------------------------------------------------------------ #
    # Étapes
    # ------------------------------------------------------------------ #
    def probe(self, model, tokenizer, prompts: Sequence[str]) -> list[str]:
        """Interroge le modèle adapté avec les prompts d'entraînement des fragments."""
        observations = []
        for prompt in prompts:
            # même consigne ET même gabarit qu'à l'entraînement (TrainerAgent)
            formatted = format_instruction(tokenizer, prompt or PROMPT_DEFAULT)
            for _ in range(self.n_probes):
                text = self._complete(
                    model,
                    tokenizer,
                    formatted,
                    max_new_tokens=self.probe_tokens,
                    temperature=0.7,
                )
                if text.strip():
                    observations.append(text.strip())
        return observations

    def _synthesis_prompt(self, user_hash: str, observations: Sequence[str]) -> str:
        parts = [self.system_prompt]
        if observations:
            joined = "\n".join(f"- {o[:300]}" for o in observations)
            parts.append(
                "Comportements appris par le modèle fédéré (textes générés à "
                f"partir des poids, aucune donnée brute) :\n{joined}"
            )
        parts.append(
            f"Format attendu : {JSON_TEMPLATE}\n"
            "« interests » = 5 à 10 mots-clés courts, du plus au moins marqué.\n"
            f"Génère le profil pour user:{user_hash}"
        )
        return "\n".join(parts)

    def _complete(
        self,
        model,
        tokenizer,
        prompt: str,
        max_new_tokens: int,
        temperature: float = 0.1,
    ) -> str:
        """Génère une complétion et renvoie UNIQUEMENT les nouveaux tokens."""
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            do_sample=True,
            pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
        )
        new_tokens = outputs[0][inputs["input_ids"].shape[-1] :]
        return tokenizer.decode(new_tokens, skip_special_tokens=True)

    # ------------------------------------------------------------------ #
    # Parsing robuste
    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_json(text: str) -> dict | None:
        """Premier objet JSON équilibré du texte (tolère ```json et texte autour)."""
        text = _FENCE_RE.sub("", text)
        start = text.find("{")
        while start != -1:
            depth, in_str, escape = 0, False, False
            for i in range(start, len(text)):
                ch = text[i]
                if in_str:
                    if escape:
                        escape = False
                    elif ch == "\\":
                        escape = True
                    elif ch == '"':
                        in_str = False
                elif ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            obj = json.loads(text[start : i + 1])
                        except (json.JSONDecodeError, ValueError):
                            break
                        if isinstance(obj, dict):
                            return obj
                        break
            start = text.find("{", start + 1)
        return None

    @staticmethod
    def _normalize_interests(value: Any) -> list[str]:
        """Liste de chaînes, quel que soit le format renvoyé par le LLM."""
        if isinstance(value, str):
            value = re.split(r"[,;\n]", value)
        if isinstance(value, dict):
            value = list(value.keys())
        items = []
        for item in value or []:
            if isinstance(item, dict):
                item = item.get("name") or item.get("interest") or ""
            item = str(item).strip(" -•*\t")
            if item:
                items.append(item)
        return list(dict.fromkeys(items))

    @staticmethod
    def _keywords(texts: Sequence[str], top: int = 10) -> list[str]:
        from maha_these.layer3_profile.heuristic_profile import _STOPWORDS, _WORD_RE

        words = [
            w for w in _WORD_RE.findall(" ".join(texts).lower()) if w not in _STOPWORDS
        ]
        return [w for w, _ in Counter(words).most_common(top)]

    def _parse(
        self,
        raw: str,
        user_hash: str,
        observations: Sequence[str] = (),
    ) -> dict[str, Any]:
        profile = self._extract_json(raw)
        interests = (
            self._normalize_interests(profile.get("interests")) if profile else []
        )

        if profile is not None and interests:
            status = "llm_json"
        elif observations:
            # repli explicite : mots-clés des observations générées par θ_global
            profile = profile or {}
            interests = self._keywords(observations)
            status = "fallback_keywords"
        else:
            return {
                "user_hash": user_hash,
                "interests": [],
                "error": "json_parse_failed",
                "generation_status": "failed",
                "raw_length": len(raw),  # pas la sortie brute : rien à fuiter
            }

        profile["interests"] = interests
        profile["user_hash"] = user_hash  # jamais l'identité réelle
        profile["profile_version"] = "federated"
        profile["generation_status"] = status
        profile["generated_at"] = datetime.now(timezone.utc).isoformat()
        return profile
