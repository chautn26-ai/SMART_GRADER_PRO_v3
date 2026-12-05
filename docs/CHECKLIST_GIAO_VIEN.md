# CHECKLIST GIÁO VIÊN – TRƯỚC VÀ SAU KHI CHẤM

## A. Trước khi chấm

- [ ] Đã kiểm tra đề và hướng dẫn chấm đúng đợt kiểm tra.
- [ ] Tổng điểm rubric bằng 10 và gồm đúng 6 tiêu chí nguồn.
- [ ] Đã quyết định cách hiểu tên file `de1_hoten.html`.
- [ ] Đã quyết định chính sách `ul`/`ol`.
- [ ] Đã quyết định cách cho điểm khi thiếu từng mục nội dung danh sách/bảng.
- [ ] Đã quyết định chính sách `rowspan`/`colspan`; nếu yêu cầu colspan, có mô tả ô/vị trí cụ thể.
- [ ] Đã chọn bước điểm phù hợp.
- [ ] Đã phê duyệt rubric bằng `sg3_approve_rubric`.
- [ ] Roster CSV là danh sách chính thức; alias khớp chính xác với tên file/thư mục.
- [ ] Đã chuẩn bị bản sao lưu bài làm gốc.

## B. Trong khi chấm

- [ ] Mọi bài làm đều có trong manifest.
- [ ] Mỗi folder nhiều HTML đã được chọn entry đúng.
- [ ] Danh tính/lớp chưa khớp được gắn cờ, không đoán.
- [ ] Đã đọc, phân tích và ghi nhận SHA-256.
- [ ] Các điểm đều có evidence và rationale.
- [ ] Không có lỗi trùng lặp bị trừ nhiều lần.
- [ ] Preview hoặc xác nhận trực quan đã thực hiện cho tiêu chí trình bày.
- [ ] Các bài có cảnh báo đã được đưa vào danh sách rà soát.

## C. Trước khi xuất điểm chính thức

- [ ] `sg3_review_batch` không còn lỗi hoặc blocker chưa xử lý.
- [ ] Giáo viên đã rà bài điểm cao, điểm thấp, bài lỗi và các trường hợp đặc biệt.
- [ ] Giáo viên đã gọi `sg3_teacher_approve_grade` cho các bài cần duyệt.
- [ ] Mọi thay đổi so với điểm AI đều có ghi lý do.
- [ ] Đã kiểm tra Excel sheet KET_QUA đúng 5 cột.
- [ ] Đã lưu workbook và audit log của batch.
