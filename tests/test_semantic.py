"""Bài nâng cao A: retriever theo nghĩa (claude CLI) — test bằng ranker/subprocess giả."""

from __future__ import annotations

import subprocess

import pytest

from voice_agent.config import load_config
from voice_agent.knowledge import Entry
from voice_agent.semantic import (
    ClaudeCliRanker,
    SemanticKnowledgeBase,
    build_knowledge_base,
    build_prompt,
    parse_ranking,
)

ENTRIES = [
    Entry("Độ trễ là gì?", "Độ trễ là thời gian chờ từ lúc nói xong đến lúc bot trả lời."),
    Entry("TTS là gì?", "TTS chuyển chữ thành giọng nói."),
    Entry("VAD là gì?", "VAD phát hiện khi nào người dùng đang nói."),
]


class FakeRanker:
    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    def __call__(self, query, headings):
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_parse_ranking_takes_first_array_and_drops_bad_items():
    assert parse_ranking("Kết quả: [2, 0, 2, 9, -1, true]\n", 3) == [2, 0]
    assert parse_ranking("[]", 3) == []


@pytest.mark.parametrize("bad", ["không có mảng", "[1, 2", "[abc]"])
def test_parse_ranking_rejects_garbage(bad):
    with pytest.raises(ValueError):
        parse_ranking(bad, 3)


def test_search_maps_ranks_to_scores_and_respects_top_k_and_min_score():
    kb = SemanticKnowledgeBase(ENTRIES, FakeRanker([2, 0, 1]))
    hits = kb.search("bot phản hồi chậm", top_k=2)
    assert [h.entry.question for h in hits] == ["VAD là gì?", "Độ trễ là gì?"]
    assert hits[0].score > hits[1].score
    assert kb.search("bot phản hồi chậm", top_k=3, min_score=0.9)[0].entry.question == "VAD là gì?"
    assert len(kb.search("bot phản hồi chậm", top_k=3, min_score=0.9)) == 1


def test_out_of_scope_returns_no_hits():
    kb = SemanticKnowledgeBase(ENTRIES, FakeRanker([]))
    assert kb.search("giá vàng hôm nay") == []


def test_empty_query_does_not_call_ranker():
    ranker = FakeRanker([0])
    kb = SemanticKnowledgeBase(ENTRIES, ranker)
    assert kb.search("   ") == []
    assert ranker.calls == 0


def test_cache_avoids_second_call_and_survives_restart(tmp_path):
    cache = tmp_path / "c.json"
    ranker = FakeRanker([0])
    kb = SemanticKnowledgeBase(ENTRIES, ranker, cache)
    kb.search("Bot phản hồi chậm?")
    kb.search("bot phan hoi cham")  # cùng câu sau khi chuẩn hoá
    assert ranker.calls == 1

    ranker2 = FakeRanker([1])
    kb2 = SemanticKnowledgeBase(ENTRIES, ranker2, cache)
    assert kb2.search("bot phản hồi chậm")[0].entry.question == "Độ trễ là gì?"
    assert ranker2.calls == 0


def test_cache_is_invalidated_when_knowledge_changes(tmp_path):
    cache = tmp_path / "c.json"
    SemanticKnowledgeBase(ENTRIES, FakeRanker([0]), cache).search("câu hỏi")
    changed = [*ENTRIES, Entry("STT là gì?", "STT chuyển giọng nói thành chữ.")]
    ranker = FakeRanker([3])
    kb = SemanticKnowledgeBase(changed, ranker, cache)
    assert kb.search("câu hỏi")[0].entry.question == "STT là gì?"
    assert ranker.calls == 1


def test_ranker_failure_falls_back_to_keyword_search():
    kb = SemanticKnowledgeBase(ENTRIES, FakeRanker(subprocess.TimeoutExpired("claude", 1)))
    hits = kb.search("độ trễ là gì", top_k=1, min_score=0.2)
    assert hits and hits[0].entry.question == "Độ trễ là gì?"
    assert kb.fallbacks == 1


def test_failed_ranker_result_is_not_cached():
    ranker = FakeRanker(RuntimeError("boom"))
    kb = SemanticKnowledgeBase(ENTRIES, ranker)
    kb.search("độ trễ")
    kb.search("độ trễ")
    assert ranker.calls == 2


def test_prompt_lists_every_heading_with_zero_based_index():
    prompt = build_prompt("câu hỏi thử", ["A — a", "B — b"], 3)
    assert "0. A — a" in prompt and "1. B — b" in prompt and "câu hỏi thử" in prompt


def _completed(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def test_cli_ranker_builds_safe_command_and_parses_output():
    seen = {}

    def run(cmd, **kwargs):
        seen["cmd"], seen["kwargs"] = cmd, kwargs
        return _completed("[1, 0]")

    ranker = ClaudeCliRanker("haiku", 5, 3, run=run)
    assert ranker("tts", ["a", "b"]) == [1, 0]
    cmd = seen["cmd"]
    assert cmd[:2] == ["claude", "-p"]
    assert cmd[cmd.index("--tools") + 1] == ""  # không cho CLI dùng công cụ nào
    assert "--no-session-persistence" in cmd
    assert seen["kwargs"]["timeout"] == 5
    assert "tts" in seen["kwargs"]["input"]  # câu hỏi đi qua stdin, không nằm trong argv
    assert "tts" not in " ".join(cmd)


def test_cli_ranker_raises_on_nonzero_exit():
    ranker = ClaudeCliRanker(run=lambda cmd, **kw: _completed("", 1, "not logged in"))
    with pytest.raises(RuntimeError, match="not logged in"):
        ranker("q", ["a"])


def test_build_knowledge_base_selects_retriever(base_env):
    keyword = build_knowledge_base(load_config(base_env))
    assert not isinstance(keyword, SemanticKnowledgeBase)
    semantic = build_knowledge_base(load_config({**base_env, "KB_RETRIEVER": "claude-cli"}))
    assert isinstance(semantic, SemanticKnowledgeBase)
