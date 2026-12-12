"""Đo latency tự động (bài nâng cao C).

Latency của một lượt = từ lúc người dùng ngừng nói (``UserStoppedSpeakingFrame``) đến lúc bot
bắt đầu phát tiếng (``BotStartedSpeakingFrame``). ``LatencyTracker`` là logic thuần Python để
test offline; ``LatencyObserver`` chỉ là lớp mỏng gắn vào pipeline Pipecat và ghi mỗi lượt
vào transcript JSONL dưới dạng ``{"role": "latency", "seconds": ...}``.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from pathlib import Path

from .transcript import TranscriptLogger, read_transcript

LATENCY_ROLE = "latency"


class LatencyTracker:
    """Ghép cặp "người dùng ngừng nói" → "bot bắt đầu nói"."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._user_stopped_at: float | None = None

    def user_stopped(self) -> None:
        self._user_stopped_at = self._clock()

    def user_started(self) -> None:
        """Người dùng nói tiếp thì lượt chờ trước đó không còn hợp lệ."""
        self._user_stopped_at = None

    def bot_started(self) -> float | None:
        """Trả về latency (giây) nếu đang có lượt chờ; mỗi lượt chỉ tính một lần."""
        if self._user_stopped_at is None:
            return None
        seconds = self._clock() - self._user_stopped_at
        self._user_stopped_at = None
        return round(seconds, 3)


def percentile(values: list[float], pct: float) -> float:
    """Percentile kiểu nearest-rank. ``values`` phải không rỗng."""
    if not values:
        raise ValueError("percentile của danh sách rỗng")
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        return {"count": 0}
    return {
        "count": len(values),
        "mean": round(sum(values) / len(values), 3),
        "p50": percentile(values, 50),
        "p90": percentile(values, 90),
        "max": max(values),
    }


def load_latencies(paths: list[Path]) -> list[float]:
    values: list[float] = []
    for path in paths:
        for row in read_transcript(Path(path)):
            if row.get("role") == LATENCY_ROLE and isinstance(row.get("seconds"), int | float):
                values.append(float(row["seconds"]))
    return values


def make_observer(transcript: TranscriptLogger):
    """Dựng observer Pipecat. Import Pipecat muộn để module này test được không cần mạng."""
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        UserStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class LatencyObserver(BaseObserver):
        def __init__(self):
            super().__init__()
            self.tracker = LatencyTracker()

        async def on_push_frame(self, data: FramePushed):
            if not data.first_push:
                return
            frame = data.frame
            if isinstance(frame, UserStoppedSpeakingFrame):
                self.tracker.user_stopped()
            elif isinstance(frame, UserStartedSpeakingFrame):
                self.tracker.user_started()
            elif isinstance(frame, BotStartedSpeakingFrame):
                seconds = self.tracker.bot_started()
                if seconds is not None:
                    transcript.write(LATENCY_ROLE, f"{seconds:.3f}s", seconds=seconds)

    return LatencyObserver()
