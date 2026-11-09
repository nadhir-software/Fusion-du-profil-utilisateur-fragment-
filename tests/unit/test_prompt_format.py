"""Tests — format des prompts partagé entre entraînement et sondage."""

from maha_these.layer2_federated.prompt_format import format_instruction


class _ChatTokenizer:
    chat_template = "fake"

    def apply_chat_template(self, messages, tokenize, add_generation_prompt):
        text = "".join(f"<{m['role']}>{m['content']}</{m['role']}>" for m in messages)
        return text + ("<assistant>" if add_generation_prompt else "")


def test_fallback_is_mistral_inst_format():
    assert format_instruction(None, "P") == "[INST] P [/INST]"
    assert format_instruction(None, "P", "txt") == "[INST] P [/INST] txt "


def test_chat_template_used_when_available():
    tok = _ChatTokenizer()
    assert (
        format_instruction(tok, "P", "txt")
        == "<user>P</user><assistant>txt</assistant>"
    )
    assert format_instruction(tok, "P") == "<user>P</user><assistant>"


def test_probe_prompt_is_prefix_of_training_sample():
    """Le sondage reproduit exactement le début d'un exemple d'entraînement."""
    for tok in (None, _ChatTokenizer()):
        probe = format_instruction(tok, "P").replace("<assistant>", "")
        assert format_instruction(tok, "P", "txt").startswith(probe)
