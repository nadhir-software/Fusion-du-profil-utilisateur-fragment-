"""Tests — ProfileGenerator : sondage du modèle adapté + parsing JSON robuste."""

from maha_these.layer3_profile.profile_generator import ProfileGenerator


def test_extract_json_tolerates_fences_and_surrounding_text():
    raw = 'Voici le profil :\n```json\n{"interests": ["vélo", "cuisine"]}\n```\nFin.'
    assert ProfileGenerator._extract_json(raw) == {"interests": ["vélo", "cuisine"]}


def test_extract_json_handles_nested_objects_and_braces_in_strings():
    raw = 'x {"a": {"b": "}"}, "interests": ["ml"]} y'
    assert ProfileGenerator._extract_json(raw) == {
        "a": {"b": "}"},
        "interests": ["ml"],
    }


def test_extract_json_skips_invalid_block_and_finds_next():
    raw = '{oops} puis {"interests": ["ml"]}'
    assert ProfileGenerator._extract_json(raw) == {"interests": ["ml"]}
    assert ProfileGenerator._extract_json("pas de json") is None


def test_normalize_interests_accepts_llm_variants():
    norm = ProfileGenerator._normalize_interests
    assert norm("vélo, cuisine; ml") == ["vélo", "cuisine", "ml"]
    assert norm([{"name": "vélo"}, "- cuisine", "vélo"]) == ["vélo", "cuisine"]
    assert norm(None) == []


def test_parse_valid_json_sets_status_and_hash():
    profile = ProfileGenerator()._parse('{"interests": ["ml"]}', "h1")
    assert profile["interests"] == ["ml"]
    assert profile["user_hash"] == "h1"
    assert profile["generation_status"] == "llm_json"


def test_parse_falls_back_to_probe_keywords_explicitly():
    observations = ["cycling training cadence", "cycling endurance climb"]
    profile = ProfileGenerator()._parse("not json", "h1", observations)
    assert profile["generation_status"] == "fallback_keywords"
    assert profile["interests"][0] == "cycling"


def test_parse_failure_without_observations_never_leaks_raw_output():
    profile = ProfileGenerator()._parse("garbage output", "h1")
    assert profile["generation_status"] == "failed"
    assert profile["interests"] == []
    assert "raw" not in profile


def test_generate_probes_with_training_prompt_format(monkeypatch):
    calls = []

    def fake_complete(self, model, tokenizer, prompt, max_new_tokens, temperature=0.1):
        calls.append(prompt)
        if prompt.startswith("[INST] PROMPT_F1"):
            return "cycling cadence watts"
        return '{"interests": ["cycling"]}'

    monkeypatch.setattr(ProfileGenerator, "_complete", fake_complete)
    profile = ProfileGenerator(n_probes=2).generate(
        None, None, "h1", probe_prompts=["PROMPT_F1"]
    )

    # 2 sondages au format d'entraînement, puis 1 synthèse qui les inclut
    assert calls[:2] == ["[INST] PROMPT_F1 [/INST]"] * 2
    assert "cycling cadence watts" in calls[2]
    assert profile["interests"] == ["cycling"]


def test_synthesis_runs_with_adapter_disabled(monkeypatch):
    """Sondage avec θ_global actif, synthèse JSON avec l'adaptateur désactivé."""
    import contextlib

    class _PeftLike:
        adapter_on = True

        @contextlib.contextmanager
        def disable_adapter(self):
            self.adapter_on = False
            yield
            self.adapter_on = True

    states = []

    def fake_complete(self, model, tokenizer, prompt, max_new_tokens, temperature=0.1):
        states.append(model.adapter_on)
        return '{"interests": ["cycling"]}'

    monkeypatch.setattr(ProfileGenerator, "_complete", fake_complete)
    model = _PeftLike()
    ProfileGenerator(n_probes=1).generate(model, None, "h1", probe_prompts=["P"])

    assert states == [True, False]  # sonde : adaptateur ON ; synthèse : OFF
    assert model.adapter_on  # adaptateur réactivé ensuite
