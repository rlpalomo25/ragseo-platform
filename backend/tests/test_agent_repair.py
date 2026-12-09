"""Agents re-prompt once with the validation errors before giving up."""

import pytest
from app.services.agents.llm_output import generate_validated
from pydantic import BaseModel


class _Out(BaseModel):
    value: int


def _validate(text: str) -> _Out:
    return _Out.model_validate_json(text)


def test_second_attempt_gets_errors_and_succeeds():
    prompts = []
    replies = iter(['{"value": "nope"}', '{"value": 3}'])

    def call(**kwargs):
        prompts.append(kwargs["user_message"])
        return next(replies)

    result = generate_validated(call, system_prompt="s", user_message="u", validate=_validate, max_tokens=10)
    assert result.value == 3
    assert prompts[0] == "u"
    assert "previous answer was rejected" in prompts[1]
    assert "value" in prompts[1]


def test_gives_up_after_two_attempts():
    calls = []

    def call(**kwargs):
        calls.append(kwargs)
        return "not json"

    with pytest.raises(ValueError):
        generate_validated(call, system_prompt="s", user_message="u", validate=_validate)
    assert len(calls) == 2


def test_call_errors_are_not_repaired():
    calls = []

    def call(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("API down")

    with pytest.raises(RuntimeError):
        generate_validated(call, system_prompt="s", user_message="u", validate=_validate)
    assert len(calls) == 1


def test_no_agent_truncates_its_doctrine():
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[1] / "app" / "services"
    offenders = [
        str(p) for p in root.rglob("*.py") if "max_chars_each=12000" in p.read_text()
    ]
    assert offenders == []
