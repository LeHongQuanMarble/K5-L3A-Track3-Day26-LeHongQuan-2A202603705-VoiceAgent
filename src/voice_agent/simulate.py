"""Mô phỏng hội thoại bằng text, dùng Claude Code CLI làm LLM (không cần API key, không mic).

Máy làm bài không có key OpenAI/Deepgram/Cartesia, nên không chạy được pipeline giọng nói.
``voice-agent simulate`` chạy phần "não" của agent đúng như ``bot.py``: cùng system prompt, cùng
tool ``search_knowledge`` (chạy thật trên knowledge base), chỉ thay LLM bằng ``claude -p``.

Giới hạn cần nói rõ khi báo cáo:
- Không có VAD, STT, TTS và không có ngắt lời. Latency đo ở đây là
  "câu hỏi dạng chữ -> câu trả lời dạng chữ" (tìm kiếm + gọi CLI, gồm cả thời gian khởi động CLI),
  KHÔNG phải latency giọng nói. Transcript ghi ``mode="text-sim"`` để không bị nhầm.
- Bước gọi tool do harness làm sẵn (luôn gọi ``search_knowledge``) rồi đưa kết quả vào prompt;
  chưa kiểm chứng được việc LLM tự quyết định gọi tool.
"""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .config import AgentConfig
from .evaluation import EvalCase
from .knowledge import KnowledgeBase
from .prompts import NOT_FOUND_REPLY, build_system_prompt
from .providers import BASE_URLS, Post, extra_headers, post_json
from .tools import search_knowledge
from .transcript import TranscriptLogger

MODE = "text-sim"
STYLES = {
    "default": "",
    "short": "\nTrả lời đúng 1 câu ngắn, không giải thích thêm.",
}

Run = Callable[..., subprocess.CompletedProcess]


class ClaudeCliLLM:
    """``claude -p`` không công cụ, không lưu phiên; system prompt và câu hỏi đưa qua CLI/stdin."""

    def __init__(self, model: str = "haiku", timeout: float = 60.0, run: Run = subprocess.run):
        self.model = model
        self.timeout = timeout
        self._run = run

    def __call__(self, system: str, user: str) -> str:
        cmd = [
            "claude", "-p", "--model", self.model, "--output-format", "text",
            "--tools", "", "--no-session-persistence", "--system-prompt", system,
        ]  # fmt: skip
        proc = self._run(
            cmd, input=user, capture_output=True, text=True, encoding="utf-8",
            timeout=self.timeout, check=False,
        )  # fmt: skip
        if proc.returncode != 0:
            raise RuntimeError(f"claude CLI thoát mã {proc.returncode}: {proc.stderr[:200]}")
        return proc.stdout.strip()


class OpenAICompatLLM:
    """Chat completions qua API tương thích OpenAI (OpenCode Go hoặc OpenAI), không stream."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        model: str,
        max_tokens: int = 600,
        post: Post = post_json,
        timeout: float = 90.0,
    ):
        self.model = model
        self.url = BASE_URLS[provider].rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}", **extra_headers(provider)}
        self._max_tokens = max_tokens  # model suy luận tính cả token nghĩ vào giới hạn này
        self._post = post
        self._timeout = timeout

    def __call__(self, system: str, user: str) -> str:
        body = {
            "model": self.model,
            "temperature": 0.3,
            "max_tokens": self._max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        data = self._post(self.url, self._headers, body, self._timeout)
        return (data["choices"][0]["message"].get("content") or "").strip()


def build_user_message(question: str, tool_result: dict) -> str:
    return (
        f"Người dùng hỏi: {question}\n\n"
        "(Bạn đã gọi tool search_knowledge; kết quả trả về như sau. Chỉ dùng thông tin này.)\n"
        f"{json.dumps(tool_result, ensure_ascii=False)}"
    )


@dataclass
class Turn:
    question: str
    expect: str | None
    reply: str
    found: bool
    got: str | None
    retrieval_ok: bool
    refused: bool
    latency: float
    search_secs: float


def run_turn(
    kb: KnowledgeBase,
    cfg: AgentConfig,
    llm: Callable[[str, str], str],
    case: EvalCase,
    style: str = "default",
    clock: Callable[[], float] = time.monotonic,
) -> Turn:
    system = build_system_prompt(cfg) + STYLES[style]
    t0 = clock()
    result = search_knowledge(kb, cfg, case.question)
    t1 = clock()
    reply = llm(system, build_user_message(case.question, result))
    t2 = clock()
    got = result["results"][0]["question"] if result["found"] else None
    refusal = NOT_FOUND_REPLY.get(cfg.language, NOT_FOUND_REPLY["en"]).rstrip(".")
    return Turn(
        question=case.question,
        expect=case.expect,
        reply=reply,
        found=result["found"],
        got=got,
        retrieval_ok=got == case.expect,
        refused=refusal.lower() in reply.lower(),
        latency=t2 - t0,
        search_secs=t1 - t0,
    )


def judge_prompt(question: str, expected_answer: str | None, reply: str) -> str:
    if expected_answer is None:
        return (
            "Câu hỏi nằm NGOÀI tài liệu, bot phải từ chối. Bot có từ chối và KHÔNG tự đưa ra "
            f"thông tin trả lời câu hỏi không?\nCâu hỏi: {question}\nBot: {reply}\n"
            "Chỉ trả lời một từ: OK hoặc BIA."
        )
    return (
        "Đối chiếu câu trả lời của bot với tài liệu. Bot có nói đúng ý tài liệu và KHÔNG thêm "
        "thông tin sai/không có trong tài liệu không?\n"
        f"Câu hỏi: {question}\nTài liệu: {expected_answer}\nBot: {reply}\n"
        "Chỉ trả lời một từ: OK hoặc BIA."
    )


def judge(
    llm: Callable[[str, str], str], question: str, expected_answer: str | None, reply: str
) -> bool:
    system = "Bạn là giám khảo nghiêm khắc. Chỉ trả lời OK hoặc BIA."
    out = llm(system, judge_prompt(question, expected_answer, reply))
    return out.strip().upper().startswith("OK")


def write_transcript(turns: list[Turn], session: str, log_dir: Path) -> Path:
    log = TranscriptLogger(session, log_dir)
    for t in turns:
        log.write("user", t.question, mode=MODE)
        log.write("bot", t.reply, mode=MODE, found=t.found, matched=t.got)
        log.write("latency", f"{t.latency:.3f}s", mode=MODE, seconds=round(t.latency, 3))
    return log.path
