from __future__ import annotations

from datetime import UTC, datetime

from voice_agent.config import load_config
from voice_agent.prompts import build_system_prompt
from voice_agent.tools import (
    GET_CURRENT_TIME,
    get_current_time,
    make_time_handler,
    time_tool_schema,
)


def test_get_current_time_converts_to_vietnam_time():
    # 2026-12-12 07:05 UTC = 14:05 giờ Việt Nam, thứ Bảy
    result = get_current_time(lambda: datetime(2026, 12, 12, 7, 5, tzinfo=UTC))
    assert result["time"] == "14 giờ 05 phút"
    assert result["weekday"] == "thứ Bảy"
    assert result["date"] == "ngày 12 tháng 12 năm 2026"
    assert result["iso"].endswith("+07:00")


def test_get_current_time_rolls_over_to_next_day():
    # 18:30 UTC ngày 31/12 đã là 01:30 ngày 1/1 ở Việt Nam
    result = get_current_time(lambda: datetime(2026, 12, 31, 18, 30, tzinfo=UTC))
    assert result["date"] == "ngày 1 tháng 1 năm 2027"
    assert result["time"] == "1 giờ 30 phút"


def test_time_tool_schema_has_no_required_args():
    schema = time_tool_schema()
    assert schema.name == GET_CURRENT_TIME and schema.required == []


async def test_time_handler_returns_result():
    captured = {}

    class Params:
        arguments = {}

        @staticmethod
        async def result_callback(result):
            captured.update(result)

    await make_time_handler()(Params())
    assert "time" in captured and "weekday" in captured


def test_prompt_tells_llm_when_to_use_each_tool(base_env):
    prompt = build_system_prompt(load_config(base_env))
    assert GET_CURRENT_TIME in prompt and "search_knowledge" in prompt
