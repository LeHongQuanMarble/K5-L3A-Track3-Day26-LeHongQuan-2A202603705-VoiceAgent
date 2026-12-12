# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV (hoặc tên nhóm): Lê Hồng Quân — 2A202603705
- Lớp (L3A / L3B): L3A
- Domain đã chọn: Git và GitHub cho sinh viên

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: <dán link Google Drive vào đây>

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| Claude Code (Anthropic) | Viết `knowledge/faq.md` và `eval/questions.json`; code bài nâng cao A (`semantic.py`, retriever dùng `claude -p`, và `eval/questions_semantic.json`), B (`get_current_time`), C (`latency.py`, lệnh `voice-agent latency`) D (`idle.py`) và retriever embedding thật (`embedding.py`, `providers.py`, nhánh LLM `opencode`) kèm test; điền các phần không cần đo thật của `ARCHITECTURE.md` và `docs/EVALUATION.md`. Phần `simulate.py` (mô phỏng chữ bằng Claude CLI, test) và các số trong `ARCHITECTURE.md` mục 4 / `docs/EVALUATION.md` mục 2–4 do Claude Code chạy thật `voice-agent simulate` và điền; đó là số liệu chữ, không phải giọng nói. Transcript giọng nói, latency giọng nói và video chưa có: người nộp phải tự đo/quay. |

Không dùng AI thì ghi "Không sử dụng".
