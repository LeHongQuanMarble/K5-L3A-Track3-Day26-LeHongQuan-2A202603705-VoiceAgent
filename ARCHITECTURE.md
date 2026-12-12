# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn dấu việc chưa làm.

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
| STT | OpenAI `gpt-4o-transcribe` | `AGENT_LANGUAGE=vi`, `STT_PROMPT` = câu ngữ cảnh + danh sách thuật ngữ Git | Không có prompt, STT nghe sai thuật ngữ xen tiếng Anh ("Fetch va pou", ra cả chữ Lào/Thái); có prompt nghe đúng 20/23 câu (không prompt: 14/23) (mục 4, V2) |
| LLM | OpenAI `gpt-4.1-mini` | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300` | Mặc định `.env.example`; nhiệt độ thấp để bám tài liệu, 300 token đủ cho 3 câu ngắn |
| TTS | OpenAI `gpt-realtime-2.1-mini`, giọng `marin` | `TTS_SPEED=1.0` | Mặc định `.env.example` |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | 0.2s cắt 23 câu thành 36 đoạn STT; 0.6s còn 24 đoạn, latency chỉ tăng ~0,1s (mục 4, V1) |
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

### 4a. Đo bằng giọng nói qua WebRTC (12/12/2026)

**Cách đo.** Bot chạy thật bằng `voice-agent run` (Silero VAD → STT `gpt-4o-transcribe` → LLM
`gpt-4.1-mini` + tool → TTS `gpt-realtime-2.1-mini`), client là trang `/client` mở trong Chromium
(Playwright). **Người hỏi không phải người thật**: mỗi câu của `eval/questions.json` được đọc
bằng OpenAI TTS (`scripts/make_voice_clips.py`) rồi phát vào micro giả của trình duyệt
(`scripts/voice_drive.py`), câu sau chỉ phát khi bot nói xong. Latency là số của observer bài
nâng cao C (từ `UserStoppedSpeaking` đến `BotStartedSpeaking`, gồm STT + LLM + tool + TTS byte đầu),
in bằng `voice-agent latency logs/transcript-voice-<tag>.jsonl`. Mỗi cấu hình chạy một lần.

| # | Thay đổi | Số câu | Latency TB (s) | p90 (s) | Số đoạn STT / số câu | Bị cắt lời ngoài ý muốn | STT nghe đúng ý | Trả lời đúng / từ chối đúng |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V0 | Mặc định `.env.example` cũ: `VAD_STOP_SECS=0.2`, không `STT_PROMPT` (tag `base`) | 23 | 2.67 | 3.45 | 36 / 23 | 0 | 13/23 | 16/23 |
| V1 | `VAD_STOP_SECS=0.6` (tag `vad06`) | 23 | 2.76 | 3.39 | 24 / 23 | 0 | 14/23 | không chấm (STT sai quá nhiều) |
| V2 | V1 + `STT_PROMPT` thuật ngữ Git (tag `vad06p`) | 23 | 3.00 | 3.56 | 24 / 23 | 0 | 20/23 | 21/23 (+1 câu hỏi lại, không bịa) |
| V3 | V2 + `LLM_MODEL=gpt-4.1-nano` (tag `nano`) | 8 | — | — | 8 / 8 | 0 | 8/8 | 0/8: API trả 404, model đã bị OpenAI ngừng hỗ trợ, bot im lặng |

"STT nghe đúng ý" và cột cuối do Claude Code đọc transcript và đối chiếu `knowledge/faq.md`, không
phải người chấm. "Bị cắt lời ngoài ý muốn" = lượt bot có `interrupted=true` mà script không chủ ý
chen ngang. V0 và V1 có nhiều câu STT ra chữ vô nghĩa (vd. "Fetch. Va pou.", "ແຊມ ລະສືກາດກອມມິດ"
thay cho "xem lịch sử các commit"); bot khi đó hỏi lại hoặc từ chối chứ không bịa.

**Kết luận (giọng nói).** Chọn **V2**: `VAD_STOP_SECS=0.6` + `STT_PROMPT`. Lý do: với 0.2s VAD cắt
một câu thành nhiều mảnh (36 đoạn cho 23 câu), mỗi mảnh được STT nhận dạng riêng nên mất ngữ cảnh;
0.6s gần như một đoạn một câu mà latency chỉ tăng ~0,1s. `STT_PROMPT` là thay đổi lớn nhất: STT đúng
từ 14/23 lên 20/23. Đổi lại latency TB tăng ~0,24s so với V1 (prompt dài hơn, và nhiều câu được
hiểu đúng nên bot gọi tool rồi trả lời dài hơn thay vì hỏi lại ngắn). Trade-off của VAD 0.6s: người
dùng phải im 0,6s bot mới trả lời; chưa có lần nào bot cắt lời người hỏi ở cả hai mức.

**Giới hạn cần đọc kèm.** (1) Giọng hỏi là TTS, không phải người; clip được lọc bằng cách cho
chính `gpt-4o-transcribe` nghe lại và sinh lại tới khi khớp (q03 vẫn không khớp sau 16 lần), nên
số "STT nghe đúng" thiên vị có lợi cho STT và không phải độ chính xác STT với người thật. Lần chạy
đầu với clip chưa lọc (`logs/transcript-voice-c0.jsonl`, latency TB 2.59s) STT sai rất nhiều, chủ
yếu do giọng TTS đọc tiếng Việt lơ lớ; không đưa vào bảng so sánh. (2) `STT_PROMPT` liệt kê thuật
ngữ có trong bộ câu hỏi, nên V2 có lợi thế trên chính bộ này. (3) n=23, một lần chạy mỗi cấu hình.

### 4b. Mô phỏng chữ (trước khi có key, giữ để tham khảo)

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

**Lưu ý quan trọng về cách đo.** Máy làm bài không có API key STT/LLM/TTS và không có mic, nên
**không đo được latency giọng nói**. Mọi số dưới đây đo bằng `voice-agent simulate` (`simulate.py`):
cùng system prompt, cùng tool `search_knowledge` chạy thật trên KB, nhưng LLM là `claude -p` và đầu
vào/ra là chữ. Latency ở đây = từ lúc có câu hỏi đến lúc có câu trả lời chữ (tìm kiếm + gọi CLI,
gồm cả thời gian khởi động CLI), nên **không so sánh được với latency giọng nói** và phần lớn là
chi phí cố định của CLI. Transcript ghi `mode=text-sim`. Mỗi cấu hình chạy đủ 23 câu của
`eval/questions.json` (19 trong phạm vi, 4 ngoài phạm vi), một lần duy nhất.

| # | Thay đổi so với baseline | Latency TB (s) | p90 (s) | Số lần bị cắt lời | Đúng / tổng (giám khảo Claude) | Nhận xét |
| --- | --- | ---: | ---: | --- | ---: | --- |
| 0 | Baseline mô phỏng: retriever `keyword`, LLM `haiku`, prompt mặc định | 5.57 | 6.42 | không đo (không có giọng nói) | 20/23 | Retrieval 19/19, từ chối 4/4; 3 câu bị chấm trượt vì bot thêm chi tiết không có trong tài liệu |
| 1 | LLM `haiku` → `sonnet` | 5.11 | 5.46 | không đo | 19/23 | Không tốt hơn, trượt 4 câu; latency chênh nhỏ, nằm trong dao động của một lần chạy |
| 2 | Retriever `keyword` → `claude-cli` | 5.48 | 6.02 | không đo | 17/23 | Retrieval vẫn 19/19 nhưng bot thêm nhiều chi tiết ngoài tài liệu hơn (trượt 6 câu). Latency **không gồm** thời gian tìm kiếm CLI vì cả 23 câu đã nằm trong `.cache/` từ lần `eval`; câu mới tốn thêm ~5s (mục 7A) |
| 3 | Prompt thêm "trả lời đúng 1 câu ngắn" (`--style short`) | 5.28 | 5.77 | không đo | 22/23 | Câu ngắn ít chỗ để thêm chi tiết bịa; cũng sẽ ngắn khi đọc thành tiếng |
| 4 | LLM `deepseek-v4.1-flash` qua OpenCode Go (API HTTP, không qua CLI), retriever `keyword`, prompt mặc định | 2.52 | 3.07 | không đo | 23/23 | Nhanh hơn ~2x vì không phải khởi động CLI cho mỗi câu; không câu nào bị chấm thêm chi tiết |
| 5 | Như 4 nhưng retriever `embedding` (`qwen3-embedding-8b`, ngưỡng 0.41) | 3.78 | 4.43 | không đo | 20/23 | Tìm sai 1 câu (hoà điểm Fork/Branch, xem `EVALUATION.md` mục 5b); trượt 3 câu vì thêm chi tiết. Vector câu hỏi lấy từ cache nên chưa gồm ~0,7s gọi embedding |

"Đúng" = câu trong phạm vi được giám khảo (`claude -p --model sonnet`) chấm bám sát tài liệu và không
thêm thông tin ngoài tài liệu, cộng câu ngoài phạm vi bị từ chối đúng. Giám khảo là AI, không phải
người, và chấm khá khắt khe (bắt cả chi tiết nhỏ như "ở thư mục gốc dự án"), nên coi là chỉ số
tương đối giữa các cấu hình hơn là độ chính xác tuyệt đối. Với n=23 và một lần chạy mỗi cấu hình,
chênh lệch 1–2 câu và chênh lệch latency dưới 0,5s chưa đủ để kết luận.

**Kết luận.** Cho bản mô phỏng chữ, chọn cấu hình 4 (`deepseek-v4.1-flash` qua OpenCode Go +
retriever `keyword`): đúng 23/23 và nhanh nhất (2,52s). Trong nhóm dùng Claude CLI, cấu hình 3
(câu trả lời 1 câu) tốt nhất với 22/23. Đổi sang model lớn hơn hoặc retriever `claude-cli`/`embedding`
không cải thiện grounding trên bộ câu này; `claude-cli` còn thêm ~5s cho mỗi câu mới. Lưu ý giám
khảo là Claude chấm câu trả lời của chính các model Claude (cấu hình 0–3) lẫn của DeepSeek (4–5),
nên chênh 23/23 so với 20–22/23 có thể một phần do khác phong cách chứ chưa chắc DeepSeek bám tài
liệu hơn. Trade-off: câu 1 câu ngắn bớt thông tin hữu ích với người hỏi. Cấu hình giọng nói
(VAD, STT) được đo bằng giọng nói ở mục 4a; TTS giữ mặc định.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Retrieval offline: 4/4 câu ngoài phạm vi trả `found=false`. Mô phỏng chữ: 4/4 câu được bot từ chối bằng đúng câu từ chối cố định (mục 4). Bằng giọng nói: chưa kiểm tra |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | Chưa kiểm tra (cần STT thật) |
| Người dùng ngắt lời | Bot dừng nói và nghe câu mới (`ALLOW_INTERRUPTIONS=true`); transcript đánh dấu `interrupted` | Chưa kiểm tra (cần mic và pipeline thật) |
| Provider lỗi 401/429/timeout | `voice-agent check --online` báo rõ key bị từ chối (401/403), hết quota (429) hoặc không kết nối được trước khi chạy | Đã có test cho cấu hình; chưa thử gọi API thật |
| Người dùng im lặng lâu | Với `IDLE_TIMEOUT_SECS>0`: lần 1 hỏi "Bạn còn câu hỏi nào không?", lần 2 chào rồi đóng phiên; nói lại thì đếm lại. Mặc định 0 = tắt, bot chờ vô thời hạn | Pipeline Pipecat thật với bộ đếm im lặng thật (không mic): `tests/test_idle_pipeline.py`. Chưa thử bằng giọng nói |

## 6. Reproducibility

- Python 3.14.10, `pipecat-ai` 1.18.0, Linux (Arch). Model mặc định như mục 2.
- Cài đặt và kiểm tra: `python -m pip install -e ".[dev]"`, `ruff check . && pytest -q`
  (112 test), `voice-agent eval`, `voice-agent submission-check`.
- Chạy: `voice-agent run` rồi mở <http://localhost:7860/client>.
- Máy đo: Linux (Arch) 7.3, Python 3.14.10, Claude Code CLI 2.1.346, mạng nhà (không ghi tốc độ). Số liệu mục 4 là latency chữ qua `claude -p`, không phải giọng nói.
- Tái hiện mục 4: `voice-agent simulate --judge --session sim-c0 --model haiku` (đổi `--model`, `--retriever`, `--style` cho các cấu hình khác), rồi `voice-agent latency logs/transcript-sim-c0.jsonl`.

## 7. Bài nâng cao đã làm

**B. Tool thứ hai `get_current_time`** (`tools.py`, đăng ký trong `bot.py`, prompt cập nhật).
Logic thuần Python nhận đồng hồ giả để test (`tests/test_time_tool.py`, gồm ca qua ngày mới do
lệch UTC+7). Trước khi có tool, `voice-agent ask "bây giờ là mấy giờ"` và
`"hôm nay là thứ mấy"` đều trả `found=false` (bot phải từ chối). Sau khi có tool, handler trả
giờ, thứ, ngày theo GMT+7. Trong phiên giọng nói V2 (mục 4a) LLM có gọi tool này thật, nhưng gọi
nhầm cho câu "giá vàng hôm nay bao nhiêu" (vì có chữ "hôm nay"): bot vẫn từ chối giá vàng rồi đọc
thêm ngày. Chưa có lượt giọng nói hỏi trực tiếp "bây giờ là mấy giờ".

**C. Đo latency tự động** (`latency.py`, `voice-agent latency`). Observer Pipecat bắt
`UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` và ghi dòng `role=latency` vào transcript
JSONL; lệnh `voice-agent latency logs/transcript-*.jsonl` in số lượt, trung bình, p50, p90, max.
Logic ghép cặp và percentile được test bằng đồng hồ giả (`tests/test_latency.py`). Đã chạy
trên phiên giọng nói thật (12/12/2026): mọi số latency ở mục 4a (V0 2.67s, V1 2.76s, V2 3.00s
trung bình) và `docs/EVALUATION.md` mục 2–3 do observer này ghi, đọc bằng `voice-agent latency`.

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

**A (bản gốc theo đề). Retrieval bằng embedding thật** (`embedding.py`, `KB_RETRIEVER=embedding`).
`EmbeddingKnowledgeBase` gọi API `/embeddings` tương thích OpenAI (OpenAI hoặc OpenCode Go), xếp
hạng theo cosine, cache vector KB và vector từng câu hỏi ra `.cache/embeddings.json`, và rơi về từ
khoá khi lỗi mạng. Ngưỡng `KB_EMBED_MIN_SCORE` tách khỏi `KB_MIN_SCORE` (hai thang điểm khác nhau;
`AgentConfig.search_min_score` chọn đúng ngưỡng cho `tools.py` và `evaluation.py`). Đã đo 3 model
trên OpenCode Go; model chọn là `qwen3-embedding-8b` (xem `docs/EVALUATION.md` mục 5b). Test:
`tests/test_embedding.py` (embedder và đồng hồ giả, không cần mạng).

**LLM qua OpenCode Go** (`LLM_PROVIDER=opencode`, `OPENCODE_API_KEY`, `services.py`,
`providers.py`). Dùng `OpenAILLMService` của Pipecat với `base_url` của OpenCode và header bắt
buộc `x-opencode-session`. OpenCode Go chỉ có model chat và embedding, **không có STT/TTS**, nên
vẫn cần provider khác (OpenAI, Deepgram, Cartesia) cho âm thanh. Đã kiểm chứng: khởi tạo service
đúng header/base_url (test), gọi chat và embedding thật qua `simulate`/`eval`. Chưa chạy trong
phiên giọng nói thật. Model suy luận trả thêm `reasoning_content` và tính token nghĩ vào
`LLM_MAX_TOKENS`, nên 300 có thể bị cắt, cân nhắc nâng lên.

**E. Thay thế cho phần không có API key: mô phỏng bằng Claude CLI** (`simulate.py`,
`voice-agent simulate`). Không phải một bài nâng cao trong danh sách mà là cách có số đo thật khi
không có key giọng nói: chạy toàn bộ bộ câu hỏi qua system prompt + tool thật, LLM là `claude -p`,
ghi transcript JSONL (`mode=text-sim`, tương thích `voice-agent latency`), tuỳ chọn `--judge` để
Claude chấm bám tài liệu. Test: `tests/test_simulate.py` (CLI giả, đồng hồ giả). Giới hạn: không
có VAD/STT/TTS/ngắt lời; bước gọi tool do harness làm sẵn nên chưa chứng minh được LLM tự gọi
tool đúng lúc. Speech-to-speech thật (bài E trong `docs/advanced`) chưa làm vì cần key realtime.
