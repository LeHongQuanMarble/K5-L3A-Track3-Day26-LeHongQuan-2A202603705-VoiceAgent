"""Retrieval bằng embedding thật (bài nâng cao A, bản gốc theo đề).

``EmbeddingKnowledgeBase`` đổi câu hỏi và từng mục KB thành vector (API tương thích OpenAI:
OpenAI hoặc OpenCode Go, model ``text-embedding-3-small``), rồi xếp hạng theo cosine. Giữ nguyên
``KnowledgeBase.search(query, top_k, min_score) -> list[Hit]``.

- Vector của KB và của từng câu hỏi được cache ra ``.cache/embeddings.json`` (theo model + nội
  dung KB), nên chạy lại ``voice-agent eval`` không gọi mạng; câu hỏi mới tốn một request.
- Điểm của hit là cosine thật, nên ngưỡng ``KB_EMBED_MIN_SCORE`` khác ngưỡng từ khoá.
- Lỗi mạng thì rơi về tìm kiếm từ khoá (đếm ở ``fallbacks``) để voice agent không im bặt.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable
from pathlib import Path

from loguru import logger

from .config import AgentConfig
from .knowledge import Entry, Hit, KnowledgeBase, normalize
from .providers import BASE_URLS, Post, extra_headers, post_json

Embedder = Callable[[list[str]], list[list[float]]]

ANSWER_CHARS = 300
BATCH = 64


class OpenAICompatEmbedder:
    def __init__(
        self,
        provider: str,
        api_key: str,
        model: str,
        base_url: str = "",
        post: Post = post_json,
        timeout: float = 30.0,
    ):
        self.model = model
        self.url = (base_url or BASE_URLS[provider]).rstrip("/") + "/embeddings"
        self._headers = {"Authorization": f"Bearer {api_key}", **extra_headers(provider, self.url)}
        self._post = post
        self._timeout = timeout

    def __call__(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            body = {"model": self.model, "input": texts[i : i + BATCH]}
            data = self._post(self.url, self._headers, body, self._timeout)["data"]
            vectors.extend(item["embedding"] for item in sorted(data, key=lambda d: d["index"]))
        if len(vectors) != len(texts):
            raise ValueError(f"Nhận {len(vectors)} vector cho {len(texts)} đoạn văn")
        return vectors


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def entry_text(entry: Entry) -> str:
    return f"{entry.question}\n{' '.join(entry.answer.split())[:ANSWER_CHARS]}"


class EmbeddingKnowledgeBase(KnowledgeBase):
    def __init__(
        self,
        entries: list[Entry],
        embedder: Embedder,
        model_id: str = "",
        cache_path: Path | None = None,
    ):
        super().__init__(entries)
        self._embedder = embedder
        self._cache_path = cache_path
        texts = [entry_text(e) for e in entries]
        self._key = hashlib.sha256((model_id + "\n".join(texts)).encode("utf-8")).hexdigest()[:16]
        self._cache = self._load_cache()
        self._vectors: list[list[float]] | None = self._cache.get("entries")
        self._texts = texts
        self.fallbacks = 0

    @classmethod
    def from_file(cls, path: Path, embedder: Embedder, model_id: str = "", cache_path=None):  # type: ignore[override]
        return cls(KnowledgeBase.from_file(path).entries, embedder, model_id, cache_path)

    def _load_cache(self) -> dict:
        if not self._cache_path or not self._cache_path.is_file():
            return {}
        try:
            return json.loads(self._cache_path.read_text(encoding="utf-8")).get(self._key, {})
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_cache(self) -> None:
        if not self._cache_path:
            return
        try:
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._cache_path.write_text(json.dumps({self._key: self._cache}), encoding="utf-8")
        except OSError as exc:
            logger.warning("Không ghi được cache embedding: {}", exc)

    def _entry_vectors(self) -> list[list[float]]:
        if self._vectors is None:
            self._vectors = self._embedder(self._texts)
            self._cache["entries"] = self._vectors
            self._save_cache()
        return self._vectors

    def _query_vector(self, query: str) -> list[float]:
        queries = self._cache.setdefault("queries", {})
        key = normalize(query)
        if key not in queries:
            queries[key] = self._embedder([query])[0]
            self._save_cache()
        return queries[key]

    def scores(self, query: str) -> list[float]:
        """Cosine của câu hỏi với từng mục (để chọn ngưỡng và phân tích lỗi)."""
        vectors = self._entry_vectors()
        q = self._query_vector(query)
        return [cosine(q, v) for v in vectors]

    def search(self, query: str, top_k: int = 3, min_score: float = 0.0) -> list[Hit]:
        if not normalize(query):
            return []
        try:
            scores = self.scores(query)
        except Exception as exc:  # mạng/HTTP lỗi: đừng làm voice agent im bặt
            self.fallbacks += 1
            logger.warning("Embedding lỗi ({}), dùng tìm kiếm từ khoá", exc)
            return super().search(query, top_k=top_k, min_score=min_score)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        return [Hit(self.entries[i], scores[i]) for i in order[:top_k] if scores[i] >= min_score]


def build_embedding_kb(cfg: AgentConfig, cache_path: Path) -> EmbeddingKnowledgeBase:
    embedder = OpenAICompatEmbedder(
        cfg.kb_embed_provider, cfg.api_key(cfg.kb_embed_provider), cfg.kb_embed_model
    )
    model_id = f"{cfg.kb_embed_provider}:{cfg.kb_embed_model}"
    return EmbeddingKnowledgeBase.from_file(cfg.knowledge_path, embedder, model_id, cache_path)
