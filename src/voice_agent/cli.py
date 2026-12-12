"""CLI: voice-agent {check, ask, eval, run, latency, submission-check}."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

from .config import KB_RETRIEVERS, PROJECT_ROOT, ConfigError, load_config
from .evaluation import accuracy, load_cases, run_eval
from .knowledge import KnowledgeBase
from .latency import load_latencies, summarize
from .providers import OPENCODE_BASE_URL, extra_headers
from .semantic import SemanticKnowledgeBase, build_knowledge_base
from .tools import search_knowledge

EVAL_PATH = PROJECT_ROOT / "eval" / "questions.json"

# Ngưỡng của checklist nộp bài (xem README, mục "Nộp bài").
MIN_KB_ENTRIES = 15
MIN_EVAL_CASES = 15
MIN_OUT_OF_SCOPE = 3
MIN_EVAL_ACCURACY = 0.8
VIDEO_REPORT = "report/README.md"
DRIVE_FILE_LINK = re.compile(r"https://drive\.google\.com/(?:file/d/|open\?id=)[\w-]+")


def count_todos(text: str) -> int:
    """Số chỗ còn ``TODO`` chưa điền. Chữ ``TODO`` nằm trong dấu backtick chỉ là lời giải thích."""
    return re.sub(r"`[^`\n]*`", "", text).count("TODO")


def cmd_check(args: argparse.Namespace) -> int:
    try:
        cfg = load_config()
        for key, value in cfg.summary().items():
            print(f"  {key:<18} {value}")
        cfg.validate()
        kb = KnowledgeBase.from_file(cfg.knowledge_path)
    except (ConfigError, ValueError) as exc:
        print(f"\n✗ {exc}")
        return 1
    print(f"\n✓ Cấu hình hợp lệ. Knowledge base: {len(kb)} mục.")
    if args.online:
        failed = 0
        for provider in sorted(cfg.required_providers()):
            ok, detail = ping_provider(cfg, provider)
            failed += not ok
            print(f"{'✓' if ok else '✗'} {provider}: {detail}")
        if failed:
            return 1
    print("Chạy: voice-agent run")
    return 0


def ping_provider(cfg, provider: str) -> tuple[bool, str]:
    """Gọi một API rẻ (liệt kê model) để xác nhận key dùng được. Không tốn token."""
    import httpx

    key = cfg.api_key(provider)
    requests = {
        "openai": (
            (
                cfg.llm_base_url.rstrip("/")
                if cfg.llm_base_url and provider == cfg.llm_provider
                else "https://api.openai.com/v1"
            )
            + "/models",
            {"Authorization": f"Bearer {key}"},
        ),
        "opencode": (
            (cfg.llm_base_url.rstrip("/") if cfg.llm_base_url else OPENCODE_BASE_URL) + "/models",
            {"Authorization": f"Bearer {key}", **extra_headers("opencode")},
        ),
        "anthropic": (
            "https://api.anthropic.com/v1/models",
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
        ),
        "deepgram": ("https://api.deepgram.com/v1/projects", {"Authorization": f"Token {key}"}),
        "cartesia": (
            "https://api.cartesia.ai/voices",
            {"X-API-Key": key, "Cartesia-Version": "2025-04-16"},
        ),
    }
    url, headers = requests[provider]
    try:
        status = httpx.get(url, headers=headers, timeout=15).status_code
    except httpx.HTTPError as exc:
        return False, f"không kết nối được ({exc.__class__.__name__})"
    if status == 200:
        return True, "key hợp lệ"
    if status in (401, 403):
        return False, f"key bị từ chối (HTTP {status})"
    if status == 429:
        return False, "hết quota / bị giới hạn (HTTP 429)"
    return False, f"HTTP {status}"


def _with_retriever(cfg, retriever: str | None):
    """``--retriever`` ghi đè ``KB_RETRIEVER`` trong .env."""
    if not retriever:
        return cfg
    from dataclasses import replace

    return replace(cfg, kb_retriever=retriever)


def cmd_ask(args: argparse.Namespace) -> int:
    cfg = _with_retriever(load_config(), args.retriever)
    kb = build_knowledge_base(cfg)
    result = search_knowledge(kb, cfg, " ".join(args.question))
    if not result["found"]:
        print("found=false → agent sẽ trả lời: chưa có thông tin trong tài liệu.")
        return 0
    for hit in result["results"]:
        print(f"[{hit['score']:.2f}] {hit['question']}\n       {hit['answer'][:160]}")
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    cfg = _with_retriever(load_config(), args.retriever)
    kb = build_knowledge_base(cfg)
    results = run_eval(kb, cfg, load_cases(args.path))
    for r in results:
        mark = "✓" if r.passed else "✗"
        print(f"{mark} [{r.score:.2f}] {r.case.question!r}\n    expect={r.case.expect!r}")
        if not r.passed:
            print(f"    got   ={r.got!r}")
    acc = accuracy(results)
    if isinstance(kb, SemanticKnowledgeBase) and kb.fallbacks:
        print(f"\n⚠ {kb.fallbacks} câu phải rơi về tìm kiếm từ khoá vì `claude` CLI lỗi/quá giờ.")
    print(f"\nRetrieval accuracy: {acc:.0%} ({sum(r.passed for r in results)}/{len(results)})")
    return 0 if acc >= MIN_EVAL_ACCURACY else 1


def cmd_latency(args: argparse.Namespace) -> int:
    from pathlib import Path

    values = load_latencies([Path(p) for p in args.files])
    if not values:
        print("Chưa có dòng latency nào trong các file này (cần chạy bản bot đã gắn observer).")
        return 1
    stats = summarize(values)
    print(f"Số lượt: {stats['count']}")
    print(f"Trung bình: {stats['mean']:.3f}s  p50: {stats['p50']:.3f}s")
    print(f"p90: {stats['p90']:.3f}s  max: {stats['max']:.3f}s")
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    """Chạy bộ câu hỏi bằng text với Claude CLI làm LLM, ghi transcript + in tổng hợp."""
    import time
    from pathlib import Path

    from . import simulate as sim
    from .evaluation import load_cases
    from .latency import summarize
    from .transcript import LOG_DIR

    cfg = _with_retriever(load_config(), args.retriever)
    kb = build_knowledge_base(cfg)
    if args.backend == "claude":
        llm = sim.ClaudeCliLLM(args.model, args.timeout)
    else:
        llm = sim.OpenAICompatLLM(
            args.backend, cfg.api_key(args.backend), args.model, timeout=args.timeout
        )
    judge_llm = sim.ClaudeCliLLM(args.judge_model, args.timeout)
    answers = {e.question: e.answer for e in kb.entries}
    turns, oks = [], []
    for case in load_cases(args.path):
        turn = sim.run_turn(kb, cfg, llm, case, args.style)
        ok = None
        if args.judge:
            ref = answers.get(case.expect) if case.expect else None
            ok = sim.judge(judge_llm, case.question, ref, turn.reply)
        turns.append(turn)
        oks.append(ok)
        print(f"[{turn.latency:5.1f}s] {case.question!r} -> {turn.reply[:90]!r}", flush=True)
    session = args.session or f"sim-{time.strftime('%Y%m%d-%H%M%S')}"
    path = sim.write_transcript(turns, session, Path(args.log_dir) if args.log_dir else LOG_DIR)
    inscope = [i for i, t in enumerate(turns) if t.expect is not None]
    outscope = [i for i, t in enumerate(turns) if t.expect is None]
    stats = summarize([t.latency for t in turns])
    print(f"\nTranscript: {path}  (mode=text-sim, không phải giọng nói)")
    print(f"Retrieval đúng mục: {sum(turns[i].retrieval_ok for i in inscope)}/{len(inscope)}")
    print(f"Từ chối câu ngoài phạm vi: {sum(turns[i].refused for i in outscope)}/{len(outscope)}")
    if args.judge:
        ok_in = sum(bool(oks[i]) for i in inscope)
        ok_out = sum(bool(oks[i]) for i in outscope)
        print(f"Giám khảo Claude: trong phạm vi OK {ok_in}/{len(inscope)}, "
              f"ngoài phạm vi OK {ok_out}/{len(outscope)}")  # fmt: skip
    print(f"Latency TB {stats['mean']:.2f}s  p50 {stats['p50']:.2f}s  p90 {stats['p90']:.2f}s")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Chạy Pipecat runner. Runner cần ``bot()`` nằm trong module __main__."""
    try:
        load_config().validate()
    except ConfigError as exc:
        print(f"✗ {exc}\nSửa .env rồi chạy lại (kiểm tra bằng: voice-agent check).")
        return 1
    cmd = [sys.executable, "-m", "voice_agent.bot", "--host", args.host, "--port", str(args.port)]
    print(f"→ Mở trình duyệt: http://localhost:{args.port}/client  (Ctrl+C để dừng)")
    return subprocess.call(cmd, env=os.environ.copy())


def has_video_link(text: str) -> bool:
    """Có link file Google Drive không (chỉ kiểm tra dạng link, không kiểm tra quyền xem)."""
    return DRIVE_FILE_LINK.search(text) is not None


def submission_checks() -> list[tuple[str, bool, str]]:
    """Checklist tự động trước khi nộp. Trả về (tên, pass?, chi tiết)."""
    checks: list[tuple[str, bool, str]] = []

    def doc_done(rel: str) -> None:
        path = PROJECT_ROOT / rel
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        todos = count_todos(text)
        checks.append((f"{rel} đã hoàn thiện", bool(text) and todos == 0, f"còn {todos} TODO"))

    doc_done("ARCHITECTURE.md")
    doc_done("docs/EVALUATION.md")

    report = PROJECT_ROOT / VIDEO_REPORT
    report_text = report.read_text(encoding="utf-8") if report.exists() else ""
    checks.append(
        (
            f"{VIDEO_REPORT} có link video Google Drive",
            has_video_link(report_text),
            "chưa thấy link https://drive.google.com/file/d/...",
        )
    )

    try:
        cfg = load_config()
        kb = KnowledgeBase.from_file(cfg.knowledge_path)
        checks.append(
            (
                f"Knowledge base ≥ {MIN_KB_ENTRIES} mục",
                len(kb) >= MIN_KB_ENTRIES,
                f"{len(kb)} mục",
            )
        )
        cases = load_cases(EVAL_PATH)
        out_of_scope = sum(c.expect is None for c in cases)
        checks.append(
            (
                f"Eval ≥ {MIN_EVAL_CASES} câu, ≥ {MIN_OUT_OF_SCOPE} câu ngoài phạm vi",
                len(cases) >= MIN_EVAL_CASES and out_of_scope >= MIN_OUT_OF_SCOPE,
                f"{len(cases)} câu, {out_of_scope} ngoài phạm vi",
            )
        )
        acc = accuracy(run_eval(kb, cfg, cases))
        label = f"Retrieval accuracy ≥ {MIN_EVAL_ACCURACY:.0%}"
        checks.append((label, acc >= MIN_EVAL_ACCURACY, f"{acc:.0%}"))
    except (ConfigError, ValueError, OSError) as exc:
        checks.append(("Đọc được config/KB/eval", False, str(exc)))

    tracked = subprocess.run(
        ["git", "ls-files", ".env"], cwd=PROJECT_ROOT, capture_output=True, text=True
    ).stdout.strip()
    checks.append(("Không commit .env", not tracked, "file .env đang bị track!"))
    return checks


def cmd_submission_check(args: argparse.Namespace) -> int:
    checks = submission_checks()
    for name, ok, detail in checks:
        print(f"{'✓' if ok else '✗'} {name}" + ("" if ok else f"  — {detail}"))
    failed = sum(not ok for _, ok, _ in checks)
    print("\nSẵn sàng nộp bài." if not failed else f"\nCòn {failed} mục chưa đạt.")
    return 0 if not failed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voice-agent", description="Day 26 Voice Agent hỏi đáp")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Kiểm tra .env, API key, knowledge base")
    check.add_argument("--online", action="store_true", help="Gọi thử API để xác nhận key")
    check.set_defaults(func=cmd_check)

    ask = sub.add_parser("ask", help="Thử tool search_knowledge bằng text (offline)")
    ask.add_argument("question", nargs="+")
    ask.add_argument("--retriever", choices=KB_RETRIEVERS, help="ghi đè KB_RETRIEVER")
    ask.set_defaults(func=cmd_ask)

    ev = sub.add_parser("eval", help="Đo retrieval accuracy trên eval/questions.json (offline)")
    ev.add_argument("--path", default=EVAL_PATH)
    ev.add_argument("--retriever", choices=KB_RETRIEVERS, help="ghi đè KB_RETRIEVER")
    ev.set_defaults(func=cmd_eval)

    run = sub.add_parser("run", help="Chạy voice agent, mở http://localhost:7860/client")
    run.add_argument("--host", default="localhost")
    run.add_argument("--port", type=int, default=7860)
    run.set_defaults(func=cmd_run)

    simp = sub.add_parser("simulate", help="Chạy bộ câu hỏi bằng text, Claude CLI làm LLM")
    simp.add_argument("--path", default=EVAL_PATH)
    simp.add_argument("--retriever", choices=KB_RETRIEVERS, help="ghi đè KB_RETRIEVER")
    simp.add_argument("--backend", choices=("claude", "opencode", "openai"), default="claude")
    simp.add_argument("--model", default="haiku", help="model (haiku cho claude, tên model khác)")
    simp.add_argument("--style", choices=("default", "short"), default="default")
    simp.add_argument("--judge", action="store_true", help="nhờ Claude chấm đúng/bịa")
    simp.add_argument("--judge-model", default="sonnet")
    simp.add_argument("--timeout", type=float, default=90.0)
    simp.add_argument("--session", help="tên phiên, mặc định theo giờ")
    simp.add_argument("--log-dir", help="mặc định logs/")
    simp.set_defaults(func=cmd_simulate)

    lat = sub.add_parser("latency", help="Trung bình / p90 latency từ transcript JSONL")
    lat.add_argument("files", nargs="+", help="logs/transcript-*.jsonl")
    lat.set_defaults(func=cmd_latency)

    sub.add_parser("submission-check", help="Checklist trước khi nộp bài").set_defaults(
        func=cmd_submission_check
    )
    return parser


def _use_utf8_output() -> None:
    """Windows redirect/pipe dùng cp1252 sẽ crash khi in ✓ ✗ tiếng Việt; ép UTF-8."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _use_utf8_output()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
