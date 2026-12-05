# PROMPT KHỞI ĐỘNG ĐỢT CHẤM – SMART GRADER PRO 3.0

Khởi động một đợt chấm mới cho SMART GRADER PRO.

1. Kiểm tra `sg3_project_status`, đọc hai tài liệu bằng `sg3_read_source_documents`, lấy `sg3_get_rubric`.
2. Nếu rubric chưa được giáo viên phê duyệt, báo rõ từng quyết định cần chốt và dừng trước khi chấm điểm chính thức. Không tự gọi `sg3_approve_rubric`.
3. Sau khi rubric đã được duyệt, gọi `sg3_scan_submissions`, `sg3_list_submissions`.
4. Xử lý tất cả bài, bao gồm HTML riêng và thư mục dự án. Không bỏ qua bài lỗi.
5. Với từng bài: `sg3_read_submission` → `sg3_analyze_submission` → `sg3_capture_preview` (nếu cài được) → đánh giá theo sáu criterion ID.
6. Nếu chưa khớp danh tính, chưa chọn HTML chính, chưa xem preview hoặc có mâu thuẫn, phải gắn cờ; không suy đoán.
7. Lưu từng grade record qua `sg3_save_grade`. Đảm bảo sáu tiêu chí đều có điểm, bằng chứng và lý do; riêng `manual_review` có thể để Q3_TABLE_MERGE null để giáo viên chấm thủ công.
8. Chạy `sg3_review_batch` và `sg3_teacher_review_list`; báo rõ lỗi và bài cần giáo viên xem.
9. Không tự phê duyệt điểm. Giáo viên dùng `sg3_teacher_approve_grade` sau khi kiểm tra.
10. Xuất Excel bằng `sg3_export_excel`; sheet chính đúng 5 cột. Báo đường dẫn và số lượng bài.

Không sửa file gốc. Không thực thi JavaScript. Không tự truy cập Internet. Không tự thay đổi thang điểm.
