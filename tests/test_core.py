import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from smart_grader.core import (
    analyze_html, list_candidate_submissions, match_roster, safe_child,
    extract_submission_files, normalize_identity,
)
from smart_grader.rubric import (
    approve_rubric, calculate_total, read_rubric, rubric_structure_errors,
    validate_grade_record,
)
from smart_grader.xlsx_export import write_xlsx

RUBRIC_PATH = ROOT / "config" / "rubric_k12_l3_draft.json"
GOOD_HTML = ROOT / "tests" / "fixtures" / "good" / "de1_nguyenvana.html"


class TestCore(unittest.TestCase):
    def setUp(self):
        self.rubric = read_rubric(RUBRIC_PATH)

    def test_rubric_total_and_six_source_criteria(self):
        self.assertEqual(rubric_structure_errors(self.rubric), [])
        self.assertEqual(len(self.rubric["criteria"]), 6)
        self.assertEqual(sum(c["points"] for c in self.rubric["criteria"]), 10.0)

    def test_scan_mixed_single_and_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "de1_nguyenvana.html").write_text(GOOD_HTML.read_text(encoding="utf-8"), encoding="utf-8")
            project = root / "HocSinhB"
            project.mkdir()
            (project / "index.html").write_text("<html><head></head><body>Hi</body></html>", encoding="utf-8")
            (project / "subpage.html").write_text("<html><body>Sub</body></html>", encoding="utf-8")
            (project / "assets").mkdir()
            (project / "assets" / "main.css").write_text("body { color: black; }", encoding="utf-8")
            rows = list_candidate_submissions(root)
            self.assertEqual(len(rows), 2)
            one = next(x for x in rows if x["kind"] == "single_file")
            multi = next(x for x in rows if x["kind"] == "project_folder")
            self.assertEqual(one["entry_html"], "de1_nguyenvana.html")
            self.assertEqual(multi["entry_html"], "HocSinhB/index.html")
            self.assertEqual(len(multi["html_files"]), 2)

    def test_ambiguous_html_entry_needs_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            student = root / "Student"
            student.mkdir()
            (student / "home.html").write_text("<html></html>", encoding="utf-8")
            (student / "about.html").write_text("<html></html>", encoding="utf-8")
            result = list_candidate_submissions(root)[0]
            self.assertIsNone(result["entry_html"])
            self.assertEqual(result["status"], "NEEDS_ENTRY_SELECTION")

    def test_static_analysis_detects_required_features(self):
        result = analyze_html(GOOD_HTML, GOOD_HTML.parents[3])
        self.assertTrue(result["findings"]["html_structure"])
        self.assertTrue(result["findings"]["title_exact"])
        self.assertTrue(result["findings"]["list_found"])
        self.assertTrue(all(result["findings"]["list_items_expected"].values()))
        self.assertTrue(result["findings"]["table_has_rowspan"])
        self.assertTrue(result["findings"]["buoi1_rowspan_correct"])
        self.assertTrue(result["findings"]["table_has_three_columns_each_row"])
        self.assertTrue(result["findings"]["all_expected_items_in_one_list"])
        self.assertTrue(result["findings"]["table_has_border"])
        self.assertTrue(result["findings"]["expected_table_content_present"])

    def test_incomplete_bad_html_is_not_marked_good(self):
        bad = ROOT / "tests" / "fixtures" / "bad" / "bai_lam_thieu.html"
        result = analyze_html(bad, bad.parents[2])
        self.assertFalse(result["findings"]["title_exact"])
        self.assertFalse(result["findings"]["list_found"])
        self.assertFalse(result["findings"]["table_has_rowspan"])

    def test_safe_child_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "root"
            root.mkdir()
            with self.assertRaises(ValueError):
                safe_child(root, "../outside.txt")

    def test_roster_matching_is_exact_after_normalization(self):
        self.assertEqual(normalize_identity("Đặng Văn Đạt"), normalize_identity("Dang Van Dat"))
        roster = [{"student_id": "001", "ho_ten": "Nguyễn Văn A", "lop": "12A1", "aliases": ["de1_nguyenvana", "Nguyễn Văn A", "001"]}]
        matched = match_roster("de1_nguyenvana", roster)
        self.assertEqual(matched["identity_status"], "MATCHED_ROSTER")
        self.assertEqual(match_roster("de1_nguyenvan", roster)["identity_status"], "NEEDS_ROSTER_MATCH")

    def test_read_submission_files_folder_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            student = root / "Student"
            (student / "assets").mkdir(parents=True)
            html = student / "index.html"
            html.write_text("<html></html>", encoding="utf-8")
            (student / "assets" / "main.css").write_text("body{}", encoding="utf-8")
            (root / "other_student.html").write_text("<html>private other student</html>", encoding="utf-8")
            files = extract_submission_files(root, "Student", "Student/index.html", recursive=True)
            paths = [x["relative_path"] for x in files]
            self.assertIn("Student/index.html", paths)
            self.assertIn("Student/assets/main.css", paths)
            self.assertNotIn("other_student.html", paths)


class TestRubricApprovalAndGrade(unittest.TestCase):
    def setUp(self):
        self.rubric = read_rubric(RUBRIC_PATH)

    def approved(self, merge="rowspan_only"):
        return approve_rubric(self.rubric, "Giáo viên Tin học", {
            "filename_policy": "pattern_de1_name",
            "list_type_policy": "ul_or_ol",
            "list_content_policy": "proportional_by_items",
            "table_merge_policy": merge,
            "q1_scoring_policy": "ai_proposal_with_teacher_review",
            "q3_content_policy": "proportional_by_cells",
            "score_step": "0.01",
        })

    def record(self, rubric, merge_null=False):
        ids = [c["id"] for c in rubric["criteria"]]
        scores = {cid: 0.0 for cid in ids}
        if merge_null:
            scores["Q3_TABLE_MERGE"] = None
        return {
            "submission_id": "S0001",
            "student_name": "Nguyễn Văn A",
            "class_name": "12A1",
            "source_sha256": "a" * 64,
            "scores": scores,
            "evidence": {cid: ["index.html, dòng 1: bằng chứng"] for cid in ids},
            "rationales": {cid: "Giải thích theo tiêu chí và bằng chứng." for cid in ids},
            "strengths": ["Cấu trúc trang có đủ phần tử cơ bản."],
            "improvements": ["Cần rà soát thêm tính trình bày."],
            "overall_comment": "Bản chấm thử có đủ cấu trúc dữ liệu.",
            "review_flags": [],
        }

    def test_approve_rubric_requires_colspan_spec(self):
        with self.assertRaises(ValueError):
            approve_rubric(self.rubric, "GV", {
                "filename_policy": "pattern_de1_name", "list_type_policy": "ul_or_ol",
                "list_content_policy": "proportional_by_items", "table_merge_policy": "rowspan_and_colspan",
                "q1_scoring_policy": "ai_proposal_with_teacher_review", "q3_content_policy": "proportional_by_cells",
                "score_step": "0.01",
            })

    def test_valid_grade_schema(self):
        rubric = self.approved()
        record = self.record(rubric)
        self.assertEqual(validate_grade_record(record, rubric, "S0001"), [])
        total, partial, complete = calculate_total(record)
        self.assertEqual(total, 0.0)
        self.assertTrue(complete)

    def test_manual_merge_requires_null_and_evidence(self):
        rubric = self.approved("manual_review")
        record = self.record(rubric, merge_null=True)
        self.assertEqual(validate_grade_record(record, rubric, "S0001"), [])
        total, partial, complete = calculate_total(record)
        self.assertIsNone(total)
        self.assertFalse(complete)
        self.assertEqual(partial, 0.0)

    def test_reject_over_maximum_score(self):
        rubric = self.approved()
        record = self.record(rubric)
        record["scores"]["Q1_PAGE"] = 2.5
        errors = validate_grade_record(record, rubric, "S0001")
        self.assertTrue(any("khoảng 0 đến 2" in x for x in errors))

    def test_reject_missing_evidence(self):
        rubric = self.approved()
        record = self.record(rubric)
        record["evidence"]["Q2_LIST_TECHNIQUE"] = []
        errors = validate_grade_record(record, rubric, "S0001")
        self.assertTrue(any("bằng chứng" in x for x in errors))


class TestXlsxExport(unittest.TestCase):
    def test_xlsx_package_and_five_column_main_sheet(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "result.xlsx"
            write_xlsx(
                output,
                [["STT", "HỌ TÊN", "LỚP", "NHẬN XÉT", "ĐIỂM ĐẠT ĐƯỢC"], [1, "Nguyễn Văn A", "12A1", "=HYPERLINK(\"bad\")", 8.5]],
                [["Mã bài", "Tên", "Lớp", "Mã", "Tối đa", "Điểm", "Evidence", "Rationale"]],
                [["S0001", "Điểm", "OK", "Không có lỗi"]],
                [["Chỉ số", "Giá trị", "Ghi chú", ""], ["Tổng", 1, "Mẫu", ""]],
            )
            with zipfile.ZipFile(output) as archive:
                names = archive.namelist()
                self.assertIn("xl/worksheets/sheet1.xml", names)
                root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
                ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                row2 = root.find(".//x:row[@r='2']", ns)
                cells = row2.findall("x:c", ns)
                self.assertEqual(len(cells), 5)
                self.assertEqual(cells[3].attrib.get("t"), "inlineStr")
                # Validate every OOXML part parses as XML, except the relationship file names are still XML.
                for name in names:
                    if name.endswith((".xml", ".rels")):
                        ET.fromstring(archive.read(name))


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestPreviewSafety(unittest.TestCase):
    def test_preview_only_allows_workspace_files_and_inert_schemes(self):
        from smart_grader.preview import is_safe_preview_url
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"
            root.mkdir()
            inside = root / "student" / "index.html"
            inside.parent.mkdir()
            inside.write_text("<html></html>", encoding="utf-8")
            outside = Path(temp) / "private.txt"
            outside.write_text("private", encoding="utf-8")
            self.assertTrue(is_safe_preview_url(inside.as_uri(), root))
            self.assertFalse(is_safe_preview_url(outside.as_uri(), root))
            self.assertFalse(is_safe_preview_url("https://example.com/", root))
            self.assertFalse(is_safe_preview_url("file://server/share/private.txt", root))
            self.assertTrue(is_safe_preview_url("data:text/plain,hello", root))
