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

## 2. Kết quả bằng giọng nói

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | TODO | TODO | TODO | TODO | TODO |

Thêm dòng cho đủ bộ câu hỏi.

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | TODO / TODO |
| Từ chối đúng (ngoài phạm vi) | TODO / TODO |
| Câu bịa thông tin | TODO |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | TODO |
| Latency trung bình (s) | TODO |

## 4. Phân tích lỗi

Phần này mới có lỗi **retrieval** thấy được khi chạy offline lần đầu (7/23 câu sai). Lỗi do
STT, prompt và TTS chỉ thấy được khi nói thật, nên TODO bổ sung sau khi có transcript giọng nói.

| Câu hỏi | Kết quả lần đầu | Nguyên nhân | Cách sửa |
| --- | --- | --- | --- |
| "git là cái gì vậy", "repo nghĩa là gì" | không tìm thấy (`found=false`) | Heading chỉ ghi "Git là gì?"; từ nói thường ("cái", "vậy", "nghĩa") không có trong tài liệu nên điểm bị kéo xuống dưới ngưỡng 0.2 | Thêm cách nói thường vào heading |
| "github với git khác nhau chỗ nào" | trả nhầm mục fetch/pull | Cụm "khác nhau" chỉ có ở heading fetch/pull, còn heading GitHub/Git ghi "khác ... như thế nào" | Thêm "khác nhau chỗ nào" vào heading GitHub/Git |
| "đẩy code lên github bằng lệnh nào", "gộp hai nhánh lại với nhau", "quay lại commit trước đó", "làm sao tải một dự án từ github về máy" | sai mục hoặc không tìm thấy | Người dùng mô tả mục đích, heading mô tả tên lệnh | Thêm cách diễn đạt theo mục đích vào heading push, merge, revert, clone |

Hạn chế còn lại: tìm kiếm theo từ khoá không hiểu đồng nghĩa (đây là lý do tồn tại của bài nâng
cao A, chưa làm). Việc sửa heading cho khớp bộ câu hỏi dễ làm điểm retrieval offline đẹp hơn
điểm thật, nên 100% ở mục 1 chưa phản ánh việc người dùng hỏi bằng cách nói chưa từng thấy.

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
- **Chưa đo:** embedding vector thật (cần OpenAI key), và chưa chạy `claude-cli` trong phiên giọng
  nói thật.

## 6. Bài nâng cao D: xử lý im lặng

Kiểm tra mức tích hợp, không mic, không API: `tests/test_idle_pipeline.py` chạy pipeline Pipecat
thật với `user_idle_timeout`. Một lần chạy thử với ngưỡng 1 giây cho thấy bot nói câu chào ở 0,0s,
hỏi "Bạn còn câu hỏi nào không?" ở 1,2s, chào kết thúc ở 2,4s và phiên đóng ở 2,6s. Đây là mô phỏng
chứ chưa phải phiên giọng nói thật; `docs/EVALUATION.md` mục 2 và 3 vẫn cần số liệu từ giọng nói.
