# Knowledge base — Git và GitHub cho sinh viên

Mỗi mục bắt đầu bằng "## Câu hỏi". Phần bên dưới là câu trả lời mà agent được phép dùng.
Nội dung là kiến thức Git cơ bản, tự soạn lại bằng lời của người làm bài.

## Git là gì, nghĩa là cái gì vậy?
Git là hệ thống quản lý phiên bản phân tán. Git lưu lại lịch sử thay đổi của mã nguồn để bạn quay lại phiên bản cũ, so sánh thay đổi và làm việc nhóm mà không ghi đè lên nhau.

## GitHub khác Git như thế nào, khác nhau chỗ nào?
Git là công cụ chạy trên máy của bạn. GitHub là dịch vụ web lưu kho Git trên mạng, thêm các tính năng như pull request, issue và GitHub Actions. Có thể dùng Git mà không cần GitHub.

## Repository là gì, repo nghĩa là gì?
Repository, gọi tắt là repo, là thư mục dự án mà Git theo dõi. Repo chứa các tệp và toàn bộ lịch sử commit nằm trong thư mục ẩn tên là dot git.

## Lệnh git clone dùng để làm gì, tải dự án từ GitHub về máy?
Lệnh git clone sao chép một repo từ máy chủ về máy của bạn, kèm toàn bộ lịch sử. Cú pháp là git clone rồi đến địa chỉ của repo.

## Commit là gì và viết thế nào cho tốt?
Commit là một bản chụp trạng thái dự án tại một thời điểm, kèm thông điệp mô tả. Thông điệp nên ngắn gọn, nói rõ đã thay đổi gì và vì sao. Mỗi commit nên giải quyết một việc.

## Staging area là gì?
Staging area, hay vùng chờ, là nơi chọn những thay đổi sẽ đưa vào commit tiếp theo. Lệnh git add đưa thay đổi vào vùng này, sau đó git commit mới ghi chúng vào lịch sử.

## Làm sao xem trạng thái các tệp đang thay đổi?
Dùng lệnh git status để biết tệp nào đã sửa, tệp nào đã vào staging và tệp nào chưa được theo dõi. Lệnh git diff cho thấy chi tiết từng dòng đã thay đổi.

## Branch là gì và tạo nhánh mới thế nào?
Branch là một dòng phát triển riêng, cho phép làm tính năng mới mà không ảnh hưởng nhánh chính. Tạo và chuyển sang nhánh mới bằng git switch với tùy chọn c, hoặc git checkout với tùy chọn b.

## Merge là gì, gộp hai nhánh lại với nhau thế nào?
Merge là gộp thay đổi của một nhánh vào nhánh hiện tại. Nếu hai nhánh cùng sửa một chỗ, Git báo xung đột và bạn phải tự chọn nội dung cuối cùng.

## Xử lý xung đột merge như thế nào?
Mở tệp bị xung đột, tìm các dấu hiệu do Git chèn vào, giữ lại nội dung đúng rồi xóa các dấu đó. Sau đó chạy git add cho tệp vừa sửa và git commit để hoàn tất việc gộp.

## Pull request là gì?
Pull request là yêu cầu đề nghị gộp nhánh của bạn vào nhánh khác trên GitHub. Đồng đội xem lại code, để lại bình luận, và khi được chấp thuận thì nhánh được gộp.

## Fork là gì?
Fork là bản sao một repo của người khác vào tài khoản GitHub của bạn. Bạn được tự do sửa trên bản sao đó rồi gửi pull request về repo gốc nếu muốn đóng góp.

## Git fetch và git pull có gì khác nhau, có giống nhau không?
Git fetch chỉ tải thay đổi mới từ máy chủ về mà không gộp vào nhánh của bạn. Git pull làm hai việc liên tiếp là fetch rồi merge vào nhánh hiện tại.

## Lệnh git push làm gì, đẩy code lên GitHub thế nào?
Git push đẩy các commit trên máy của bạn lên repo từ xa. Lần đầu đẩy một nhánh mới thường dùng tùy chọn u để liên kết nhánh trên máy với nhánh từ xa.

## Tệp gitignore dùng để làm gì?
Tệp gitignore liệt kê các tệp và thư mục Git sẽ bỏ qua, như thư mục môi trường ảo, tệp tạm và tệp chứa mật khẩu. Nhờ vậy những thứ này không bị commit nhầm.

## Lỡ commit API key lên GitHub thì phải làm gì?
Việc đầu tiên là thu hồi key đó ngay ở trang của nhà cung cấp rồi tạo key mới, vì xóa commit là chưa đủ. Sau đó mới dọn lịch sử và thêm tệp chứa key vào gitignore.

## Làm sao hoàn tác commit, quay lại commit trước đó?
Dùng git revert để tạo một commit mới đảo ngược thay đổi, an toàn khi đã đẩy lên mạng. Git reset di chuyển nhánh về commit cũ và có thể làm mất lịch sử, nên chỉ dùng cho commit chưa đẩy.

## Làm sao xem lịch sử commit?
Dùng git log để xem danh sách commit từ mới đến cũ. Thêm tùy chọn oneline để mỗi commit chỉ chiếm một dòng cho dễ đọc.

## GitHub Actions là gì?
GitHub Actions là dịch vụ tự động chạy các quy trình khi có sự kiện trong repo, ví dụ chạy kiểm thử mỗi lần push. Quy trình được mô tả bằng tệp YAML trong thư mục dot github workflows.
