from __future__ import annotations

import pytest

from voice_agent.cli import main
from voice_agent.latency import LatencyTracker, load_latencies, percentile, summarize
from voice_agent.transcript import TranscriptLogger


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def test_tracker_measures_user_stop_to_bot_start():
    clock = FakeClock()
    tracker = LatencyTracker(clock)
    tracker.user_stopped()
    clock.now += 0.8124
    assert tracker.bot_started() == 0.812
    assert tracker.bot_started() is None  # mỗi lượt chỉ tính một lần


def test_tracker_ignores_bot_speech_without_user_turn():
    assert LatencyTracker(FakeClock()).bot_started() is None  # lời chào đầu phiên


def test_tracker_resets_when_user_resumes_speaking():
    clock = FakeClock()
    tracker = LatencyTracker(clock)
    tracker.user_stopped()
    clock.now += 0.3
    tracker.user_started()
    clock.now += 2.0
    assert tracker.bot_started() is None


def test_percentile_nearest_rank():
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    assert percentile(values, 50) == 5.0
    assert percentile(values, 90) == 9.0
    assert percentile([2.5], 90) == 2.5
    with pytest.raises(ValueError):
        percentile([], 90)


def test_summarize_empty_and_filled():
    assert summarize([]) == {"count": 0}
    stats = summarize([1.0, 2.0, 3.0])
    assert stats["count"] == 3 and stats["mean"] == 2.0 and stats["max"] == 3.0


def _write_session(tmp_path, name, seconds):
    log = TranscriptLogger(name, log_dir=tmp_path)
    log.write("user", "xin chào")
    for s in seconds:
        log.write("latency", f"{s:.3f}s", seconds=s)
    return log.path


def test_load_latencies_reads_only_latency_rows(tmp_path):
    path = _write_session(tmp_path, "a", [0.5, 1.5])
    assert load_latencies([path]) == [0.5, 1.5]


def test_latency_cli_prints_mean_and_p90(tmp_path, capsys):
    path = _write_session(tmp_path, "b", [1.0, 2.0, 3.0, 4.0])
    assert main(["latency", str(path)]) == 0
    out = capsys.readouterr().out
    assert "Số lượt: 4" in out and "Trung bình: 2.500s" in out and "p90: 4.000s" in out


def test_latency_cli_without_data_fails(tmp_path, capsys):
    path = _write_session(tmp_path, "c", [])
    assert main(["latency", str(path)]) == 1


def test_observer_can_be_built(tmp_path):
    from voice_agent.latency import make_observer

    assert make_observer(TranscriptLogger("d", log_dir=tmp_path)) is not None
