"""Mise en forme des prompts — identique à l'entraînement et à l'inférence.

Le format d'instruction dépend du modèle de base : Mistral utilise
``[INST] … [/INST]``, Qwen/Llama ont leur propre gabarit de chat. On utilise
donc le **gabarit de chat du tokenizer** quand il existe (``apply_chat_template``)
et ``[INST]`` sinon. Point crucial : le sondage du modèle adapté
(``ProfileGenerator.probe``) doit reproduire EXACTEMENT le format vu pendant
l'entraînement LoRA (``TrainerAgent``) pour réactiver ce que les adaptateurs
ont appris.
"""

from __future__ import annotations


def has_chat_template(tokenizer) -> bool:
    return bool(getattr(tokenizer, "chat_template", None))


def format_instruction(tokenizer, instruction: str, response: str | None = None) -> str:
    """Prompt d'instruction (+ réponse pour l'entraînement).

    Args:
        instruction: consigne (prompt système du fragment).
        response: texte cible (entraînement) ; ``None`` = prompt de génération
            se terminant au début de la réponse de l'assistant.
    """
    if has_chat_template(tokenizer):
        messages = [{"role": "user", "content": instruction}]
        if response is not None:
            messages.append({"role": "assistant", "content": response})
        return tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=response is None
        )
    if response is None:
        return f"[INST] {instruction} [/INST]"
    return f"[INST] {instruction} [/INST] {response} "
