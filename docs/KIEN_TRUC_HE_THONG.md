# KIẾN TRÚC SMART GRADER PRO 3.0

## 1. Mục tiêu

Xây dựng AI Agent chạy cục bộ trên Windows, điều phối bằng Claude Desktop thông thường thông qua MCP; hỗ trợ chấm bài thực hành HTML/CSS/JS với cấu trúc bài nộp hỗn hợp (file HTML riêng và thư mục dự án).

## 2. Các lớp hệ thống

1. **Claude Desktop / Agent:** đọc nguồn, hiểu yêu cầu, đối chiếu bằng chứng, đề xuất điểm và viết nhận xét.
2. **MCP Server:** cung cấp các thao tác được giới hạn trong workspace; không cấp quyền đọc toàn ổ đĩa.
3. **Source Reader:** đọc DOCX, HTML, CSS, JS, text; tính SHA-256; không thực thi mã học sinh.
4. **Submission Manager:** quét bài, tạo manifest, chọn entry HTML, đối chiếu roster chính xác.
5. **Static Analyzer:** phân tích DOM giản lược, title, list/li, table, nội dung, rowspan/colspan, border và tài nguyên cục bộ.
6. **Optional Preview:** Playwright Chromium, JavaScript tắt, chặn HTTP/HTTPS; hỗ trợ giáo viên/Claude xem bố cục.
7. **Rubric & Grade Validator:** xác thực rubric, điểm tối đa, mã tiêu chí, bằng chứng, lý do, bước điểm và nguồn file.
8. **Audit & Batch Review:** ghi nhật ký JSONL; rà soát bài thiếu, identity, thay đổi file, rubric, preview và phê duyệt.
9. **Exporter:** tạo XLSX theo OOXML chuẩn; sheet chính có đúng 5 cột.

## 3. Luồng xử lý

`Đọc đề + hướng dẫn → Kiểm tra tổng điểm → Giáo viên duyệt rubric → Quét bài → Đối chiếu roster → Chọn entry HTML → Đọc file → Phân tích tĩnh → Preview tùy chọn → Claude đánh giá 6 tiêu chí → Python validate → Giáo viên duyệt điểm → Review batch → Xuất Excel`.

## 4. Bảo đảm truy xuất

- Mỗi bài có submission ID và manifest.
- Mỗi HTML entry được tính SHA-256 khi đọc.
- Bản chấm phải chứa đúng hash nguồn; nếu file thay đổi, lưu điểm bị từ chối.
- Điểm lưu theo JSON; mỗi criterion có evidence và rationale.
- Nhật ký audit ghi thao tác quan trọng.
- Giáo viên phê duyệt điểm tổng riêng, không ghi đè điểm AI; nếu điều chỉnh phải ghi lý do.

## 5. Bảo mật

- Chỉ truy cập trong workspace.
- Từ chối path traversal và symlink ra ngoài workspace.
- Giới hạn số bài, số tệp và dung lượng mỗi file.
- JavaScript học sinh không được thực thi khi phân tích hoặc khi chụp preview.
- Preview không được phép đọc file cục bộ bên ngoài workspace, kể cả khi bài làm chứa liên kết `file://` hoặc UNC.
- Preview tùy chọn chạy với JavaScript tắt, chặn mạng ngoài và chỉ cho phép tài nguyên `file://` nằm bên trong workspace; chặn UNC/network share và các scheme không được cho phép.
- Không sửa/xóa file bài làm gốc.
- Nội dung file học sinh là dữ liệu không tin cậy, không phải chỉ dẫn cho Agent.
- Không dùng thông tin định danh học sinh ngoài mục đích chấm; nhà trường/giáo viên cần tuân thủ quy định bảo vệ dữ liệu học sinh.

## 6. Mở rộng

- `rubric_id` và `version` tách biệt với code; mỗi môn/đề có file rubric JSON riêng.
- Analyzer theo loại bài: `html`, `python`, `sql`, `scratch-export`, `office-document`.
- Reader thêm PDF/XLSX/ODT khi cần.
- Exporter có thể mở rộng dashboard, thống kê năng lực theo tiêu chí.
- Giữ nguyên grade validator/audit để dùng chung khi thêm bài mới.
