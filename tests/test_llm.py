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
