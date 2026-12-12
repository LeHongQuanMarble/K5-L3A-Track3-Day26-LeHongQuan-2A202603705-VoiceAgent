"""Bài nâng cao D: xử lý im lặng và kết thúc hội thoại."""

from __future__ import annotations

import pytest

from voice_agent.config import ConfigError, load_config
from voice_agent.idle import IdleAction, IdlePolicy


def test_first_idle_prompts_second_says_goodbye_and_ends():
    policy = IdlePolicy("Còn câu hỏi nào không?", "Tạm biệt!")
    first = policy.on_idle()
    assert (first.action, first.text, first.end_session) == (
        IdleAction.PROMPT,
        "Còn câu hỏi nào không?",
        False,
    )
    second = policy.on_idle()
    assert (second.action, second.text, second.end_session) == (
        IdleAction.FAREWELL,
        "Tạm biệt!",
        True,
    )


def test_user_speaking_resets_the_count():
    policy = IdlePolicy("hỏi", "chào")
    policy.on_idle()
    policy.on_user_spoke()
    assert policy.on_idle().action is IdleAction.PROMPT


def test_max_prompts_zero_ends_on_first_idle_and_can_allow_more_prompts():
    assert IdlePolicy("a", "b", max_prompts=0).on_idle().end_session is True
    policy = IdlePolicy("a", "b", max_prompts=2)
    assert [policy.on_idle().action for _ in range(3)] == [
        IdleAction.PROMPT,
        IdleAction.PROMPT,
        IdleAction.FAREWELL,
    ]


def test_negative_max_prompts_rejected():
    with pytest.raises(ValueError):
        IdlePolicy("a", "b", max_prompts=-1)


def test_idle_config_defaults_off_and_reads_env(base_env):
    assert load_config(base_env).idle_timeout_secs == 0
    cfg = load_config({**base_env, "IDLE_TIMEOUT_SECS": "12", "IDLE_PROMPT": "Còn gì nữa không?"})
    cfg.validate()
    assert cfg.idle_timeout_secs == 12 and cfg.idle_prompt == "Còn gì nữa không?"


@pytest.mark.parametrize("value", ["1", "-5", "9999", "abc"])
def test_idle_config_rejects_bad_values(base_env, value):
    with pytest.raises(ConfigError, match="IDLE_TIMEOUT_SECS"):
        load_config({**base_env, "IDLE_TIMEOUT_SECS": value}).validate()


def test_retriever_config_validation(base_env):
    with pytest.raises(ConfigError, match="KB_RETRIEVER"):
        load_config({**base_env, "KB_RETRIEVER": "embedding"}).validate()
