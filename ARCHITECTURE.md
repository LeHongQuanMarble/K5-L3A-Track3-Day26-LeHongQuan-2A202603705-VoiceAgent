# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

Mô tả luồng từ âm thanh người dùng đến âm thanh trả lời, gồm transport, VAD, STT, LLM, tool,
TTS và nơi ghi transcript. Sửa sơ đồ nếu bạn thay đổi pipeline.

```text
Mic ─► WebRTC ─► VAD ─► STT ─► LLM ◄──► search_knowledge
                                │
Loa ◄── WebRTC ◄──────── TTS ◄──┘
```

**Domain:** Git và GitHub cho sinh viên (knowledge base 19 mục trong `knowledge/faq.md`).
**Người dùng mục tiêu:** sinh viên mới học làm việc nhóm bằng Git. **Phạm vi:** khái niệm và
lệnh cơ bản (repo, commit, branch, merge, pull request, fork, gitignore, hoàn tác, GitHub
Actions, xử lý khi lỡ lộ API key). Mọi thứ khác (giá vàng, thời tiết, nấu ăn…) là ngoài phạm vi.

Ngoài `search_knowledge`, agent có tool thứ hai `get_current_time` (giờ Việt Nam) vì giờ hiện
tại thay đổi từng giây nên không thể nằm trong tài liệu (xem mục 7, bài nâng cao B).

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | OpenAI `gpt-4o-transcribe` | `AGENT_LANGUAGE=vi` | Mặc định của `.env.example`; chưa so sánh provider khác (xem mục 4) |
| LLM | OpenAI `gpt-4.1-mini` | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300` | Mặc định `.env.example`; nhiệt độ thấp để bám tài liệu, 300 token đủ cho 3 câu ngắn |
| TTS | OpenAI `gpt-realtime-2.1-mini`, giọng `marin` | `TTS_SPEED=1.0` | Mặc định `.env.example` |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Mặc định `.env.example`; cho phép ngắt lời để demo barge-in |
| Knowledge base | `knowledge/faq.md`, 19 mục, tự soạn lại về Git/GitHub cơ bản | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Với `KB_MIN_SCORE=0.2`, 4/4 câu ngoài phạm vi trong `eval/questions.json` bị từ chối đúng (xem `docs/EVALUATION.md`) |

## 3. Grounding và an toàn

- **System prompt** (`prompts.py`) bắt buộc: luôn trả lời tiếng Việt; không markdown/emoji vì
  câu trả lời được đọc thành tiếng; tối đa 3 câu ngắn; mọi câu hỏi kiến thức phải gọi
  `search_knowledge` trước và chỉ dùng kết quả tool; chỉ gọi `get_current_time` khi hỏi giờ/ngày.
- **`found=false`:** tool trả `found=false` và danh sách rỗng, nên LLM không có dữ liệu để bịa;
  prompt bắt nói câu từ chối cố định "Xin lỗi, mình chưa có thông tin này trong tài liệu." rồi gợi
  ý chủ đề khác.
- **Câu mơ hồ/STT nghe sai:** prompt yêu cầu hỏi lại một câu ngắn.
- **Log:** transcript JSONL chỉ ghi chữ (vai, nội dung, cờ `interrupted`, latency từng lượt), không
  ghi audio và không ghi API key. `logs/*` nằm trong `.gitignore`.

## 4. Thí nghiệm tuning

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`.env.example`) | TODO | TODO | TODO | TODO |
| 1 | TODO | TODO | TODO | TODO | TODO |
| 2 | TODO | TODO | TODO | TODO | TODO |
| 3 | TODO | TODO | TODO | TODO | TODO |

> Bảng trên chưa có số: latency và số lần bị cắt lời phải đo bằng giọng nói thật (cần API key và
> micro). Cách đo: chạy `voice-agent run`, hỏi cùng 5 câu cho mỗi cấu hình, rồi
> `voice-agent latency logs/transcript-<session>.jsonl` (bài nâng cao C) để lấy trung bình và p90.

Kết luận cấu hình chốt và trade-off: TODO (điền sau khi có số đo)

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Retrieval offline: 4/4 câu ngoài phạm vi trả `found=false`. Bằng giọng nói: TODO |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | TODO (chưa thử bằng giọng nói) |
| Người dùng ngắt lời | Bot dừng nói và nghe câu mới (`ALLOW_INTERRUPTIONS=true`); transcript đánh dấu `interrupted` | TODO (chưa thử bằng giọng nói) |
| Provider lỗi 401/429/timeout | `voice-agent check --online` báo rõ key bị từ chối (401/403), hết quota (429) hoặc không kết nối được trước khi chạy | Đã có test cho cấu hình; chưa thử gọi API thật |
| Người dùng im lặng lâu | Với `IDLE_TIMEOUT_SECS>0`: lần 1 hỏi "Bạn còn câu hỏi nào không?", lần 2 chào rồi đóng phiên; nói lại thì đếm lại. Mặc định 0 = tắt, bot chờ vô thời hạn | Pipeline Pipecat thật với bộ đếm im lặng thật (không mic): `tests/test_idle_pipeline.py`. Chưa thử bằng giọng nói |

## 6. Reproducibility

- Python 3.14.10, `pipecat-ai` 1.18.0, Linux (Arch). Model mặc định như mục 2.
- Cài đặt và kiểm tra: `python -m pip install -e ".[dev]"`, `ruff check . && pytest -q`
  (67 test), `voice-agent eval`, `voice-agent submission-check`.
- Chạy: `voice-agent run` rồi mở <http://localhost:7860/client>.
- Phần cứng/mạng khi đo latency: TODO (ghi khi đo).

## 7. Bài nâng cao đã làm

**B. Tool thứ hai `get_current_time`** (`tools.py`, đăng ký trong `bot.py`, prompt cập nhật).
Logic thuần Python nhận đồng hồ giả để test (`tests/test_time_tool.py`, gồm ca qua ngày mới do
lệch UTC+7). Trước khi có tool, `voice-agent ask "bây giờ là mấy giờ"` và
`"hôm nay là thứ mấy"` đều trả `found=false` (bot phải từ chối). Sau khi có tool, handler trả
giờ, thứ, ngày theo GMT+7. Chưa có transcript giọng nói chứng minh LLM chọn đúng tool.

**C. Đo latency tự động** (`latency.py`, `voice-agent latency`). Observer Pipecat bắt
`UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` và ghi dòng `role=latency` vào transcript
JSONL; lệnh `voice-agent latency logs/transcript-*.jsonl` in số lượt, trung bình, p50, p90, max.
Logic ghép cặp và percentile được test bằng đồng hồ giả (`tests/test_latency.py`). Chưa chạy
trên phiên giọng nói thật nên chưa có số liệu latency.

**A. Retrieval theo nghĩa bằng Claude Code CLI** (`semantic.py`, `KB_RETRIEVER=claude-cli`).
Claude không có API embedding và máy làm bài không có OpenAI key, nên thay vì tính vector,
`SemanticKnowledgeBase` đưa danh sách heading (kèm 140 ký tự đầu của câu trả lời) và câu hỏi cho
`claude -p --model haiku --tools ""` để chọn tối đa `KB_TOP_K` mục gần nghĩa nhất. Giữ nguyên
`KnowledgeBase.search(query, top_k, min_score) -> list[Hit]` nên `tools.py`/`evaluation.py` không
đổi; điểm của hit suy từ thứ hạng (1.0, 0.8, 0.6…). Quyết định thiết kế:
- Mặc định vẫn là `keyword`: mỗi câu hỏi mới qua CLI mất khoảng 5 giây (đo thật, xem
  `docs/EVALUATION.md` mục 5), quá chậm cho hội thoại giọng nói. Handler tool chạy
  `asyncio.to_thread` để không chặn luồng âm thanh khi dùng `claude-cli`.
- Cache theo (câu hỏi chuẩn hoá, hash nội dung KB + phiên bản prompt) ở `.cache/semantic.json`
  (đã `.gitignore`); chạy lại eval gần như tức thì.
- CLI lỗi/quá `KB_CLAUDE_TIMEOUT` thì rơi về tìm kiếm từ khoá (`fallbacks` được đếm), kết quả lỗi
  không bị cache.
- Câu hỏi truyền qua stdin, CLI chạy không công cụ và không lưu phiên.
- Giới hạn đã đo: đầu ra của mô hình không ổn định giữa các lần chạy, và một lần đã khớp nhầm câu
  ngoài phạm vi vào một mục (xem mục 5 của `docs/EVALUATION.md`).

**D. Xử lý im lặng và kết thúc hội thoại** (`idle.py`, `bot.py`). `IdlePolicy` là máy trạng thái
thuần Python; `bot.py` đặt `user_idle_timeout=IDLE_TIMEOUT_SECS` cho user aggregator và nối sự
kiện `on_user_turn_idle` vào policy. Lần 1 bot nói `IDLE_PROMPT`; lần 2 nói `IDLE_FAREWELL` rồi
gửi `EndFrame` (đi sau lời chào nên bot nói xong mới đóng). Bộ đếm của Pipecat chỉ chạy sau khi
bot nói xong và bị huỷ khi người dùng bắt đầu nói. Lời nhắc và lời chào được ghi vào transcript
với trường `idle`. `IDLE_TIMEOUT_SECS` trong (0, 3) bị từ chối vì sẽ ngắt người đang suy nghĩ.
