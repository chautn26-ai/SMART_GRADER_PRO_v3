# SMART GRADER PRO 3.0

**AI Agent chấm bài thực hành Tin học THPT – Claude Desktop thông thường + MCP + Python**

Bộ dự án này được xây dựng lại dựa trên đúng hai tài liệu thầy cung cấp:

- `01_HUONG_DAN_CHAM/K12_L3_TH_De_1.docx`
- `01_HUONG_DAN_CHAM/Huong_dan_cham_K12_L3.docx`

Phiên bản 3.0 giữ nguyên 6 tiêu chí, tổng 10 điểm từ hướng dẫn chấm gốc. Không tự chia điểm con ngoài tài liệu nguồn. Các lựa chọn chưa rõ phải được giáo viên phê duyệt trước khi chấm chính thức.

## 1. Khả năng chính

- Claude Desktop gọi bộ công cụ SMART GRADER thông qua MCP (stdio/local).
- Đọc đề và hướng dẫn chấm DOCX.
- Quét hỗn hợp: mỗi học sinh một HTML riêng hoặc mỗi học sinh một thư mục dự án.
- Nhận diện thư mục có nhiều HTML; không tự chọn file chính khi mơ hồ.
- Đối chiếu danh sách học sinh CSV bằng alias khớp chính xác đã chuẩn hóa.
- Đọc HTML/CSS/JS/tài nguyên; không thực thi JavaScript.
- Phân tích tĩnh: cấu trúc HTML, title, danh sách ul/ol/li, bảng, nội dung, rowspan/colspan, border, tài nguyên cục bộ.
- Preview tùy chọn bằng Playwright: JavaScript tắt, chặn mạng ngoài và file cục bộ ngoài workspace.
- Kiểm tra điểm, giới hạn thang, bằng chứng, lý do, hash nguồn và trạng thái rubric.
- Lưu nhật ký audit JSONL.
- Giáo viên duyệt điểm cuối; mọi điều chỉnh phải có lý do.
- Xuất Excel: sheet chính chính xác 5 cột, có các sheet phụ chi tiết và kiểm soát.

## 2. Thư mục dự án

```text
SMART_GRADER_PRO_v3/
├── 01_HUONG_DAN_CHAM/       # Đề và hướng dẫn chấm DOCX
├── 02_BAI_LAM_HOC_SINH/     # Bài làm HTML hoặc folder của học sinh
├── 03_DANH_SACH_LOP/        # Roster CSV chính thức
├── 04_KET_QUA/              # Workbook theo từng batch
├── 05_LOGS/                 # audit.jsonl
├── config/
│   ├── settings.json
│   ├── rubric_k12_l3_draft.json
│   └── roster_template.csv
├── docs/                    # Hướng dẫn Agent, quy trình, phân tích đề
├── scripts/                 # Đăng ký MCP, kiểm tra hệ thống
├── src/smart_grader/        # MCP server và các module xử lý
├── tests/                   # Fixture + unit tests
├── install_windows.bat
├── setup_browser.bat        # Tùy chọn
└── CHECK_SYSTEM.bat
```

## 3. Cấu hình máy tính

- Windows 10/11.
- Claude Desktop đã cài đặt và đăng nhập.
- Python 3.11 trở lên.
- Internet trong lần cài thư viện Python.
- Quyền đọc/ghi trong thư mục dự án.

Dự án không yêu cầu Claude Cowork, không cần API key riêng cho Python. Claude Desktop vẫn cần tài khoản/gói có quyền sử dụng mô hình Claude theo điều kiện của nhà cung cấp.

## 4. Cài đặt lần đầu

1. Giải nén toàn bộ dự án vào đường dẫn cố định, ví dụ `C:\SMART_GRADER_PRO_v3`.
2. Không đổi tên/xóa các thư mục `01_...` đến `05_...` nếu chưa sửa `config/settings.json`.
3. Chép danh sách học sinh chính thức vào `03_DANH_SACH_LOP\DANH_SACH_HOC_SINH.csv`. File phải có cột `student_id,ho_ten,lop,aliases`. Trong `aliases`, có thể ghi tên file không phần mở rộng hoặc tên thư mục; nhiều alias phân tách bằng dấu chấm phẩy `;`.
4. Chép bài làm vào `02_BAI_LAM_HOC_SINH`:
   - Dạng A: `de1_nguyenvana.html` nằm trực tiếp trong thư mục.
   - Dạng B: `NguyenVanA\index.html`, kèm CSS/JS/hình ảnh trong cùng thư mục.
   - Nếu một folder có nhiều HTML mà không có `index.html` hoặc `de1_*.html`, Agent sẽ yêu cầu chọn file entry.
5. Chạy `install_windows.bat` bằng cách nhấp đúp.
6. Chờ cài các thư viện Python và cấu hình MCP.
7. Thoát hoàn toàn Claude Desktop rồi mở lại.
8. Trong Claude Desktop, mở Settings → Developer (hoặc Connectors/Local MCP servers tùy phiên bản) và kiểm tra `smart-grader-pro-v3` xuất hiện.
9. Chạy `CHECK_SYSTEM.bat` để chạy kiểm thử.

Installer tạo bản sao cấu hình Claude trước khi cập nhật và chỉ thêm mục `smart-grader-pro-v3`; các MCP server khác được giữ nguyên.

## 5. Cài preview trình duyệt (tùy chọn)

Nếu cần AI xem bố cục trực tiếp, chạy `setup_browser.bat` sau khi cài bản chính. Script cài Playwright và Chromium. Tool `sg3_capture_preview` mở file cục bộ với JavaScript tắt và chặn yêu cầu HTTP/HTTPS. Preview không kiểm thử chức năng JavaScript.

Nếu không cài preview, Agent vẫn phân tích mã nguồn nhưng phải đánh dấu `VISUAL_REVIEW_REQUIRED` cho tiêu chí có yêu cầu trình bày dễ quan sát.

## 6. Việc giáo viên cần xác nhận trước khi chấm

Mở `docs/PHAN_TICH_DE_VA_HUONG_DAN_CHAM.md` và `docs/CHECKLIST_GIAO_VIEN.md`.

Các quyết định quan trọng:

- Tên `de1_hoten.html` là mẫu tên hay tên literal?
- Danh sách chấp nhận cả `ul`/`ol` hay bắt buộc `ul`?
- Chấp nhận điểm nội dung theo tỷ lệ hay all-or-nothing?
- 2 điểm gộp ô chỉ chấm `rowspan` theo đề, yêu cầu cả `colspan` theo guide, hay giáo viên chấm thủ công?
- Bước điểm cần dùng 0,01 / 0,25 / 0,5 / 1,0?

Khuyến nghị kỹ thuật từ đối chiếu đề và hình mẫu: `pattern_de1_name`, `ul_or_ol`, `proportional_by_items`, `rowspan_only`, `ai_proposal_with_teacher_review`, `proportional_by_cells`, `0.01`. Đây chỉ là đề xuất; giáo viên cần phê duyệt bằng MCP tool, không tự động áp dụng.

## 7. Hướng dẫn Agent trong Claude Desktop

1. Tạo Project hoặc cuộc trò chuyện dùng riêng cho SMART GRADER.
2. Đưa toàn bộ `docs/CLAUDE_AGENT_INSTRUCTIONS.md` vào Project Instructions (hoặc gửi ở đầu phiên).
3. Mỗi đợt gửi nội dung `docs/PROMPT_KHOI_DONG.md`.
4. Kiểm tra `sg3_project_status`, `sg3_read_source_documents`, `sg3_get_rubric`.
5. Chỉ khi giáo viên xác nhận, mới gọi `sg3_approve_rubric`.
6. Chạy đợt chấm theo prompt; xem báo cáo kiểm soát và danh sách cần duyệt.
7. Giáo viên phê duyệt từng điểm bằng `sg3_teacher_approve_grade`.
8. Xuất `KET_QUA_CHAM_DIEM.xlsx` bằng `sg3_export_excel`.

## 8. Công cụ MCP

| Tool | Chức năng |
|---|---|
| `sg3_project_status` | Kiểm tra cấu hình, nguồn, rubric và thư mục |
| `sg3_read_source_documents` | Đọc DOCX đề và hướng dẫn chấm |
| `sg3_get_rubric` | Đọc rubric/điểm cần phê duyệt |
| `sg3_approve_rubric` | Phê duyệt các chính sách chấm do giáo viên chọn |
| `sg3_rescan_rubric_draft` | Đưa rubric về dự thảo và tăng version sau khi sửa |
| `sg3_scan_submissions` | Quét toàn bộ bài, tạo batch |
| `sg3_list_submissions` | Liệt kê manifest |
| `sg3_select_entry_html` | Chọn HTML entry trong folder có nhiều HTML |
| `sg3_read_submission` | Đọc mã và tài nguyên, lấy SHA-256 |
| `sg3_analyze_submission` | Phân tích tĩnh HTML/CSS |
| `sg3_capture_preview` | Chụp preview an toàn (tùy chọn) |
| `sg3_get_grade_schema` | Lấy sáu tiêu chí và cấu trúc JSON chấm |
| `sg3_save_grade` | Xác thực, lưu điểm đề xuất |
| `sg3_teacher_approve_grade` | Giáo viên phê duyệt điểm cuối; lưu lý do điều chỉnh |
| `sg3_review_batch` | Kiểm tra chéo toàn đợt |
| `sg3_teacher_review_list` | Danh sách việc giáo viên phải duyệt |
| `sg3_export_excel` | Xuất workbook |

## 9. Cấu trúc Excel

File được tạo tại:

`04_KET_QUA/batches/<batch_id>/KET_QUA_CHAM_DIEM.xlsx`

- `KET_QUA`: chính xác 5 cột: STT, HỌ TÊN, LỚP, NHẬN XÉT, ĐIỂM ĐẠT ĐƯỢC.
- `CHI_TIET`: 6 tiêu chí, điểm tối đa, điểm đề xuất/điểm gộp thủ công, evidence và rationale.
- `KIEM_SOAT`: các trạng thái, cảnh báo, phê duyệt.
- `THONG_KE`: số bài, điểm trung bình, cao nhất/thấp nhất và trung bình theo lớp.

Dòng chưa được giáo viên duyệt sẽ gắn nhãn điểm đề xuất. Dòng đã duyệt dùng điểm cuối của giáo viên; không ghi đè đề xuất AI.

## 10. Tự kiểm tra và nhật ký

- `CHECK_SYSTEM.bat` chạy compile và unit tests.
- Test bao gồm: quét hỗn hợp, chọn entry, phát hiện tiêu chí HTML, chặn path traversal, chuẩn hóa tên tiếng Việt có Đ/đ, chặn preview truy cập file ngoài workspace, đối chiếu roster chính xác, xác thực điểm, chế độ manual review và cấu trúc XLSX.
- `05_LOGS/audit.jsonl` ghi các thao tác quan trọng.
- Mỗi bản chấm gắn SHA-256 của HTML entry; nếu bài bị sửa sau khi đọc/phân tích, lưu điểm bị từ chối hoặc batch review báo lỗi.

## 11. An toàn và quyền riêng tư

- Không chạy JavaScript từ học sinh.
- Không kết nối website ngoài.
- Không sửa file bài gốc.
- Giới hạn workspace, số file, dung lượng và số bài trong một batch.
- Tài liệu và dữ liệu định danh học sinh chỉ dùng theo phạm vi được nhà trường cho phép; không đưa file học sinh vào dịch vụ AI nếu chưa đáp ứng yêu cầu bảo vệ dữ liệu hiện hành.

## 12. Mở rộng khi cần

Tạo rubric JSON mới trong `config/`, tăng `rubric_id` và `version`; bổ sung source reader/analyzer cho định dạng mới nhưng giữ nguyên lớp `Grade Validator`, `Audit`, `Batch Review` và `Exporter`. Xem `docs/KIEN_TRUC_HE_THONG.md`.

## 13. Khắc phục sự cố

- MCP không hiện: mở cấu hình Claude tại `%APPDATA%\Claude\claude_desktop_config.json`; kiểm tra đường dẫn python và `SMART_GRADER_HOME`; thoát hẳn rồi mở lại Claude.
- Python không tìm thấy: cài Python 3.11+ và chạy lại `install_windows.bat`.
- Cài package lỗi: kiểm tra Internet, sau đó chạy lại installer.
- Không đọc được DOCX: chạy lại installer để cài `python-docx`.
- Preview lỗi: chạy `setup_browser.bat`; nếu vẫn lỗi thì dùng static analyzer và đánh dấu kiểm tra giao diện thủ công.
- Bài không ghép đúng học sinh: sửa alias trong roster, không để Agent đoán gần đúng.
- Không lưu được điểm: đọc `validation_errors`, xử lý các trường còn thiếu; bảo đảm đã đọc và phân tích đúng phiên bản HTML.
