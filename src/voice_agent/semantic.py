"""Retrieval theo nghĩa (bài nâng cao A), dùng Claude Code CLI thay cho embedding API.

Claude không có API embedding, và máy làm bài không có OpenAI key, nên thay vì tính vector,
``SemanticKnowledgeBase`` nhờ ``claude -p`` đọc danh sách heading và chọn các mục có nghĩa
gần với câu hỏi nhất (hiểu đồng nghĩa: "bot phản hồi chậm" ↔ "độ trễ"). Interface giữ nguyên
``KnowledgeBase.search(query, top_k, min_score) -> list[Hit]`` nên ``tools.py`` và
``evaluation.py`` không phải đổi.

Hai điểm cần biết:
- Mỗi lần gọi CLI mất vài giây, nên kết quả được cache ra file JSON (theo câu hỏi đã chuẩn
  hoá + nội dung KB). Cache giúp ``voice-agent eval`` chạy lại tức thì, không giúp câu hỏi mới.
- Nếu CLI lỗi hoặc quá thời gian, tự rơi về tìm kiếm từ khoá để voice agent không im bặt.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

from loguru import logger

from .config import PROJECT_ROOT, AgentConfig
from .knowledge import Entry, Hit, KnowledgeBase, normalize

# Nhận (câu hỏi, danh sách mô tả mục) -> chỉ số (từ 0) các heading liên quan, tốt nhất trước.
Ranker = Callable[[str, list[str]], list[int]]

PROMPT_VERSION = "v3-strict"  # đổi khi sửa prompt để cache cũ không bị dùng nhầm
SNIPPET_CHARS = 140
CACHE_PATH = PROJECT_ROOT / ".cache" / "semantic.json"
RANK_SCORES = (1.0, 0.8, 0.6, 0.4, 0.3)


def build_prompt(query: str, headings: list[str], top_k: int) -> str:
    """``headings`` mỗi phần tử là heading, có thể kèm đoạn đầu câu trả lời sau dấu " — "."""
    listing = "\n".join(f"{i}. {h}" for i, h in enumerate(headings))
    return (
        "Bạn là bộ tìm kiếm cho một tài liệu hỏi đáp tiếng Việt. Dưới đây là danh sách các "
        "mục (đánh số từ 0) và một câu hỏi của người dùng, có thể là văn nói, không dấu hoặc "
        "dùng từ đồng nghĩa.\n\n"
        f"Danh sách mục:\n{listing}\n\n"
        f"Câu hỏi: {query}\n\n"
        f"Chọn tối đa {top_k} mục mà phần trả lời của chúng thực sự giải đáp câu hỏi, mục phù "
        "hợp nhất đứng đầu. Chỉ chọn mục khi nội dung của nó trả lời trực tiếp câu hỏi; không "
        "chọn mục chỉ vì có từ ngữ trùng hoặc cùng chủ đề chung. Nếu câu hỏi nằm ngoài chủ đề "
        "của tài liệu (không mục nào giải đáp được), trả về danh sách rỗng. Chỉ trả về một mảng "
        "JSON các số, ví dụ [3, 7] hoặc [], "
        "không giải thích."
    )


def parse_ranking(output: str, size: int) -> list[int]:
    """Lấy mảng số đầu tiên trong đầu ra; bỏ số trùng/ngoài phạm vi."""
    match = re.search(r"\[[^\[\]]*\]", output)
    if not match:
        raise ValueError(f"Không thấy mảng JSON trong đầu ra: {output[:80]!r}")
    try:
        raw = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Mảng JSON không hợp lệ: {match.group(0)!r}") from exc
    ranked: list[int] = []
    for item in raw:
        valid = isinstance(item, int) and not isinstance(item, bool) and 0 <= item < size
        if valid and item not in ranked:
            ranked.append(item)
    return ranked


class ClaudeCliRanker:
    """Gọi ``claude -p`` không công cụ, không lưu phiên, để chọn mục liên quan."""

    def __init__(
        self,
        model: str = "haiku",
        timeout: float = 20.0,
        top_k: int = 3,
        run: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    ):
        self.model = model
        self.timeout = timeout
        self.top_k = top_k
        self._run = run

    def __call__(self, query: str, headings: list[str]) -> list[int]:
        cmd = [
            "claude", "-p", "--model", self.model, "--output-format", "text",
            "--tools", "", "--no-session-persistence",
            "--system-prompt", "Bạn chỉ trả lời bằng một mảng JSON các số, không thêm chữ nào.",
        ]  # fmt: skip
        proc = self._run(
            cmd,
            input=build_prompt(query, headings, self.top_k),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=self.timeout,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"claude CLI thoát mã {proc.returncode}: {proc.stderr[:200]}")
        return parse_ranking(proc.stdout, len(headings))


class SemanticKnowledgeBase(KnowledgeBase):
    def __init__(self, entries: list[Entry], ranker: Ranker, cache_path: Path | None = None):
        super().__init__(entries)
        self._ranker = ranker
        self._cache_path = cache_path
        self._kb_hash = hashlib.sha256(
            (PROMPT_VERSION + "\n".join(f"{e.question}\n{e.answer}" for e in entries)).encode(
                "utf-8"
            )
        ).hexdigest()[:16]
        self._descriptions = [_describe(e) for e in entries]
        self._cache = self._load_cache()
        self.fallbacks = 0  # số lần phải rơi về từ khoá, để báo cáo khi đánh giá

    @classmethod
    def from_file(cls, path: Path, ranker: Ranker, cache_path: Path | None = None):  # type: ignore[override]
        base = KnowledgeBase.from_file(path)
        return cls(base.entries, ranker, cache_path)

    def _load_cache(self) -> dict[str, list[int]]:
        if not self._cache_path or not self._cache_path.is_file():
            return {}
        try:
            data = json.loads(self._cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data.get(self._kb_hash, {})

    def _save_cache(self) -> None:
        if not self._cache_path:
            return
        try:
            data = {}
            if self._cache_path.is_file():
                data = json.loads(self._cache_path.read_text(encoding="utf-8"))
            data[self._kb_hash] = self._cache  # bỏ cache của bản KB cũ cho khỏi phình
            data = {self._kb_hash: data[self._kb_hash]}
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._cache_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Không ghi được cache semantic: {}", exc)

    def search(self, query: str, top_k: int = 3, min_score: float = 0.0) -> list[Hit]:
        key = normalize(query)
        if not key:
            return []
        if key not in self._cache:
            try:
                ranked = self._ranker(query, self._descriptions)
            except Exception as exc:  # CLI lỗi/timeout: đừng làm voice agent im bặt
                self.fallbacks += 1
                logger.warning("Semantic ranker lỗi ({}), dùng tìm kiếm từ khoá", exc)
                return super().search(query, top_k=top_k, min_score=min_score)
            self._cache[key] = ranked
            self._save_cache()
        hits = []
        for rank, idx in enumerate(self._cache[key][:top_k]):
            score = RANK_SCORES[min(rank, len(RANK_SCORES) - 1)]
            if score >= min_score:
                hits.append(Hit(self.entries[idx], score))
        return hits


def _describe(entry: Entry) -> str:
    snippet = " ".join(entry.answer.split())[:SNIPPET_CHARS]
    return f"{entry.question} — {snippet}"


def build_knowledge_base(cfg: AgentConfig) -> KnowledgeBase:
    """Chọn retriever theo ``KB_RETRIEVER``."""
    if cfg.kb_retriever == "claude-cli":
        ranker = ClaudeCliRanker(cfg.kb_claude_model, cfg.kb_claude_timeout, cfg.kb_top_k)
        return SemanticKnowledgeBase.from_file(cfg.knowledge_path, ranker, CACHE_PATH)
    if cfg.kb_retriever == "embedding":
        from .embedding import build_embedding_kb

        return build_embedding_kb(cfg, PROJECT_ROOT / ".cache" / "embeddings.json")
    return KnowledgeBase.from_file(cfg.knowledge_path)
