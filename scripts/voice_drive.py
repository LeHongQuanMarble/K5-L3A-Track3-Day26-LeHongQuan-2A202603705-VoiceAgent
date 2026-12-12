"""Lái một phiên giọng nói THẬT qua WebRTC, thay micro bằng file WAV.

Bot chạy như bình thường (`voice-agent run`): VAD, STT, LLM, tool, TTS đều thật. Chỉ có người
hỏi là giọng TTS tạo sẵn bởi scripts/make_voice_clips.py, phát vào micro giả của Chromium.
Script chờ bot trả lời (đọc transcript JSONL trong logs/) rồi mới hỏi câu tiếp theo.

Chạy (Python có playwright, bot đang chạy ở localhost:7860):
  python3 scripts/voice_drive.py --tag c0 q01 q02 ...      # hỏi lần lượt
  python3 scripts/voice_drive.py --tag demo --video demo.mp4 demo_hello q04 q20 \\
      demo_long+demo_interrupt                               # "a+b": b chen ngang khi bot nói a

Transcript được đổi tên thành logs/transcript-voice-<tag>.jsonl. Không ghi audio vào repo.
"""

from __future__ import annotations

import argparse
import base64
import glob
import json
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"
CLIPS = ROOT / ".cache" / "voice-clips"

INIT_JS = r"""
(() => {
  const ctx = new AudioContext({sampleRate: 48000});
  const mic = ctx.createMediaStreamDestination();   // micro giả gửi cho bot
  const rec = ctx.createMediaStreamDestination();   // bản thu cho video (người + bot)
  window.__playClip = async (b64) => {
    await ctx.resume();
    const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
    const buf = await ctx.decodeAudioData(bytes.buffer);
    const src = ctx.createBufferSource();
    src.buffer = buf; src.connect(mic); src.connect(rec); src.start();
    return buf.duration;
  };
  const gum = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  navigator.mediaDevices.getUserMedia = async (c) => {
    if (c && c.audio && !c.video) {
      await ctx.resume();
      return new MediaStream(mic.stream.getAudioTracks());
    }
    return gum(c);
  };
  const PC = window.RTCPeerConnection;
  window.RTCPeerConnection = function (...a) {
    const pc = new PC(...a);
    pc.addEventListener('track', e => {
      if (e.track.kind !== 'audio') return;
      const ms = new MediaStream([e.track]);
      const el = new Audio(); el.srcObject = ms; el.muted = true; el.play().catch(() => {});
      ctx.createMediaStreamSource(ms).connect(rec);
    });
    return pc;
  };
  window.RTCPeerConnection.prototype = PC.prototype;
  window.__startRec = () => {
    const r = new MediaRecorder(rec.stream, {mimeType: 'audio/webm;codecs=opus'});
    window.__chunks = []; r.ondataavailable = e => window.__chunks.push(e.data);
    r.start(500); window.__rec = r; return Date.now();
  };
  window.__stopRec = () => new Promise(res => {
    window.__rec.onstop = async () => {
      const b = new Blob(window.__chunks, {type: 'audio/webm'});
      const s = new Uint8Array(await b.arrayBuffer()); let out = '';
      for (let i = 0; i < s.length; i += 0x8000)
        out += String.fromCharCode(...s.subarray(i, i + 0x8000));
      res(btoa(out));
    };
    window.__rec.stop();
  });
})();
"""


def rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def newest_transcript(after: float) -> Path | None:
    files = [Path(p) for p in glob.glob(str(LOGS / "transcript-*.jsonl"))]
    files = [p for p in files if p.stat().st_mtime >= after and "voice-" not in p.name]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def wait_answer(path: Path, since: float, timeout: float = 90.0, quiet: float = 2.0) -> None:
    """Chờ bot NÓI XONG một lượt sau `since` (dòng assistant có cờ `interrupted`, ghi khi lượt
    kết thúc), rồi chờ thêm `quiet` giây không có dòng mới."""
    end = time.time() + timeout
    while time.time() < end:
        rs = [r for r in rows(path) if r["ts"] >= since]
        if any(r["role"] == "assistant" and "interrupted" in r for r in rs):
            last = max(r["ts"] for r in rs)
            if time.time() - last >= quiet:
                return
        time.sleep(0.3)
    print("  ! hết thời gian chờ câu trả lời")


def wait_role(path: Path, since: float, role: str, timeout: float = 30.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if any(r["role"] == role and r["ts"] >= since for r in rows(path)):
            return True
        time.sleep(0.1)
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--url", default="http://localhost:7860/client/")
    ap.add_argument("--video", help="ghi video .mp4 (màn hình client + tiếng người hỏi và bot)")
    ap.add_argument("--barge-delay", type=float, default=4.0, help="giây sau khi bot bắt đầu nói")
    args = ap.parse_args()

    clip_b64 = {}
    for spec in args.clips:
        for name in spec.split("+"):
            clip_b64[name] = base64.b64encode((CLIPS / f"{name}.wav").read_bytes()).decode()

    exe = glob.glob(str(Path.home() / ".cache/ms-playwright/chromium-*/chrome-linux*/chrome"))[0]
    vdir = ROOT / ".cache" / "video"
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=exe,
            args=["--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"],
        )
        ctx_kwargs = {"viewport": {"width": 1280, "height": 720}}
        if args.video:
            size = {"width": 1280, "height": 720}
            ctx_kwargs |= {"record_video_dir": str(vdir), "record_video_size": size}
        context = browser.new_context(**ctx_kwargs)
        context.add_init_script(INIT_JS)
        page = context.new_page()
        page_t0 = time.time()
        page.goto(args.url)
        page.wait_for_timeout(2500)  # chờ client khởi tạo thiết bị, bấm sớm quá thì không kết nối
        page.get_by_role("button", name="Connect").click()
        rec_t0 = page.evaluate("window.__startRec()") / 1000 if args.video else 0
        t_connect = time.time() - 1
        # Chờ lời chào của bot.
        path = None
        for _ in range(300):
            path = newest_transcript(t_connect)
            if path and any(r["role"] == "assistant" for r in rows(path)):
                break
            time.sleep(0.2)
        assert path, "không thấy transcript — bot có đang chạy không?"
        wait_answer(path, t_connect, quiet=2.0)
        print("transcript:", path.name)

        for spec in args.clips:
            names = spec.split("+")
            t = time.time()
            print(f"> {spec}")
            dur = page.evaluate("b => window.__playClip(b)", clip_b64[names[0]])
            if len(names) > 1:
                # Ngắt lời: chờ bot bắt đầu nói (dòng latency) rồi chen câu thứ hai vào.
                if wait_role(path, t, "latency"):
                    time.sleep(args.barge_delay)
                t = time.time()
                page.evaluate("b => window.__playClip(b)", clip_b64[names[1]])
            else:
                time.sleep(dur)
            wait_answer(path, t)

        audio_b64 = page.evaluate("window.__stopRec()") if args.video else None
        page.get_by_role("button", name="Disconnect").click()
        time.sleep(2)
        video_path = page.video.path() if args.video else None
        context.close()
        browser.close()

    final = LOGS / f"transcript-voice-{args.tag}.jsonl"
    path.rename(final)
    print("→", final.relative_to(ROOT))

    if args.video:
        audio = vdir / "audio.webm"
        audio.write_bytes(base64.b64decode(audio_b64))
        offset = max(0.0, rec_t0 - page_t0)
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(video_path),
                "-itsoffset",
                f"{offset:.3f}",
                "-i",
                str(audio),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                args.video,
            ],
            check=True,
        )
        print("video →", args.video, f"(audio offset {offset:.2f}s)")


if __name__ == "__main__":
    main()
