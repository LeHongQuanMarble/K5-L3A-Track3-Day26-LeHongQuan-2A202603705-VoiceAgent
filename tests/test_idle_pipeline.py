"""Bài D, mức tích hợp: bộ đếm im lặng thật của Pipecat + IdlePolicy, không cần mic/API.

Giả lập ``transport.output()``: mỗi câu bot nói kèm BotStarted/BotStoppedSpeakingFrame, vì bộ
đếm chỉ chạy sau khi bot nói xong.
"""

from __future__ import annotations

import asyncio

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    EndFrame,
    TTSSpeakFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.workers.runner import WorkerRunner

from voice_agent.idle import IdlePolicy


class FakeOutput(FrameProcessor):
    def __init__(self):
        super().__init__()
        self.spoken: list[str] = []

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        await self.push_frame(frame, direction)
        if isinstance(frame, TTSSpeakFrame):
            self.spoken.append(frame.text)
            await self.push_frame(BotStartedSpeakingFrame(), FrameDirection.UPSTREAM)
            await self.push_frame(BotStoppedSpeakingFrame(), FrameDirection.UPSTREAM)


async def test_silence_prompts_once_then_says_goodbye_and_ends_session():
    user_aggregator, _ = LLMContextAggregatorPair(
        LLMContext(), user_params=LLMUserAggregatorParams(user_idle_timeout=0.3)
    )
    output = FakeOutput()
    worker = PipelineWorker(Pipeline([user_aggregator, output]), params=PipelineParams())
    policy = IdlePolicy("Bạn còn câu hỏi nào không?", "Chào bạn!")

    @user_aggregator.event_handler("on_user_turn_idle")
    async def on_idle(aggregator):
        step = policy.on_idle()
        frames = [TTSSpeakFrame(step.text)]
        if step.end_session:
            frames.append(EndFrame())
        await worker.queue_frames(frames)

    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await worker.queue_frames([TTSSpeakFrame("Xin chào")])
    await asyncio.wait_for(runner.run(), timeout=10)  # run() chỉ trả về khi EndFrame đã tới

    assert output.spoken == ["Xin chào", "Bạn còn câu hỏi nào không?", "Chào bạn!"]
