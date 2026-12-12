from __future__ import annotations

import subprocess

from voice_agent.config import load_config
from voice_agent.evaluation import EvalCase
from voice_agent.knowledge import KnowledgeBase
from voice_agent.simulate import (
    ClaudeCliLLM,
    build_user_message,
    judge,
    run_turn,
    write_transcript,
)
from voice_agent.transcript import read_transcript


def _kb_cfg(base_env):
    cfg = load_config(base_env)
    return KnowledgeBase.from_file(cfg.knowledge_path), cfg


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 1.5
        return self.t


def test_run_turn_found_passes_tool_result_to_llm(base_env):
    kb, cfg = _kb_cfg(base_env)
    seen = {}

    def llm(system, user):
        seen["system"], seen["user"] = system, user
        return "Câu trả lời."

    turn = run_turn(kb, cfg, llm, EvalCase("Câu hỏi?", "Câu hỏi?"), clock=Clock())
    assert turn.found and turn.retrieval_ok and not turn.refused
    assert '"found": true' in seen["user"] and "Câu trả lời." in seen["user"]
    assert "search_knowledge" in seen["system"]
    assert turn.latency == 3.0 and turn.search_secs == 1.5


def test_run_turn_out_of_scope_detects_refusal(base_env):
    kb, cfg = _kb_cfg(base_env)
    reply = "Xin lỗi, mình chưa có thông tin này trong tài liệu. Hỏi chủ đề khác nhé."
    turn = run_turn(kb, cfg, lambda s, u: reply, EvalCase("giá vàng", None))
    assert not turn.found and turn.retrieval_ok and turn.refused


def test_short_style_is_appended_to_system_prompt(base_env):
    kb, cfg = _kb_cfg(base_env)
    seen = {}
    run_turn(kb, cfg, lambda s, u: seen.setdefault("s", s), EvalCase("x", None), style="short")
    assert "1 câu ngắn" in seen["s"]


def test_claude_cli_llm_builds_command_and_raises_on_error():
    calls = {}

    def fake_run(cmd, **kw):
        calls["cmd"], calls["input"] = cmd, kw["input"]
        return subprocess.CompletedProcess(cmd, 0, stdout=" xin chào \n", stderr="")

    assert ClaudeCliLLM("sonnet", run=fake_run)("sys", "hỏi") == "xin chào"
    assert calls["cmd"][:2] == ["claude", "-p"] and "sonnet" in calls["cmd"]
    assert "--tools" in calls["cmd"] and calls["input"] == "hỏi"

    def bad_run(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="boom")

    try:
        ClaudeCliLLM(run=bad_run)("s", "u")
    except RuntimeError as exc:
        assert "boom" in str(exc)
    else:
        raise AssertionError("phải báo lỗi khi CLI thoát khác 0")


def test_judge_parses_ok_and_bia():
    assert judge(lambda s, u: "OK", "q", "tl", "bot")
    assert not judge(lambda s, u: "BIA", "q", None, "bot")


def test_write_transcript_marks_text_sim_and_latency_is_readable(base_env, tmp_path):
    kb, cfg = _kb_cfg(base_env)
    turn = run_turn(kb, cfg, lambda s, u: "ok", EvalCase("Câu hỏi?", "Câu hỏi?"), clock=Clock())
    path = write_transcript([turn], "t", tmp_path)
    rows = read_transcript(path)
    assert [r["role"] for r in rows] == ["user", "bot", "latency"]
    assert all(r["mode"] == "text-sim" for r in rows)
    from voice_agent.latency import load_latencies

    assert load_latencies([path]) == [3.0]


def test_user_message_contains_question_and_json():
    msg = build_user_message("hỏi gì", {"found": False, "results": []})
    assert "hỏi gì" in msg and '"found": false' in msg


def test_openai_compat_llm_posts_chat_and_strips_reply():
    from voice_agent.providers import OPENCODE_BASE_URL
    from voice_agent.simulate import OpenAICompatLLM

    seen = {}

    def post(url, headers, body, timeout):
        seen.update(url=url, headers=headers, body=body)
        return {"choices": [{"message": {"content": "  chào  ", "reasoning_content": "nghĩ"}}]}

    llm = OpenAICompatLLM("opencode", "KEY", "deepseek-v4.1-flash", post=post)
    assert llm("sys", "hỏi") == "chào"
    assert seen["url"] == OPENCODE_BASE_URL + "/chat/completions"
    assert "x-opencode-session" in seen["headers"]
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}
