"""Tool (function calling) mà LLM được phép gọi.

Logic tool viết thuần Python (``search_knowledge``) để test offline; phần adapter
cho Pipecat (``knowledge_tool_schema`` + ``make_knowledge_handler``) chỉ là lớp mỏng.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from loguru import logger

from .config import AgentConfig
from .knowledge import KnowledgeBase

SEARCH_KNOWLEDGE = "search_knowledge"
GET_CURRENT_TIME = "get_current_time"

# Việt Nam không đổi giờ theo mùa nên dùng độ lệch cố định UTC+7 (không cần tzdata).
VN_TZ = timezone(timedelta(hours=7), "GMT+7")
WEEKDAYS_VI = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")


def search_knowledge(kb: KnowledgeBase, cfg: AgentConfig, query: str) -> dict[str, Any]:
    """Kết quả trả cho LLM. Luôn có ``found``; khi found=false không có dữ liệu để bịa."""
    query = (query or "").strip()
    if not query:
        return {"found": False, "reason": "empty_query", "results": []}
    hits = kb.search(query, top_k=cfg.kb_top_k, min_score=cfg.search_min_score)
    return {
        "found": bool(hits),
        "query": query,
        "results": [h.as_dict() for h in hits],
    }


def knowledge_tool_schema():
    from pipecat.adapters.llm.schemas.function_schema import FunctionSchema

    return FunctionSchema(
        name=SEARCH_KNOWLEDGE,
        description=(
            "Tìm câu trả lời trong tài liệu nội bộ. Gọi tool này cho mọi câu hỏi kiến thức "
            "trước khi trả lời."
        ),
        properties={
            "query": {
                "type": "string",
                "description": "Câu hỏi của người dùng, viết lại ngắn gọn, đủ từ khoá.",
            }
        },
        required=["query"],
    )


def make_knowledge_handler(kb: KnowledgeBase, cfg: AgentConfig):
    async def handler(params) -> None:
        query = str(params.arguments.get("query", ""))
        # Chạy ở thread riêng: retriever claude-cli gọi subprocess mất vài giây, không được
        # chặn event loop vì sẽ làm đứng cả luồng âm thanh.
        result = await asyncio.to_thread(search_knowledge, kb, cfg, query)
        logger.info(
            "tool={} query={!r} found={} top_score={}",
            SEARCH_KNOWLEDGE,
            query,
            result["found"],
            result["results"][0]["score"] if result["results"] else None,
        )
        await params.result_callback(result)

    return handler


def get_current_time(now: Callable[[], datetime] | None = None) -> dict[str, Any]:
    """Giờ hiện tại theo giờ Việt Nam. Dữ liệu thay đổi từng giây nên không nằm trong KB."""
    moment = (now() if now else datetime.now(VN_TZ)).astimezone(VN_TZ)
    return {
        "timezone": "GMT+7 (giờ Việt Nam)",
        "iso": moment.isoformat(timespec="seconds"),
        "weekday": WEEKDAYS_VI[moment.weekday()],
        "date": f"ngày {moment.day} tháng {moment.month} năm {moment.year}",
        "time": f"{moment.hour} giờ {moment.minute:02d} phút",
    }


def time_tool_schema():
    from pipecat.adapters.llm.schemas.function_schema import FunctionSchema

    return FunctionSchema(
        name=GET_CURRENT_TIME,
        description=(
            "Lấy ngày giờ hiện tại theo giờ Việt Nam. Chỉ gọi khi người dùng hỏi bây giờ là "
            "mấy giờ, hôm nay là thứ mấy hoặc ngày bao nhiêu."
        ),
        properties={},
        required=[],
    )


def make_time_handler():
    async def handler(params) -> None:
        result = get_current_time()
        logger.info("tool={} -> {}", GET_CURRENT_TIME, result["iso"])
        await params.result_callback(result)

    return handler
