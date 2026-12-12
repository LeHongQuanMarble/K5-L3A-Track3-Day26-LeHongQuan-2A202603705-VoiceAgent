# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV (hoặc tên nhóm): Lê Hồng Quân — 2A202603705
- Lớp (L3A / L3B): L3A
- Domain đã chọn: Git và GitHub cho sinh viên

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: https://drive.google.com/file/d/1x2dRjePgeMaTg8G34h1DIJLaxZF-amQn/view?usp=sharing

Video 70 giây, quay màn hình trang `/client` trong phiên WebRTC thật với cấu hình chốt (V2). Có đủ: trả lời đúng (tải dự án → `git clone`), từ chối (thời tiết Hà Nội), ngắt lời (bot đang giải thích pull request thì bị chen ngang, transcript ghi `interrupted=true`). Giọng người hỏi là giọng TTS, không phải giọng người nộp (xem khai báo AI bên dưới).

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| Claude Code (Anthropic) | Viết `knowledge/faq.md` và `eval/questions.json`; code bài nâng cao A (`semantic.py`, retriever dùng `claude -p`, `eval/questions_semantic.json`), B (`get_current_time`), C (`latency.py`, lệnh `voice-agent latency`), D (`idle.py`), retriever embedding (`embedding.py`, `providers.py`, nhánh LLM `opencode`), `simulate.py`, tham số `STT_PROMPT`, kèm test; viết `ARCHITECTURE.md` và `docs/EVALUATION.md`. |
| Claude Code + OpenAI TTS | Đo giọng nói ngày 12/12/2026: Claude Code viết `scripts/make_voice_clips.py` (đọc câu hỏi bằng OpenAI TTS) và `scripts/voice_drive.py` (phát clip vào micro giả của Chromium, bot thật qua WebRTC), chạy các cấu hình V0–V3 và quay video demo. **Giọng người hỏi trong transcript và video là giọng TTS, không phải giọng người nộp**; mọi latency/transcript là số đo thật của bot từ các lần chạy đó (`logs/transcript-voice-*.jsonl`), không viết tay. |

Không dùng AI thì ghi "Không sử dụng".
