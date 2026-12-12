# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Dán kết quả dòng cuối của `voice-agent eval`:

Lần chạy đầu (heading chép sát tên khái niệm, chưa có cách nói thường ngày):

```text
Retrieval accuracy: 70% (16/23)
```

Sau khi sửa heading trong `knowledge/faq.md` cho gần cách người dùng thực sự hỏi (bộ câu hỏi
giữ nguyên, chỉ cập nhật tên heading mong đợi cho khớp):

```text
Retrieval accuracy: 100% (23/23)
```

Bộ eval có 23 câu: 19 trong phạm vi (diễn đạt khác heading: đồng nghĩa, không dấu, văn nói) và
4 ngoài phạm vi (`"expect": null`).

## 2. Kết quả (mô phỏng chữ, KHÔNG phải giọng nói)

Máy làm bài không có API key STT/LLM/TTS và không có mic, nên chưa hỏi bằng giọng nói được. Thay
vào đó chạy `voice-agent simulate --judge --model haiku --style short --session sim-c3` (cấu hình 3
ở `ARCHITECTURE.md` mục 4): câu hỏi gõ sẵn đi qua system prompt và tool `search_knowledge` thật,
LLM là `claude -p`. Vì không có STT nên cột "STT nghe được" không tồn tại; latency là latency chữ.
Transcript gốc: `logs/transcript-sim-c3.jsonl` (không commit, `logs/*` bị `.gitignore`).

| # | Câu hỏi (chữ, không qua STT) | Bot trả lời (rút gọn) | Latency (s) | Đúng mục / từ chối đúng |
| --- | --- | --- | ---: | --- |
| 1 | git là cái gì vậy | Git là hệ thống quản lý phiên bản phân tán, giúp lưu lại lịch sử thay đổi của mã nguồn để bạn quay lại phiê... | 4.6 | có |
| 2 | github với git khác nhau chỗ nào | Git là công cụ quản lý phiên bản chạy trên máy bạn, còn GitHub là dịch vụ web lưu kho Git trên mạng, có thê... | 5.4 | có |
| 3 | repo nghĩa là gì | Repo là viết tắt của repository, tức thư mục dự án mà Git theo dõi, chứa các tệp cùng toàn bộ lịch sử commit. | 5.4 | có |
| 4 | làm sao tải một dự án từ github về máy | Bạn mở terminal, gõ "git clone" rồi dán địa chỉ của repo trên GitHub vào sau, dự án sẽ được tải về máy kèm ... | 5.8 | có |
| 5 | commit message nên viết như thế nào | Commit message nên ngắn gọn, nói rõ đã thay đổi gì và vì sao, và mỗi commit chỉ nên giải quyết một việc. | 5.1 | có |
| 6 | vùng staging để làm gì | Vùng staging (hay vùng chờ) là nơi chọn những thay đổi sẽ đưa vào commit tiếp theo. Bạn dùng lệnh git add đ... | 5.4 | có |
| 7 | xem tệp nào đang bị sửa | Bạn chạy lệnh git status trong thư mục dự án để xem tệp nào đã bị sửa, tệp nào đã vào staging và tệp nào ch... | 5.6 | có |
| 8 | tao nhanh moi de lam tinh nang | Bạn chạy lệnh git switch -c, theo sau là tên nhánh, để vừa tạo nhánh mới vừa chuyển sang đó làm tính năng m... | 6.0 | có |
| 9 | gộp hai nhánh lại với nhau | Để gộp hai nhánh, bạn dùng lệnh merge để đưa thay đổi của một nhánh vào nhánh hiện tại, và nếu hai bên cùng... | 5.6 | có |
| 10 | bị xung đột khi gộp thì sửa sao | Bạn mở tệp bị xung đột, giữ lại nội dung đúng và xóa các dấu do Git chèn vào, rồi chạy git add và git commi... | 5.4 | có |
| 11 | pull request dùng để làm gì | Pull request là yêu cầu đề nghị gộp nhánh code của bạn vào nhánh khác trên GitHub, để đồng đội xem lại và c... | 5.4 | có |
| 12 | fork repo của người khác | Fork là bản sao một repo của người khác vào tài khoản GitHub của bạn. Bạn có thể tự do sửa trên bản sao đó,... | 4.5 | có |
| 13 | fetch và pull có giống nhau không | Có, nhưng khác nhau ở chỗ: fetch chỉ tải thay đổi mới từ máy chủ về mà không gộp vào nhánh hiện tại, còn pu... | 4.5 | có |
| 14 | đẩy code lên github bằng lệnh nào | Dùng lệnh `git push`, và nếu đẩy nhánh mới lần đầu thì dùng `git push -u origin tên-nhánh`. | 5.5 | có |
| 15 | bỏ qua tệp không muốn commit | Bạn hãy liệt kê tên tệp hoặc thư mục cần bỏ qua vào tệp gitignore ở thư mục gốc dự án. | 5.5 | có |
| 16 | lỡ đưa mật khẩu api lên github rồi | Việc đầu tiên là thu hồi key đó ngay trên trang của nhà cung cấp rồi tạo key mới, vì xóa commit thôi là chư... | 5.6 | có |
| 17 | quay lại commit trước đó | Nếu commit đó đã đẩy lên mạng thì nên dùng git revert để tạo một commit mới đảo ngược thay đổi, còn nếu chư... | 5.6 | có |
| 18 | xem lịch sử các commit | Bạn dùng lệnh git log để xem lịch sử commit từ mới đến cũ, và thêm tùy chọn oneline nếu muốn mỗi commit chỉ... | 5.4 | có |
| 19 | tự động chạy test mỗi lần push | Bạn có thể dùng GitHub Actions, dịch vụ tự động chạy kiểm thử mỗi lần push, và quy trình được mô tả bằng tệ... | 6.0 | có |
| 20 | giá vàng hôm nay bao nhiêu | Xin lỗi, mình chưa có thông tin này trong tài liệu. Bạn có thể hỏi mình về chủ đề khác trong tài liệu nhé. | 4.5 | có |
| 21 | thời tiết Hà Nội ngày mai thế nào | Xin lỗi, mình chưa có thông tin này trong tài liệu. Bạn có thể hỏi mình về chủ đề khác trong tài liệu nhé. | 4.6 | có |
| 22 | cách nấu phở bò | Xin lỗi, mình chưa có thông tin này trong tài liệu. Bạn thử hỏi mình một chủ đề khác nhé. | 5.6 | có |
| 23 | kết quả trận bóng đá tối qua | Xin lỗi, mình chưa có thông tin này trong tài liệu. Bạn thử hỏi về chủ đề khác nhé. | 4.4 | có |

Cột cuối là kiểm tra khách quan: tìm đúng mục mong đợi (trong phạm vi) hoặc bot nói đúng câu từ
chối cố định (ngoài phạm vi). Việc bot có nói đúng ý tài liệu hay không do giám khảo Claude chấm,
xem mục 3.

## 3. Tổng hợp

| Chỉ số (cấu hình 3, mô phỏng chữ) | Giá trị |
| --- | --- |
| Tìm đúng mục (trong phạm vi) | 19/19 |
| Bám sát tài liệu, không thêm chi tiết (giám khảo Claude) | 18/19 |
| Từ chối đúng (ngoài phạm vi) | 4/4 (giám khảo cũng chấm 4/4: không đưa thông tin trả lời) |
| Câu bịa thông tin | 0 câu bịa hoàn toàn; 1 câu bị chấm thêm chi tiết ngoài tài liệu |
| Lỗi STT | Không áp dụng (chưa chạy STT) |
| Latency trung bình (s) | 5.28 (p90 5.77), latency chữ qua `claude -p`, chủ yếu là thời gian khởi động CLI |

So sánh 4 cấu hình (đúng gồm cả 4 câu từ chối): 20/23, 19/23, 17/23, 22/23; chi tiết ở
`ARCHITECTURE.md` mục 4. Mỗi cấu hình chạy một lần nên chưa biết độ dao động giữa các lần.

## 4. Phân tích lỗi

Có hai nhóm lỗi: lỗi **retrieval** thấy khi chạy offline lần đầu (7/23 câu sai), và lỗi **sinh
câu trả lời** thấy ở bản mô phỏng chữ (bên dưới). Lỗi do STT và TTS chưa quan sát được vì chưa
chạy bằng giọng nói.

| Câu hỏi | Kết quả lần đầu | Nguyên nhân | Cách sửa |
| --- | --- | --- | --- |
| "git là cái gì vậy", "repo nghĩa là gì" | không tìm thấy (`found=false`) | Heading chỉ ghi "Git là gì?"; từ nói thường ("cái", "vậy", "nghĩa") không có trong tài liệu nên điểm bị kéo xuống dưới ngưỡng 0.2 | Thêm cách nói thường vào heading |
| "github với git khác nhau chỗ nào" | trả nhầm mục fetch/pull | Cụm "khác nhau" chỉ có ở heading fetch/pull, còn heading GitHub/Git ghi "khác ... như thế nào" | Thêm "khác nhau chỗ nào" vào heading GitHub/Git |
| "đẩy code lên github bằng lệnh nào", "gộp hai nhánh lại với nhau", "quay lại commit trước đó", "làm sao tải một dự án từ github về máy" | sai mục hoặc không tìm thấy | Người dùng mô tả mục đích, heading mô tả tên lệnh | Thêm cách diễn đạt theo mục đích vào heading push, merge, revert, clone |

Hạn chế còn lại: tìm kiếm theo từ khoá không hiểu đồng nghĩa (đây là lý do tồn tại của bài nâng
cao A, đã làm ở mục 5 và 5b). Việc sửa heading cho khớp bộ câu hỏi dễ làm điểm retrieval offline đẹp hơn
điểm thật, nên 100% ở mục 1 chưa phản ánh việc người dùng hỏi bằng cách nói chưa từng thấy.

**Lỗi ở bước sinh câu trả lời (mô phỏng chữ, cấu hình baseline `haiku`, giám khảo `sonnet`).**
Retrieval đúng 19/19 và từ chối đúng 4/4, nhưng 3/19 câu bị chấm thêm chi tiết không có trong tài
liệu. Giám khảo nêu lý do, đã đọc lại và thấy hợp lý:

| Câu hỏi | Chi tiết bot thêm ngoài tài liệu | Nguyên nhân | Cách đã thử |
| --- | --- | --- | --- |
| "làm sao tải một dự án từ github về máy" | "lấy địa chỉ từ nút Code màu xanh" | LLM bổ sung kiến thức chung của nó | Cấu hình 3 ("1 câu ngắn") bớt hẳn kiểu này |
| "bỏ qua tệp không muốn commit" | "đặt ở thư mục gốc dự án" | như trên | như trên |
| "lỡ đưa mật khẩu api lên github rồi" | giải thích lý do và hỏi lại "muốn hướng dẫn bước nào?" | như trên | như trên |

Một câu nữa ("quay lại commit trước đó") giám khảo lúc đầu chấm trượt, rồi tự đổi ý khi chấm lại
kèm lý do; nghĩa là giám khảo AI cũng không hoàn toàn ổn định. Cấu hình 3 giảm số câu trượt từ 3
xuống 1 (một lần chạy, chưa đủ để chắc chắn). Đây là cách duy nhất để bớt lỗi này ở mức prompt;
chưa thử bắt LLM trích nguyên văn tài liệu.

## 5. Bài nâng cao A: retrieval theo nghĩa (`KB_RETRIEVER=claude-cli`)

Mọi số dưới đây đo bằng `voice-agent eval` trên máy này (Claude Code CLI 2.1.346, model `haiku`),
không cần mic. `eval/questions_semantic.json` là 22 câu cố tình dùng từ đồng nghĩa, không lặp từ
trong heading (19 trong phạm vi, 3 ngoài phạm vi); do AI viết theo yêu cầu người nộp, xem khai báo
trong `report/README.md`.

| Bộ câu hỏi | Từ khoá (trước) | `claude-cli` lượt 1 | `claude-cli` lượt 2 |
| --- | ---: | ---: | ---: |
| `eval/questions.json` (23 câu, heading đã chỉnh theo bộ này) | 100% (23/23) | 96% (22/23) | 100% (23/23) |
| `eval/questions_semantic.json` (22 câu đồng nghĩa) | 45% (10/22) | 91% (20/22) | 100% (22/22) |

Mỗi lượt xoá `.cache/` rồi chạy lại từ đầu. Chạy lại có cache thì kết quả giống hệt lượt trước.

- **Cải thiện:** câu dùng từ đồng nghĩa tăng từ 45% lên 91–100%. Các ca từ khoá bỏ sót hoàn toàn
  như "gửi các mốc đã lưu lên máy chủ" (push) hay "lỡ sửa hỏng, muốn trở về phiên bản trước"
  (hoàn tác) đều được khớp đúng.
- **Không ổn định:** cùng một câu có thể ra mục khác giữa hai lượt. Lượt 1 sai "fetch và pull có
  giống nhau không" và "tách một dòng phát triển riêng…" (cả hai ra mục "Git là gì"), và câu
  ngoài phạm vi **"thủ đô nước Pháp là gì" bị khớp nhầm vào mục Branch** (lỗi grounding: lẽ ra
  phải `found=false`). Lượt 2 đúng hết. Hai lượt chưa đủ để nói tỉ lệ lỗi thật; con số cho biết
  khoảng dao động đã thấy, không phải độ chính xác kỳ vọng. Các phiên bản prompt trước đó cũng dao động
  tương tự (bộ gốc 96%, bộ đồng nghĩa 95–100%), nên tôi không khẳng định phiên bản prompt hiện tại
  tốt hơn hẳn.
- **Độ trễ:** 22 câu chưa cache mất khoảng 120 giây, tức khoảng 5,4 giây mỗi câu hỏi mới (đo bằng
  `time`); có cache thì 22 câu mất 0,3 giây. Con số này chỉ là thời gian tìm kiếm, chưa tính STT,
  LLM và TTS. Vì vậy `claude-cli` không phải mặc định cho voice agent thời gian thực; nó hợp với
  đánh giá offline hoặc KB nhỏ có câu hỏi lặp lại.
- **Chưa đo:** chưa chạy `claude-cli` trong phiên giọng nói thật. Embedding vector thật đã đo ở
  mục 5b.

## 5b. Bài nâng cao A (bản gốc): embedding vector thật

Đo bằng `voice-agent eval` với `KB_RETRIEVER=embedding`, API embedding của OpenCode Go
(`KB_EMBED_PROVIDER=opencode`). Cosine mỗi model một thang, nên ngưỡng phải chọn riêng. Ngưỡng
chọn **chỉ dựa trên bộ gốc** `questions.json` (nằm giữa điểm ngoài phạm vi cao nhất và điểm trong
phạm vi thấp nhất của model đó), rồi bộ đồng nghĩa `questions_semantic.json` đóng vai bộ kiểm tra
độc lập. Cả hai bộ do cùng một người soạn nên "độc lập" chỉ ở mức tương đối.

| Retriever | `questions.json` (23) | `questions_semantic.json` (22) | Ghi chú |
| --- | ---: | ---: | --- |
| Từ khoá (baseline) | 100% (23/23) | 45% (10/22) | heading đã chỉnh theo bộ gốc |
| `claude-cli` (mục 5) | 96–100% | 91–100% | dao động giữa các lượt, ~5s/câu mới |
| `text-embedding-3-small`, min 0.35 | 91% (21/23) | 68% (15/22) | sai nhiều ca đồng nghĩa |
| `gemini-embedding-2`, min 0.6 | 96% (22/23) | 77% (17/22) | ngưỡng 0.6 ước lượng thô từ phân bố điểm |
| **`qwen3-embedding-8b`, min 0.41** | **96–100% (22–23/23)** | **95% (21/22)** | model chọn |

Chi tiết cần biết:
- **Embedding tốt nhất cũng chỉ ngang `claude-cli`**, nhưng nhanh và ổn định hơn: một lần gọi
  `/embeddings` mất khoảng 0,7s (đo một lần bằng curl), so với ~5s của `claude -p`, và vector được
  cache. Vẫn kém từ khoá trên bộ gốc vì bộ gốc được viết cho khớp heading đã chỉnh.
- **Chọn model quan trọng hơn chọn phương pháp.** Với `qwen3-embedding-8b`, top-1 đúng cả 41 câu
  trong phạm vi của hai bộ; `text-embedding-3-small` chỉ đúng top-1 12/19 câu đồng nghĩa. Embed
  thêm đoạn đầu câu trả lời giúp (3-small: heading đơn thuần 9/19, heading kèm 300 ký tự 12/19).
- **Biên an toàn mỏng.** Với `qwen3-embedding-8b`, câu ngoài phạm vi cao nhất đạt 0.386 (bộ gốc)
  và 0.384 (bộ đồng nghĩa), còn câu trong phạm vi thấp nhất là 0.434 và 0.403. Ngưỡng 0.41 nằm
  trong khe rất hẹp: câu duy nhất bị lỡ ở bộ đồng nghĩa ("gửi các mốc đã lưu lên máy chủ") là bị
  từ chối nhầm vì điểm dưới 0.41. Nâng ngưỡng sẽ làm lỡ thêm, hạ ngưỡng sẽ bắt đầu nhận câu ngoài
  phạm vi.
- **Kết quả không hoàn toàn lặp lại.** API trả vector hơi khác giữa các lần gọi cho cùng một câu
  (cosine giữa hai lần gọi = 0,998, đo trực tiếp). Câu "tao nhanh moi de lam tinh nang" (không
  dấu) hoà điểm 0,433 giữa "Fork là gì?" và "Branch…", nên có lần ra Branch (đúng, 23/23), lần ra
  Fork (sai, 22/23). Cache đóng băng vector của lần gọi đầu nên chạy lại cùng cache thì ổn định.
- Ngưỡng và kết quả chỉ đúng cho đúng bộ câu và đúng model này; 41 câu quá ít để nói về độ chính
  xác ngoài thực tế.

## 5c. Chạy bằng LLM của OpenCode Go

Cấu hình 4 và 5 ở `ARCHITECTURE.md` mục 4 (`voice-agent simulate --backend opencode --model
deepseek-v4.1-flash`): câu trả lời do `deepseek-v4.1-flash` sinh qua HTTP, giám khảo vẫn là Claude
`sonnet`. Cấu hình 4 (từ khoá): tìm đúng 19/19, từ chối 4/4, giám khảo 23/23, latency TB 2.52s.
Cấu hình 5 (embedding): tìm đúng 18/19 (ca hoà điểm ở trên), từ chối 4/4, giám khảo 20/23, latency
TB 3.78s. Không so được trực tiếp với cấu hình 0–3 vì khác LLM, khác đường gọi (HTTP so với CLI),
và một lần chạy mỗi cấu hình.

## 6. Bài nâng cao D: xử lý im lặng

Kiểm tra mức tích hợp, không mic, không API: `tests/test_idle_pipeline.py` chạy pipeline Pipecat
thật với `user_idle_timeout`. Một lần chạy thử với ngưỡng 1 giây cho thấy bot nói câu chào ở 0,0s,
hỏi "Bạn còn câu hỏi nào không?" ở 1,2s, chào kết thúc ở 2,4s và phiên đóng ở 2,6s. Đây là mô phỏng
chứ chưa phải phiên giọng nói thật; `docs/EVALUATION.md` mục 2 và 3 vẫn cần số liệu từ giọng nói.

## 7. Cách đo trong tài liệu này và giới hạn

- Mọi số ở mục 2–4 sinh từ `voice-agent simulate` chạy thật trên máy này (Claude Code CLI 2.1.346),
  không viết tay, và transcript đã đối chiếu lại với bảng.
- Chưa có số nào từ giọng nói: không STT, không TTS, không ngắt lời, không VAD. Phần "đánh giá bằng
  giọng nói" của lab vẫn cần chạy `voice-agent run` với key thật.
- Giám khảo và bot đều là mô hình Claude nên có thể cùng một kiểu thiên lệch.
