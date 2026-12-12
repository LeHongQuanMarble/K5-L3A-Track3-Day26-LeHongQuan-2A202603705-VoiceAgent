"""Xử lý im lặng và kết thúc hội thoại (bài nâng cao D).

``IdlePolicy`` là máy trạng thái thuần Python: lần im lặng đầu tiên bot hỏi "còn câu hỏi
nào không?", lần thứ hai bot chào rồi kết thúc. Người dùng nói lại thì đếm lại từ đầu.
``bot.py`` chỉ nối sự kiện ``on_user_turn_idle`` của Pipecat vào đây.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class IdleAction(Enum):
    PROMPT = "prompt"
    FAREWELL = "farewell"


@dataclass(frozen=True)
class IdleStep:
    action: IdleAction
    text: str
    end_session: bool


class IdlePolicy:
    def __init__(self, prompt: str, farewell: str, max_prompts: int = 1):
        if max_prompts < 0:
            raise ValueError("max_prompts phải >= 0")
        self.prompt = prompt
        self.farewell = farewell
        self.max_prompts = max_prompts
        self._prompts_sent = 0

    def on_idle(self) -> IdleStep:
        """Gọi mỗi khi hết thời gian im lặng; trả về việc bot cần làm."""
        if self._prompts_sent < self.max_prompts:
            self._prompts_sent += 1
            return IdleStep(IdleAction.PROMPT, self.prompt, end_session=False)
        return IdleStep(IdleAction.FAREWELL, self.farewell, end_session=True)

    def on_user_spoke(self) -> None:
        """Người dùng đã nói: lần im lặng tiếp theo lại bắt đầu bằng câu hỏi nhắc."""
        self._prompts_sent = 0
