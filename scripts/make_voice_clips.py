"""Tạo file WAV "người hỏi" cho phiên giọng nói tự động (scripts/voice_drive.py).

Giọng người hỏi là TTS của OpenAI (giọng khác với bot), KHÔNG phải người thật. Mỗi câu trong
eval/questions.json thành một file clips/qNN.wav; thêm vài câu dùng cho video demo.

Chạy:  python scripts/make_voice_clips.py [--out .cache/voice-clips]
Cần OPENAI_API_KEY trong .env. File âm thanh nằm trong .cache/ (đã gitignore), không commit.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
VOICES = ("onyx", "shimmer", "nova", "ash")
EXTRA = {
    # Câu dài để bot nói lâu, dùng cho tình huống ngắt lời trong video.
    "demo_long": "Giải thích kỹ cho mình về pull request được không, nói chi tiết nhé",
    "demo_interrupt": "Thôi dừng lại, cho mình hỏi lệnh đẩy code lên github là gì",
    "demo_hello": "Chào bạn",
}
# Câu viết không dấu trong eval là phép thử cho bản chữ; khi nói thành tiếng thì luôn có dấu.
SPOKEN = {"tao nhanh moi de lam tinh nang": "tạo nhánh mới để làm tính năng"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / ".cache" / "voice-clips"))
    ap.add_argument("--voice", default="auto", help="auto = xoay vòng VOICES")
    ap.add_argument("--tries", type=int, default=8)
    ap.add_argument("--model", default="gpt-4o-mini-tts")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    items = {
        f"q{i:02d}": SPOKEN.get(q["question"], q["question"]) for i, q in enumerate(questions, 1)
    } | EXTRA
    report = {}
    for name, text in items.items():
        path = out / f"{name}.wav"
        if path.exists():
            continue
        # TTS tiếng Việt của OpenAI hay đọc lơ lớ (vd. "giá vàng" thành "Závan"). Lần chạy đầu
        # (logs/transcript-voice-c0.jsonl) dùng clip chưa lọc nên STT sai nhiều. Vì vậy mỗi clip
        # được sinh lại tối đa --tries lần, xoay vòng giọng, tới khi STT đọc lại khớp câu gốc.
        # Lọc như vậy thiên vị clip "dễ nghe" với chính STT này: không dùng để đo độ chính xác STT.
        for attempt in range(args.tries):
            voice = VOICES[attempt % len(VOICES)] if args.voice == "auto" else args.voice
            heard = synth(client, args.model, voice, text, path)
            if norm(heard) == norm(text):
                break
        report[name] = {
            "text": text,
            "voice": voice,
            "tries": attempt + 1,
            "heard": heard,
            "match": norm(heard) == norm(text),
        }
        print(name, report[name])
    (out / "check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")
    (out / "index.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), "utf-8")


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", s.lower()).split())


def synth(client: OpenAI, model: str, voice: str, text: str, path: Path) -> str:
    """Sinh một clip, chuẩn hoá WAV, trả về câu STT nghe lại được."""
    with client.audio.speech.with_streaming_response.create(
        model=model,
        voice=voice,
        input=text,
        response_format="wav",
        instructions="Nói tiếng Việt chuẩn giọng Hà Nội, rõ ràng, tốc độ vừa.",
    ) as resp:
        resp.stream_to_file(path)
    # WAV từ stream có header độ dài sai; chuẩn hoá về 48 kHz mono cho Chromium, thêm 0,4s
    # im lặng ở đầu (như người thật hít hơi trước khi nói) để VAD kịp bắt âm tiết đầu.
    tmp = path.with_suffix(".tmp.wav")
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(path),
            "-af",
            "adelay=400",
            "-ar",
            "48000",
            "-ac",
            "1",
            str(tmp),
        ],
        check=True,
    )
    tmp.replace(path)
    with path.open("rb") as fh:
        result = client.audio.transcriptions.create(
            model="gpt-4o-transcribe", file=fh, language="vi"
        )
    return result.text


if __name__ == "__main__":
    main()
