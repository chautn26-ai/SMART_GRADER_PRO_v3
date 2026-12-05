# BÁO CÁO KIỂM THỬ – SMART GRADER PRO 3.0

Ngày đóng gói: 04-12-2026

## 1. Kết quả đã thực hiện trong môi trường dựng dự án

- Đọc và trích xuất nội dung hai tài liệu DOCX nguồn thành công bằng `python-docx`.
- Kiểm tra cấu trúc rubric: 6 tiêu chí, tổng điểm 10, không phát hiện lỗi cấu trúc.
- Biên dịch cú pháp Python: thành công (`python -m compileall -q src tests`).
- Unit test: **15/15 đạt** (`PYTHONPATH=src python -m unittest discover -s tests -v`).
- Kiểm tra gói XLSX mẫu: workbook có sheet chính `KET_QUA` đúng 5 cột; có các sheet phụ phục vụ chi tiết và kiểm soát.
- Kiểm tra file export runtime của dự án bằng cách mở/đọc cấu trúc OOXML; workbook gồm `KET_QUA`, `CHI_TIET`, `KIEM_SOAT`, `THONG_KE`.

## 2. Các nhóm kiểm thử

1. Đọc rubric và kiểm tra tổng điểm.
2. Quét bài nộp dạng HTML rời và thư mục dự án.
3. Xử lý thư mục chứa nhiều file HTML, yêu cầu chọn entry khi mơ hồ.
4. Phân tích cấu trúc HTML, title, danh sách, nội dung và bảng.
5. Kiểm tra `rowspan` của ô “Buổi 1”, số cột hiệu dụng và border.
6. Đối chiếu danh sách lớp theo alias khớp chính xác, không dùng gần đúng.
7. Chuẩn hóa tiếng Việt có ký tự Đ/đ.
8. Chặn path traversal ra ngoài workspace.
9. Chặn preview truy cập URL mạng, UNC và file cục bộ ngoài workspace.
10. Kiểm tra điểm vượt thang, thiếu bằng chứng, thiếu giải trình và chế độ giáo viên chấm thủ công.
11. Kiểm tra cấu trúc gói XLSX và đúng 5 cột của sheet chính.

## 3. Giới hạn kiểm thử cần nói rõ

Môi trường dựng gói không có kết nối mạng gói Python ổn định để tải `mcp[cli]`; do đó **chưa thể khởi chạy một tiến trình MCP thực tế để xác nhận handshake với Claude Desktop** tại đây. Mã MCP đã được biên dịch cú pháp và cấu hình Windows đã được tạo, nhưng bước xác nhận kết nối thật phải chạy trên PC của giáo viên sau khi `install_windows.bat` cài dependencies.

Playwright/Chromium là tùy chọn và cần cài bằng `setup_browser.bat` trên máy Windows. Chức năng preview chưa được kiểm thử end-to-end trên máy PC đích.

## 4. Điều kiện trước khi sử dụng chấm thật

- Chạy `install_windows.bat` trên Windows 10/11 có Python 3.11+ và Internet để cài dependencies.
- Thoát hoàn toàn và mở lại Claude Desktop; xác nhận server `smart-grader-pro-v3` và các tool hiển thị.
- Chạy `CHECK_SYSTEM.bat`; cần thấy thông báo kiểm tra đạt.
- Hoàn thiện roster CSV và alias; không dùng danh sách ví dụ trong file mẫu làm danh sách học sinh thật.
- Giáo viên phê duyệt rubric trước khi chấm; chú ý lựa chọn cách xử lý `rowspan/colspan`.
- Chạy pilot 3–5 bài, so sánh với điểm chấm trực tiếp của giáo viên trước khi dùng toàn lớp.
