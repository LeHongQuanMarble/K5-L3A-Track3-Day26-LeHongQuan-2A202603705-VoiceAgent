from __future__ import annotations

import pytest

from voice_agent.config import ConfigError, load_config
from voice_agent.embedding import (
    EmbeddingKnowledgeBase,
    OpenAICompatEmbedder,
    cosine,
    entry_text,
)
from voice_agent.knowledge import Entry, KnowledgeBase
from voice_agent.providers import OPENCODE_BASE_URL, extra_headers
from voice_agent.tools import search_knowledge

ENTRIES = [
    Entry("Độ trễ là gì?", "Thời gian từ lúc ngừng nói đến lúc bot nói."),
    Entry("VAD là gì?", "Phát hiện người dùng đang nói."),
    Entry("Làm sao tăng tốc?", "Giảm token."),
]
# Vector 2 chiều: mỗi mục một hướng; câu hỏi cho trước được gán hướng tương ứng.
VECTORS = {entry_text(ENTRIES[0]): [1.0, 0.0], entry_text(ENTRIES[1]): [0.0, 1.0]}
VECTORS[entry_text(ENTRIES[2])] = [0.7, 0.7]
QUERIES = {"bot phản hồi chậm": [0.9, 0.1], "thời tiết": [-0.5, -0.5]}


class FakeEmbedder:
    def __init__(self):
        self.calls: list[list[str]] = []

    def __call__(self, texts):
        self.calls.append(texts)
        return [VECTORS.get(t) or QUERIES[t] for t in texts]


def test_cosine_basic():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([0, 0], [1, 1]) == 0.0


def test_search_ranks_by_cosine_and_applies_min_score():
    kb = EmbeddingKnowledgeBase(ENTRIES, FakeEmbedder())
    hits = kb.search("bot phản hồi chậm", top_k=2, min_score=0.5)
    assert [h.entry.question for h in hits] == ["Độ trễ là gì?", "Làm sao tăng tốc?"]
    assert hits[0].score > hits[1].score > 0.5
    assert kb.search("thời tiết", top_k=3, min_score=0.45) == []  # ngoài phạm vi: cosine âm


def test_embeds_entries_once_and_caches_to_disk(tmp_path):
    cache = tmp_path / "emb.json"
    embedder = FakeEmbedder()
    kb = EmbeddingKnowledgeBase(ENTRIES, embedder, "m", cache)
    kb.search("bot phản hồi chậm")
    kb.search("bot phản hồi chậm")  # lặp lại: không gọi thêm
    assert len(embedder.calls) == 2  # 1 lần cho KB, 1 lần cho câu hỏi

    again = FakeEmbedder()
    kb2 = EmbeddingKnowledgeBase(ENTRIES, again, "m", cache)
    assert kb2.search("bot phản hồi chậm")[0].entry.question == "Độ trễ là gì?"
    assert again.calls == []  # tất cả từ cache

    other = FakeEmbedder()  # đổi model -> cache cũ không dùng
    EmbeddingKnowledgeBase(ENTRIES, other, "model-khac", cache).search("bot phản hồi chậm")
    assert len(other.calls) == 2


def test_falls_back_to_keyword_when_embedder_fails():
    def broken(texts):
        raise RuntimeError("mạng đứt")

    kb = EmbeddingKnowledgeBase(ENTRIES, broken)
    hits = kb.search("độ trễ là gì", min_score=0.2)
    assert hits and hits[0].entry.question == "Độ trễ là gì?"
    assert kb.fallbacks == 1


def test_works_through_search_knowledge_tool(base_env):
    cfg = load_config(base_env)
    kb = EmbeddingKnowledgeBase(ENTRIES, FakeEmbedder())
    result = search_knowledge(kb, cfg, "thời tiết")
    assert result["found"] is False
    assert KnowledgeBase.search  # cùng interface với lớp cha


def test_embedder_sends_auth_and_session_header_and_keeps_order():
    seen = {}

    def post(url, headers, body, timeout):
        seen.update(url=url, headers=headers, body=body)
        data = [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]
        return {"data": data}

    emb = OpenAICompatEmbedder("opencode", "KEY", "text-embedding-3-small", post=post)
    assert emb(["a", "b"]) == [[1.0], [2.0]]
    assert seen["url"] == OPENCODE_BASE_URL + "/embeddings"
    assert seen["headers"]["Authorization"] == "Bearer KEY"
    assert "x-opencode-session" in seen["headers"]
    assert seen["body"]["input"] == ["a", "b"]


def test_embedder_openai_has_no_opencode_header():
    assert extra_headers("openai") == {}
    assert "x-opencode-session" in extra_headers("openai", "https://opencode.ai/x")


def test_embedder_rejects_wrong_count():
    emb = OpenAICompatEmbedder("openai", "K", "m", post=lambda *a: {"data": []})
    with pytest.raises(ValueError, match="vector"):
        emb(["a"])


def test_config_embedding_threshold_and_provider(base_env):
    cfg = load_config({**base_env, "KB_RETRIEVER": "embedding"})
    assert cfg.search_min_score == cfg.kb_embed_min_score
    assert load_config(base_env).search_min_score == load_config(base_env).kb_min_score
    cfg.validate()
    bad = load_config({**base_env, "KB_RETRIEVER": "embedding", "KB_EMBED_PROVIDER": "x"})
    with pytest.raises(ConfigError, match="KB_EMBED_PROVIDER"):
        bad.validate()


def test_opencode_provider_needs_its_own_key(base_env):
    cfg = load_config({**base_env, "LLM_PROVIDER": "opencode"})
    assert "opencode" in cfg.required_providers()
    with pytest.raises(ConfigError, match="OPENCODE_API_KEY"):
        cfg.validate()
    ok = load_config({**base_env, "LLM_PROVIDER": "opencode", "OPENCODE_API_KEY": "k" * 20})
    ok.validate()
    assert ok.model_for("llm") == "deepseek-v4.1-flash"
    assert "k" * 20 not in str(ok.summary())  # key được che


def test_build_llm_opencode_sets_header_and_base_url(base_env):
    from voice_agent.services import build_llm

    cfg = load_config({**base_env, "LLM_PROVIDER": "opencode", "OPENCODE_API_KEY": "k" * 20})
    llm = build_llm(cfg, "sys")
    client = llm._client
    assert str(client.base_url).startswith(OPENCODE_BASE_URL)
    assert "x-opencode-session" in {k.lower() for k in client.default_headers}
