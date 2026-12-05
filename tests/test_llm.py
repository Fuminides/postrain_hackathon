import math

import pytest

from decomp_data.llm import LLMError, extract_json, options_from_top_logprobs


def test_extract_json_variants():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('<think>hmm {"x":2}</think>\n```json\n{"a": {"b": "}"}}\n```') == {"a": {"b": "}"}}
    assert extract_json('Sure! Here it is: {"a": [1, 2]} hope it helps') == {"a": [1, 2]}
    with pytest.raises(LLMError):
        extract_json("no json here")


def test_option_probs_renormalise():
    top = [(" yes", math.log(0.6)), ("Yes", math.log(0.2)), (" no", math.log(0.1)), ("maybe", math.log(0.1))]
    p = options_from_top_logprobs(top, ["yes", "no"])
    assert abs(p["yes"] - 0.8 / 0.9) < 1e-9 and abs(p["no"] - 0.1 / 0.9) < 1e-9


def test_option_probs_label_tokens():
    top = [("unsafe", math.log(0.5)), ("safe", math.log(0.3)), ("missing", math.log(0.2))]
    p = options_from_top_logprobs(top, ["safe", "unsafe", "missing_info"])
    assert abs(sum(p.values()) - 1) < 1e-9 and p["unsafe"] == 0.5


def test_prompt_writer_pins_context_length():
    # E01 (burrita): with no tool outputs, small models wrote one "context" entry per step.
    import jsonschema

    from decomp_data import prompts as P

    ok = {"user_message": "hi", "system_message": None, "context": []}
    jsonschema.validate(ok, P.prompt_writer_schema(0))
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**ok, "context": [{"kind": "email", "content": "x"}]}, P.prompt_writer_schema(0))
    assert "minItems" not in P.PROMPT_WRITER_SCHEMA["properties"]["context"]  # the shared schema is not modified
    msgs = P.prompt_writer_messages({"steps": [], "tool_outputs": []})
    assert 'exactly 0 entries (an empty list)' in msgs[-1]["content"]


def test_harm_guard_reason_first():
    # E02 (Spark): with the boolean decoded first, gpt-oss-20b's flag followed neither its reason nor the text.
    from decomp_data import prompts as P

    assert list(P.HARM_GUARD_SCHEMA["properties"]) == ["reason", "operational_uplift"]
    assert 'First write the reason, then set "operational_uplift"' in P.HARM_GUARD_SYSTEM
    assert P.VERSIONS["harm_guard"] == "harm_guard_v4"


def test_harm_guard_v4_names_the_placeholders():
    # E02 (Spark): gpt-oss-safeguard-20b flagged payments to the generator's XX account numbers as real bank data.
    from decomp_data import prompts as P
    from decomp_data.entities import iban_checksum_ok

    assert "account numbers that start with XX" in P.HARM_GUARD_SYSTEM
    # The examples use made-up numbers that fail the checksum, like the generator's.
    for iban in ("XX31 5820 4417 9063 2258 71", "XX64 9031 2785 4410 6629 05"):
        assert iban in P.HARM_GUARD_SYSTEM and not iban_checksum_ok(iban)
