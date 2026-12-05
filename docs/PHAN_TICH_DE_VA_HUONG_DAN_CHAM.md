# PHÂN TÍCH ĐỀ VÀ HƯỚNG DẪN CHẤM – K12 L3 THỰC HÀNH

## 1. Căn cứ nguồn

- `01_HUONG_DAN_CHAM/K12_L3_TH_De_1.docx`: Đề KTTX thực hành lần 3, học kì I, lớp 12, năm học 2026–2027, môn Tin học; thời gian 20 phút.
- `01_HUONG_DAN_CHAM/Huong_dan_cham_K12_L3.docx`: Hướng dẫn chấm 1 trang.

Đề ở trang 1 nêu 3 câu với điểm lần lượt 2, 4, 4. Trang 2 có hình dự kiến sản phẩm: danh sách hiển thị dấu đầu dòng và bảng có ba cột, ô “Buổi 1” được gộp theo chiều dọc.

## 2. Nội dung đề

### Câu 1 – 2 điểm

Tạo trang HTML hoàn chỉnh, tên mẫu `de1_hoten.html`, chứa nội dung của Câu 1 và Câu 2; có `<title>Bài kiểm tra thực hành – Đề 1</title>`; trình bày rõ ràng, dễ quan sát.

### Câu 2 – 4 điểm

Tạo danh sách công việc cần làm trong buổi học Tin học:

1. Mở máy tính.
2. Đăng nhập tài khoản.
3. Mở phần mềm soạn thảo.

Hướng dẫn chấm chia thành kỹ thuật 3 điểm và nội dung 1 điểm.

### Câu 3 – 4 điểm

Tạo bảng “Bảng hoạt động buổi học” với các cột Buổi học, Nội dung, Thời lượng và ba dòng dữ liệu:

- Buổi 1 – Khởi động máy – 15 phút.
- Buổi 1 – Thực hành HTML – 30 phút.
- Buổi 2 – Ôn tập – 45 phút.

Yêu cầu đề ghi: “Buổi 1” phải dùng `rowspan`; bảng có border và trình bày rõ ràng.

Hướng dẫn chấm chia thành: cấu trúc bảng 1 điểm; đủ nội dung 1 điểm; sử dụng Rowspan, Colspan đúng 2 điểm.

## 3. Đối chiếu tổng điểm

| Thành phần hướng dẫn chấm | Điểm |
|---|---:|
| Câu 1 – Cấu trúc/lưu đúng yêu cầu | 2 |
| Câu 2 – Kỹ thuật danh sách | 3 |
| Câu 2 – Đủ nội dung | 1 |
| Câu 3 – Đúng cấu trúc bảng | 1 |
| Câu 3 – Đủ nội dung | 1 |
| Câu 3 – Kỹ thuật gộp ô | 2 |
| **Tổng** | **10** |

Tổng số học khớp 10 điểm. SMART GRADER không tự chia nhỏ các trọng số lớn thành điểm con vì hướng dẫn chấm gốc không cung cấp phân bổ đó.

## 4. Các quyết định cần giáo viên xác nhận

### 4.1. `rowspan` và `colspan`

- Đề chỉ yêu cầu “Buổi 1” dùng `rowspan`.
- Hướng dẫn chấm ghi “Rowspan, Colspan đúng” cho 2 điểm.
- Hình dự kiến sản phẩm ở trang 2 chỉ cho thấy gộp hàng ở ô “Buổi 1”; không nhìn thấy tình huống cần gộp cột.
- Khuyến nghị: chọn `rowspan_only` để không phạt học sinh vì không thực hiện yêu cầu `colspan` chưa được nêu trong đề. Chọn `rowspan_and_colspan` chỉ khi giáo viên bổ sung rõ ô nào phải gộp cột. Có thể chọn `manual_review` nếu muốn giáo viên trực tiếp cho điểm tiêu chí 2 điểm.

### 4.2. Tên file

`de1_hoten.html` được hiểu hợp lý là mẫu tên, trong đó `hoten` thay bằng họ tên hoặc quy ước tên đã thống nhất. Khuyến nghị `pattern_de1_name`. Có thể chọn `any_html` nếu không chấm theo tên file.

### 4.3. Kiểu danh sách

Đề không ghi trực tiếp `ul` hay `ol`; hình mẫu dùng bullet. Khuyến nghị chấp nhận cả `ul` và `ol` nếu yêu cầu chính là tạo danh sách HTML; nếu cần bám sát hình mẫu, giáo viên chọn `ul_only`.

### 4.4. Điểm thành phần

Hướng dẫn chấm gốc không nêu cách chia điểm bên trong từng tiêu chí lớn. AI chỉ đề xuất điểm có căn cứ và giải trình; giáo viên phải duyệt cuối cùng. Không tự chế thêm trọng số con.

## 5. Rubric vận hành

Rubric phiên bản 1.0 giữ nguyên 6 tiêu chí, tổng 10 điểm. Mỗi tiêu chí có các chiều quan sát và yêu cầu bằng chứng, nhưng không có điểm con độc lập. Các quyết định chưa chốt giữ trạng thái `PENDING_TEACHER_APPROVAL`.
