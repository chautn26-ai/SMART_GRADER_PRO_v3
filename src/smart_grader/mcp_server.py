from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP, Image

from .core import (
    analyze_html, extract_submission_files, list_candidate_submissions, load_docx_text,
    load_roster, match_roster, now_iso, safe_child, sha256_file,
)
from .preview import capture_static_preview
from .rubric import (
    approve_rubric, calculate_total, read_rubric, rubric_structure_errors,
    validate_grade_record,
)
from .storage import (
    batch_path, load_batch, load_rubric, load_settings, log_event, project_home,
    project_path, save_batch, save_rubric, save_settings, workspace_root,
)
from .xlsx_export import write_xlsx

mcp = FastMCP("SMART_GRADER_PRO_V3")


def _get_submission(state: dict[str, Any], submission_id: str) -> dict[str, Any]:
    for submission in state.get("submissions", []):
        if submission.get("submission_id") == submission_id:
            return submission
    raise ValueError(f"Không tồn tại mã bài {submission_id} trong đợt chấm hiện tại.")


def _save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def _grade_path(batch_id: str, submission_id: str) -> Path:
    return batch_path(batch_id) / "grades" / f"{submission_id}.json"


def _analysis_path(batch_id: str, submission_id: str) -> Path:
    return batch_path(batch_id) / "analysis" / f"{submission_id}.json"


@mcp.tool()
def sg3_project_status() -> dict[str, Any]:
    """Kiểm tra phiên bản dự án, đường dẫn workspace, nguồn đề, rubric và kết nối các thư mục."""
    settings = load_settings()
    root = workspace_root(settings)
    rubric = load_rubric(settings)
    rubric_errors = rubric_structure_errors(rubric)
    directories = {
        key: project_path(value, settings).exists()
        for key, value in {
            "exam": settings["exam_file"],
            "marking_guide": settings["marking_guide_file"],
            "submissions": settings["submissions_dir"],
            "roster": settings["roster_file"],
            "output": settings["output_dir"],
            "logs": settings["logs_dir"],
        }.items()
    }
    return {
        "project": "SMART GRADER PRO",
        "version": "3.0.0",
        "workspace_root": str(root),
        "directories": directories,
        "rubric_id": rubric.get("rubric_id"),
        "rubric_version": rubric.get("version"),
        "rubric_approval": rubric.get("approval", {}).get("status"),
        "total_points": rubric.get("total_points"),
        "rubric_structure_errors": rubric_errors,
        "active_batch_id": settings.get("active_batch_id"),
        "policy": {
            "student_javascript_execution": False,
            "external_network": False,
            "original_submission_modification": False,
        },
    }


@mcp.tool()
def sg3_read_source_documents() -> dict[str, Any]:
    """Đọc file đề và hướng dẫn chấm DOCX đã cấu hình, trả về nội dung để kiểm chứng rubric."""
    settings = load_settings()
    result = {}
    for key in ("exam_file", "marking_guide_file"):
        source_path = project_path(settings[key], settings)
        if not source_path.exists():
            result[key] = {"path": settings[key], "error": "Không tìm thấy file nguồn."}
        else:
            result[key] = {"path": settings[key], "text": load_docx_text(source_path)}
    log_event("read_source_documents", settings=settings, files=list(result))
    return result


@mcp.tool()
def sg3_get_rubric() -> dict[str, Any]:
    """Lấy rubric, thang điểm, nguồn căn cứ và trạng thái các quyết định giáo viên cần duyệt."""
    rubric = load_rubric()
    return {"rubric": rubric, "structure_errors": rubric_structure_errors(rubric)}


@mcp.tool()
def sg3_approve_rubric(
    approved_by: str,
    filename_policy: str,
    list_type_policy: str,
    list_content_policy: str,
    table_merge_policy: str,
    q1_scoring_policy: str,
    q3_content_policy: str,
    score_step: str,
    colspan_specification: str = "",
) -> dict[str, Any]:
    """Ghi nhận quyết định của giáo viên để khóa rubric trước khi chấm chính thức."""
    rubric = load_rubric()
    decisions: dict[str, Any] = {
        "filename_policy": filename_policy,
        "list_type_policy": list_type_policy,
        "list_content_policy": list_content_policy,
        "table_merge_policy": table_merge_policy,
        "q1_scoring_policy": q1_scoring_policy,
        "q3_content_policy": q3_content_policy,
        "score_step": score_step,
    }
    if colspan_specification.strip():
        decisions["colspan_specification"] = colspan_specification.strip()
    approved = approve_rubric(rubric, approved_by, decisions)
    save_rubric(approved)
    log_event("rubric_approved", approved_by=approved_by, decisions=decisions)
    return {"approved": True, "rubric_id": approved["rubric_id"], "version": approved["version"], "approval": approved["approval"]}


@mcp.tool()
def sg3_rescan_rubric_draft(change_reason: str) -> dict[str, Any]:
    """Đưa rubric về trạng thái dự thảo sau khi giáo viên yêu cầu chỉnh sửa; bắt buộc ghi lý do."""
    if len(change_reason.strip()) < 8:
        raise ValueError("Cần ghi lý do thay đổi rubric ít nhất 8 ký tự.")
    rubric = load_rubric()
    current = rubric.get("approval", {})
    rubric["approval"] = {
        "status": "PENDING_TEACHER_APPROVAL",
        "approved_by": None,
        "approved_at": None,
        "decisions": {},
        "notes": [f"Rubric được đưa lại về dự thảo: {change_reason.strip()}", f"Phê duyệt trước: {current.get('approved_by') or 'chưa có'}"],
    }
    version = rubric.get("version", "1.0.0-draft")
    parts = version.replace("-draft", "").split(".")
    try:
        parts[-1] = str(int(parts[-1]) + 1)
        rubric["version"] = ".".join(parts) + "-draft"
    except Exception:
        rubric["version"] = version + ".1-draft"
    save_rubric(rubric)
    log_event("rubric_reset_to_draft", reason=change_reason)
    return {"status": "PENDING_TEACHER_APPROVAL", "version": rubric["version"], "reason": change_reason}


@mcp.tool()
def sg3_scan_submissions() -> dict[str, Any]:
    """Quét HTML rời và thư mục dự án hỗn hợp, đối chiếu roster, tạo batch mới, không di chuyển file."""
    settings = load_settings()
    root = workspace_root(settings)
    submissions_root = project_path(settings["submissions_dir"], settings)
    candidates = list_candidate_submissions(submissions_root)
    max_count = int(settings.get("max_submissions_per_batch", 500))
    if len(candidates) > max_count:
        raise ValueError(f"Tìm thấy {len(candidates)} bài, vượt giới hạn {max_count}. Hãy chia đợt chấm.")
    roster = load_roster(project_path(settings["roster_file"], settings))
    for candidate in candidates:
        identity = match_roster(candidate["label"], roster)
        candidate["identity"] = identity
        subroot = candidate["submission_root"]
        if subroot == ".":
            candidate["submission_root"] = settings["submissions_dir"]
        else:
            candidate["submission_root"] = (Path(settings["submissions_dir"]) / subroot).as_posix()
        if candidate.get("entry_html"):
            candidate["entry_html"] = (Path(settings["submissions_dir"]) / candidate["entry_html"]).as_posix()
        candidate["html_files"] = [
            (Path(settings["submissions_dir"]) / item).as_posix()
            for item in candidate.get("html_files", [])
        ]
        if identity["identity_status"] != "MATCHED_ROSTER":
            candidate.setdefault("review_flags", []).append(identity["identity_status"])
    batch_id = "SG3-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:5].upper()
    rubric = load_rubric(settings)
    state = {
        "batch_id": batch_id,
        "created_at": now_iso(),
        "status": "SCANNED",
        "rubric_id": rubric.get("rubric_id"),
        "rubric_version": rubric.get("version"),
        "rubric_approval": rubric.get("approval", {}).get("status"),
        "submission_count": len(candidates),
        "submissions": candidates,
        "grades": {},
        "review": None,
    }
    save_batch(batch_id, state, settings)
    settings["active_batch_id"] = batch_id
    save_settings(settings)
    log_event("scan_submissions", settings=settings, batch_id=batch_id, submission_count=len(candidates))
    return {
        "batch_id": batch_id,
        "submission_count": len(candidates),
        "identity_matched": sum(x["identity"]["identity_status"] == "MATCHED_ROSTER" for x in candidates),
        "needs_identity_review": sum(x["identity"]["identity_status"] != "MATCHED_ROSTER" for x in candidates),
        "needs_entry_selection": sum(not x.get("entry_html") for x in candidates),
        "submissions": candidates,
    }


@mcp.tool()
def sg3_list_submissions(batch_id: str = "") -> dict[str, Any]:
    """Liệt kê manifest bài làm: HTML entry, thư mục tài nguyên, định danh và trạng thái."""
    current, state = load_batch(batch_id or None)
    return {
        "batch_id": current,
        "status": state.get("status"),
        "submissions": [
            {key: item.get(key) for key in (
                "submission_id", "label", "kind", "submission_root", "entry_html",
                "html_files", "status", "identity", "review_flags",
            )}
            for item in state.get("submissions", [])
        ],
    }


@mcp.tool()
def sg3_select_entry_html(submission_id: str, entry_html_relative_path: str) -> dict[str, Any]:
    """Chọn HTML chính cho thư mục dự án có nhiều file; đường dẫn tính từ workspace root."""
    settings = load_settings()
    batch_id, state = load_batch(settings=settings)
    submission = _get_submission(state, submission_id)
    path = safe_child(workspace_root(settings), entry_html_relative_path)
    allowed = [safe_child(workspace_root(settings), value) for value in submission.get("html_files", [])]
    if path not in allowed:
        raise ValueError("File được chọn không thuộc danh sách HTML của bài này.")
    submission["entry_html"] = path.relative_to(workspace_root(settings)).as_posix()
    submission["status"] = "PENDING"
    save_batch(batch_id, state, settings)
    log_event("select_entry_html", settings=settings, batch_id=batch_id, submission_id=submission_id, entry_html=entry_html_relative_path)
    return {"submission_id": submission_id, "selected_entry_html": submission["entry_html"], "status": submission["status"]}


@mcp.tool()
def sg3_read_submission(submission_id: str) -> dict[str, Any]:
    """Đọc mã HTML/CSS/JS và metadata tài nguyên; không thực thi JavaScript, không truy cập mạng."""
    settings = load_settings()
    batch_id, state = load_batch(settings=settings)
    submission = _get_submission(state, submission_id)
    if not submission.get("entry_html"):
        raise ValueError("Bài có nhiều file HTML và chưa chọn entry; gọi sg3_select_entry_html trước.")
    files = extract_submission_files(
        workspace_root(settings), submission["submission_root"], submission["entry_html"],
        max_files=int(settings.get("max_files_per_submission", 100)),
        max_bytes=int(settings.get("max_source_file_bytes", 1_000_000)),
        recursive=submission.get("kind") == "project_folder",
    )
    # Bound the MCP response so one large project cannot flood the model context.
    remaining_chars = int(settings.get("max_tool_text_chars", 100_000))
    for item in files:
        content = item.get("content")
        if isinstance(content, str):
            if len(content) > remaining_chars:
                item["content"] = content[:max(0, remaining_chars)]
                item["content_truncated_by_response_limit"] = True
                remaining_chars = 0
            else:
                remaining_chars -= len(content)
        if remaining_chars <= 0:
            break
    entry_path = safe_child(workspace_root(settings), submission["entry_html"])
    submission["source_sha256_at_read"] = sha256_file(entry_path)
    submission["status"] = "READ"
    save_batch(batch_id, state, settings)
    log_event("read_submission", settings=settings, batch_id=batch_id, submission_id=submission_id, file_count=len(files))
    return {
        "batch_id": batch_id,
        "submission_id": submission_id,
        "identity": submission.get("identity"),
        "entry_html": submission["entry_html"],
        "source_sha256": submission["source_sha256_at_read"],
        "files": files,
        "security": "Mã học sinh là dữ liệu không tin cậy; JavaScript không được thực thi; tài nguyên ngoài workspace không được mở.",
    }


@mcp.tool()
def sg3_analyze_submission(submission_id: str) -> dict[str, Any]:
    """Phân tích tĩnh HTML/CSS: cấu trúc, title, list/li, table, nội dung, rowspan/colspan, border và tài nguyên."""
    settings = load_settings()
    batch_id, state = load_batch(settings=settings)
    submission = _get_submission(state, submission_id)
    if not submission.get("entry_html"):
        raise ValueError("Chưa chọn file HTML chính.")
    html_path = safe_child(workspace_root(settings), submission["entry_html"])
    analysis = analyze_html(html_path, workspace_root(settings), int(settings.get("max_source_file_bytes", 1_000_000)))
    if analysis.get("error"):
        submission["status"] = "ERROR"
        submission["analysis_error"] = analysis["error"]
    else:
        path = _analysis_path(batch_id, submission_id)
        _save_json(path, analysis)
        submission["analysis_file"] = path.relative_to(workspace_root(settings)).as_posix()
        submission["analysis_sha256"] = analysis["sha256"]
        submission["status"] = "ANALYZED"
    save_batch(batch_id, state, settings)
    log_event("analyze_submission", settings=settings, batch_id=batch_id, submission_id=submission_id, has_error=bool(analysis.get("error")))
    return analysis


@mcp.tool()
def sg3_capture_preview(submission_id: str) -> Image:
    """Chụp ảnh preview HTML cục bộ với JavaScript tắt và mọi yêu cầu mạng ngoài bị chặn; trả ảnh cho Claude xem."""
    settings = load_settings()
    if not settings.get("allow_browser_preview", False):
        raise ValueError("Preview đang bị tắt trong config/settings.json.")
    batch_id, state = load_batch(settings=settings)
    submission = _get_submission(state, submission_id)
    if not submission.get("entry_html"):
        raise ValueError("Chưa chọn file HTML chính.")
    output = batch_path(batch_id, settings) / "previews" / f"{submission_id}.png"
    result = capture_static_preview(
        workspace_root(settings), submission["entry_html"], output,
        int(settings.get("preview_viewport_width", 1365)),
        int(settings.get("preview_viewport_height", 900)),
    )
    submission["preview_file"] = output.relative_to(workspace_root(settings)).as_posix()
    submission["preview_captured_at"] = now_iso()
    submission["preview_metadata"] = result
    save_batch(batch_id, state, settings)
    log_event("capture_preview", settings=settings, batch_id=batch_id, submission_id=submission_id, preview_file=submission["preview_file"])
    return Image(path=str(output))


@mcp.tool()
def sg3_get_grade_schema() -> dict[str, Any]:
    """Trả về 6 criterion ID, điểm tối đa, yêu cầu bằng chứng, quyết định rubric và schema bản chấm."""
    rubric = load_rubric()
    return {
        "rubric_id": rubric["rubric_id"],
        "version": rubric["version"],
        "approval": rubric["approval"],
        "criteria": [
            {"id": c["id"], "question": c["question"], "max_points": c["points"],
             "assessment_dimensions": c.get("assessment_dimensions", []),
             "evidence_requirements": c.get("evidence_requirements", [])}
            for c in rubric["criteria"]
        ],
        "grade_record_required_fields": [
            "submission_id", "student_name", "class_name", "source_sha256",
            "scores", "evidence", "rationales", "strengths", "improvements", "overall_comment",
        ],
        "grade_record_example": {
            "submission_id": "S0001",
            "student_name": "Nguyễn Văn A",
            "class_name": "12A1",
            "source_sha256": "sha256-of-entry-html",
            "scores": {c["id"]: 0 for c in rubric["criteria"]},
            "evidence": {c["id"]: ["file.html, dòng 1: bằng chứng trích từ mã nguồn hoặc static check"] for c in rubric["criteria"]},
            "rationales": {c["id"]: "Lý do cho điểm theo tiêu chí." for c in rubric["criteria"]},
            "strengths": ["Điểm mạnh cụ thể"],
            "improvements": ["Điểm cần cải thiện cụ thể"],
            "overall_comment": "Nhận xét tổng hợp theo bằng chứng.",
            "review_flags": [],
        },
    }


@mcp.tool()
def sg3_save_grade(grade_record_json: str) -> dict[str, Any]:
    """Xác thực và lưu đề xuất điểm JSON: đủ tiêu chí, không vượt điểm, đủ evidence/rationale, kiểm tra hash."""
    try:
        record = json.loads(grade_record_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"grade_record_json không phải JSON hợp lệ: {exc}") from exc
    settings = load_settings()
    batch_id, state = load_batch(settings=settings)
    submission_id = str(record.get("submission_id", ""))
    submission = _get_submission(state, submission_id)
    rubric = load_rubric(settings)
    errors = validate_grade_record(record, rubric, expected_submission_id=submission_id)
    identity = submission.get("identity", {})
    if identity.get("identity_status") == "MATCHED_ROSTER":
        if record.get("student_name") != identity.get("student_name"):
            errors.append("Họ tên trong grade record không khớp roster; không được tự sửa hoặc đoán.")
        if record.get("class_name") != identity.get("class_name"):
            errors.append("Lớp trong grade record không khớp roster; không được tự sửa hoặc đoán.")
    else:
        if record.get("student_name") != "CHƯA XÁC MINH" or record.get("class_name") != "CHƯA XÁC ĐỊNH":
            errors.append("Danh tính chưa khớp roster: phải dùng student_name='CHƯA XÁC MINH' và class_name='CHƯA XÁC ĐỊNH', không suy đoán.")
    entry_path = safe_child(workspace_root(settings), submission.get("entry_html") or "__missing__")
    if not entry_path.exists():
        errors.append("Không tìm thấy HTML entry tại thời điểm lưu điểm.")
    else:
        current_hash = sha256_file(entry_path)
        supplied_hash = str(record.get("source_sha256", ""))
        if not supplied_hash:
            errors.append("Bản chấm phải chứa source_sha256 lấy từ sg3_read_submission.")
        elif supplied_hash != current_hash:
            errors.append("Bài làm đã thay đổi kể từ lần đọc; cần đọc/phân tích lại trước khi chấm.")
        analysis_path = _analysis_path(batch_id, submission_id)
        if not analysis_path.exists():
            errors.append("Chưa có kết quả phân tích tĩnh; gọi sg3_analyze_submission trước khi lưu điểm.")
        else:
            analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
            if analysis.get("sha256") != current_hash:
                errors.append("Kết quả phân tích tĩnh không cùng phiên bản HTML hiện tại; cần phân tích lại.")
    if errors:
        return {"saved": False, "validation_errors": errors}

    flags = set(str(x) for x in record.get("review_flags", []) if str(x).strip())
    if rubric.get("approval", {}).get("status") != "APPROVED_WITH_TEACHER_DECISION":
        flags.add("RUBRIC_NOT_APPROVED")
    if submission.get("identity", {}).get("identity_status") != "MATCHED_ROSTER":
        flags.add("IDENTITY_REVIEW_REQUIRED")
    if not submission.get("preview_file") and "VISUAL_REVIEW_NOT_REQUIRED" not in flags:
        flags.add("VISUAL_REVIEW_REQUIRED")
    if submission.get("status") == "NEEDS_ENTRY_SELECTION":
        flags.add("ENTRY_HTML_SELECTION_REQUIRED")
    if rubric.get("approval", {}).get("decisions", {}).get("table_merge_policy") == "manual_review":
        flags.add("Q3_MERGE_MANUAL_REVIEW")
    total, partial, complete = calculate_total(record)
    record["total_proposed_score"] = total
    record["partial_score_excluding_unscored_manual_items"] = partial
    record["score_complete"] = complete
    record["review_flags"] = sorted(flags)
    record["score_status"] = "NEEDS_REVIEW" if flags or not complete else "READY_FOR_TEACHER_APPROVAL"
    record["rubric_id"] = rubric["rubric_id"]
    record["rubric_version"] = rubric["version"]
    record["saved_at"] = now_iso()
    path = _grade_path(batch_id, submission_id)
    _save_json(path, record)
    state.setdefault("grades", {})[submission_id] = {
        "file": path.relative_to(workspace_root(settings)).as_posix(),
        "total": total,
        "status": record["score_status"],
        "review_flags": record["review_flags"],
    }
    submission["status"] = "GRADED"
    save_batch(batch_id, state, settings)
    log_event("save_grade", settings=settings, batch_id=batch_id, submission_id=submission_id,
              score=total, partial_score=partial, status=record["score_status"], flags=record["review_flags"])
    return {
        "saved": True,
        "submission_id": submission_id,
        "total_proposed_score": total,
        "partial_score": partial,
        "score_complete": complete,
        "status": record["score_status"],
        "review_flags": record["review_flags"],
    }


@mcp.tool()
def sg3_teacher_approve_grade(
    submission_id: str,
    approved_by: str,
    approved_total_score: float,
    approval_note: str = "",
    acknowledge_review_flags: bool = False,
    manual_merge_score: float | None = None,
) -> dict[str, Any]:
    """Giáo viên phê duyệt điểm tổng cuối cùng; mọi điều chỉnh so với AI phải có lý do và được lưu audit."""
    if not approved_by.strip():
        raise ValueError("Cần nhập họ tên người duyệt điểm.")
    settings = load_settings()
    batch_id, state = load_batch(settings=settings)
    submission = _get_submission(state, submission_id)
    path = _grade_path(batch_id, submission_id)
    if not path.exists():
        raise ValueError("Bài chưa có bản ghi điểm AI.")
    record = json.loads(path.read_text(encoding="utf-8"))
    rubric = load_rubric(settings)
    if rubric.get("approval", {}).get("status") != "APPROVED_WITH_TEACHER_DECISION":
        raise ValueError("Không thể phê duyệt điểm khi rubric chưa được giáo viên phê duyệt.")
    manual_merge_policy = rubric.get("approval", {}).get("decisions", {}).get("table_merge_policy") == "manual_review"
    partial_score = float(record.get("partial_score_excluding_unscored_manual_items", 0))
    if manual_merge_policy:
        if record.get("scores", {}).get("Q3_TABLE_MERGE") is not None:
            raise ValueError("Bản chấm đang dùng manual_review nhưng Q3_TABLE_MERGE không để trống.")
        if manual_merge_score is None:
            raise ValueError("Chính sách manual_review yêu cầu giáo viên nhập manual_merge_score (0 đến 2).")
        manual_merge_score = float(manual_merge_score)
        if manual_merge_score < 0 or manual_merge_score > 2:
            raise ValueError("manual_merge_score phải nằm trong khoảng 0 đến 2.")
        step_for_merge = float(rubric.get("approval", {}).get("decisions", {}).get("score_step", "0.01"))
        if step_for_merge > 0 and abs(manual_merge_score / step_for_merge - round(manual_merge_score / step_for_merge)) > 1e-6:
            raise ValueError(f"manual_merge_score phải theo bước {step_for_merge:g}.")
        partial_score += manual_merge_score
    else:
        if manual_merge_score is not None:
            raise ValueError("Chỉ nhập manual_merge_score khi rubric chọn manual_review.")
        if not record.get("score_complete") or record.get("total_proposed_score") is None:
            raise ValueError("Bản điểm chưa đầy đủ; không thể phê duyệt điểm tổng.")
        partial_score = float(record["total_proposed_score"])
    score = float(approved_total_score)
    if score < 0 or score > float(rubric["total_points"]):
        raise ValueError(f"Điểm duyệt phải nằm trong khoảng 0 đến {rubric['total_points']}.")
    step = float(rubric.get("approval", {}).get("decisions", {}).get("score_step", "0.01"))
    if step > 0 and abs(score / step - round(score / step)) > 1e-6:
        raise ValueError(f"Điểm duyệt phải theo bước {step:g}.")
    proposed = record.get("total_proposed_score")
    if abs(score - partial_score) > 0.001 and len(approval_note.strip()) < 8:
        raise ValueError("Điểm duyệt khác tổng điểm tiêu chí/điểm gộp thủ công; cần ghi lý do điều chỉnh tối thiểu 8 ký tự.")
    flags = list(record.get("review_flags", []))
    if flags and not acknowledge_review_flags:
        raise ValueError("Bài còn cờ rà soát. Đánh dấu acknowledge_review_flags=true sau khi giáo viên đã kiểm tra các cờ.")
    if submission.get("identity", {}).get("identity_status") != "MATCHED_ROSTER":
        raise ValueError("Chưa thể phê duyệt: danh tính học sinh chưa được đối chiếu bằng roster chính xác.")
    record["teacher_approval"] = {
        "status": "APPROVED",
        "approved_by": approved_by.strip(),
        "approved_at": now_iso(),
        "approved_total_score": round(score, 2),
        "manual_merge_score": round(manual_merge_score, 2) if manual_merge_score is not None else None,
        "approval_note": approval_note.strip(),
        "acknowledged_review_flags": flags if acknowledge_review_flags else [],
    }
    record["score_status"] = "TEACHER_APPROVED"
    _save_json(path, record)
    state.setdefault("grades", {})[submission_id]["status"] = "TEACHER_APPROVED"
    state["grades"][submission_id]["approved_total_score"] = round(score, 2)
    save_batch(batch_id, state, settings)
    log_event("teacher_approve_grade", settings=settings, batch_id=batch_id, submission_id=submission_id,
              approved_by=approved_by, proposed_score=proposed, approved_score=round(score, 2), approval_note=approval_note)
    return {"approved": True, "submission_id": submission_id, "proposed_score": proposed,
            "manual_merge_score": manual_merge_score, "approved_total_score": round(score, 2), "status": "TEACHER_APPROVED"}


@mcp.tool()
def sg3_review_batch(batch_id: str = "") -> dict[str, Any]:
    """Kiểm tra chéo toàn đợt: bài thiếu, identity, hash, rubric, điểm từng tiêu chí và bằng chứng."""
    settings = load_settings()
    current, state = load_batch(batch_id or None, settings)
    rubric = load_rubric(settings)
    findings: list[dict[str, Any]] = []
    totals: list[float] = []
    graded_count = 0
    for submission in state.get("submissions", []):
        sid = submission["submission_id"]
        grade_path = _grade_path(current, sid)
        if not grade_path.exists():
            findings.append({"submission_id": sid, "severity": "ERROR", "issue": "Bài chưa có bản ghi chấm."})
            continue
        record = json.loads(grade_path.read_text(encoding="utf-8"))
        graded_count += 1
        for error in validate_grade_record(record, rubric, expected_submission_id=sid):
            findings.append({"submission_id": sid, "severity": "ERROR", "issue": error})
        approved_total = record.get("teacher_approval", {}).get("approved_total_score")
        counted_total = approved_total if approved_total is not None else record.get("total_proposed_score")
        if counted_total is not None:
            totals.append(float(counted_total))
        teacher_approved = record.get("teacher_approval", {}).get("status") == "APPROVED"
        for flag in record.get("review_flags", []):
            findings.append({"submission_id": sid, "severity": "INFO" if teacher_approved else "REVIEW",
                             "issue": ("Đã được giáo viên xem xét: " if teacher_approved else "") + flag})
        entry = submission.get("entry_html")
        if not entry:
            findings.append({"submission_id": sid, "severity": "ERROR", "issue": "Chưa chọn file HTML chính."})
        else:
            entry_path = safe_child(workspace_root(settings), entry)
            if not entry_path.exists():
                findings.append({"submission_id": sid, "severity": "ERROR", "issue": "File HTML entry không còn tồn tại."})
            elif sha256_file(entry_path) != record.get("source_sha256"):
                findings.append({"submission_id": sid, "severity": "ERROR", "issue": "Mã nguồn đã thay đổi sau khi chấm."})
        if submission.get("identity", {}).get("identity_status") != "MATCHED_ROSTER":
            findings.append({"submission_id": sid, "severity": "REVIEW", "issue": "Danh tính chưa được xác minh bằng roster."})
        if not submission.get("analysis_file"):
            findings.append({"submission_id": sid, "severity": "ERROR", "issue": "Chưa lưu phân tích tĩnh của bài."})
        if not submission.get("preview_file"):
            findings.append({"submission_id": sid, "severity": "INFO" if teacher_approved else "REVIEW",
                             "issue": "Chưa có preview; giáo viên cần xác nhận trực quan Câu 1."})
        if not teacher_approved:
            findings.append({"submission_id": sid, "severity": "REVIEW", "issue": "Chưa được giáo viên phê duyệt điểm tổng."})
    if rubric.get("approval", {}).get("status") != "APPROVED_WITH_TEACHER_DECISION":
        findings.append({"severity": "BLOCKER", "issue": "Rubric chưa được giáo viên phê duyệt."})
    if graded_count != len(state.get("submissions", [])):
        findings.append({"severity": "ERROR", "issue": f"Đã chấm {graded_count}/{len(state.get('submissions', []))} bài."})

    counts = {"ERROR": 0, "BLOCKER": 0, "REVIEW": 0}
    for item in findings:
        counts[item["severity"]] = counts.get(item["severity"], 0) + 1
    state["review"] = {
        "reviewed_at": now_iso(),
        "graded_count": graded_count,
        "submission_count": len(state.get("submissions", [])),
        "findings": findings,
        "finding_counts": counts,
    }
    state["status"] = "REVIEWED" if not counts["ERROR"] and not counts["BLOCKER"] and not counts["REVIEW"] else "NEEDS_REVIEW"
    save_batch(current, state, settings)
    log_event("review_batch", settings=settings, batch_id=current, graded=graded_count,
              submission_count=len(state.get("submissions", [])), findings=len(findings), status=state["status"])
    return {
        "batch_id": current,
        "batch_status": state["status"],
        "graded_count": graded_count,
        "submission_count": len(state.get("submissions", [])),
        "average_proposed_score": round(sum(totals) / len(totals), 2) if totals else None,
        "finding_counts": counts,
        "findings": findings,
    }


@mcp.tool()
def sg3_teacher_review_list(batch_id: str = "") -> dict[str, Any]:
    """Tạo danh sách việc giáo viên phải duyệt trước khi sử dụng điểm chính thức."""
    settings = load_settings()
    current, state = load_batch(batch_id or None, settings)
    rubric = load_rubric(settings)
    items: list[dict[str, Any]] = []
    if rubric.get("approval", {}).get("status") != "APPROVED_WITH_TEACHER_DECISION":
        items.append({"type": "RUBRIC", "priority": "HIGH", "task": "Chốt tên file, ul/ol, cách cho điểm nội dung thiếu, chính sách rowspan/colspan và bước điểm."})
    for submission in state.get("submissions", []):
        sid = submission["submission_id"]
        if submission.get("status") == "NEEDS_ENTRY_SELECTION":
            items.append({"type": "ENTRY_HTML", "submission_id": sid, "priority": "HIGH", "task": "Chọn file HTML chính trong thư mục có nhiều file HTML.", "candidates": submission.get("html_files", [])})
        if submission.get("identity", {}).get("identity_status") != "MATCHED_ROSTER":
            items.append({"type": "IDENTITY", "submission_id": sid, "priority": "HIGH", "task": "Đối chiếu họ tên/lớp với danh sách chính thức.", "label": submission.get("label")})
        if not submission.get("preview_file"):
            items.append({"type": "VISUAL", "submission_id": sid, "priority": "MEDIUM", "task": "Xem preview và xác nhận tiêu chí trình bày rõ ràng, dễ quan sát."})
        grade_path = _grade_path(current, sid)
        if not grade_path.exists():
            items.append({"type": "GRADE", "submission_id": sid, "priority": "HIGH", "task": "Bài chưa có bản ghi chấm."})
        else:
            record = json.loads(grade_path.read_text(encoding="utf-8"))
            for flag in record.get("review_flags", []):
                items.append({"type": "GRADE_FLAG", "submission_id": sid, "priority": "MEDIUM", "task": flag})
    return {"batch_id": current, "review_items": items, "count": len(items)}


@mcp.tool()
def sg3_export_excel(batch_id: str = "", include_ungraded: bool = True) -> dict[str, Any]:
    """Xuất Excel: KET_QUA đúng 5 cột; CHI_TIET, KIEM_SOAT, THONG_KE phục vụ kiểm duyệt."""
    settings = load_settings()
    current, state = load_batch(batch_id or None, settings)
    rubric = load_rubric(settings)
    root = workspace_root(settings)
    out_dir = batch_path(current, settings)
    main_rows = [["STT", "HỌ TÊN", "LỚP", "NHẬN XÉT", "ĐIỂM ĐẠT ĐƯỢC"]]
    detail_rows = [["Mã bài", "Họ tên", "Lớp", "Mã tiêu chí", "Điểm tối đa", "Điểm đề xuất", "Bằng chứng", "Lý do chấm"]]
    control_rows = [["Mã bài", "Hạng mục", "Mức độ", "Nội dung kiểm soát"]]
    valid_scores: list[float] = []
    by_class: dict[str, list[float]] = {}

    for index, submission in enumerate(state.get("submissions", []), start=1):
        sid = submission["submission_id"]
        grade_path = _grade_path(current, sid)
        if not grade_path.exists():
            if include_ungraded:
                identity = submission.get("identity", {})
                main_rows.append([index, identity.get("student_name", ""), identity.get("class_name", ""), "CHƯA CÓ KẾT QUẢ CHẤM - cần xử lý.", None])
            control_rows.append([sid, "Kết quả chấm", "ERROR", "Chưa có bản ghi chấm."])
            continue
        record = json.loads(grade_path.read_text(encoding="utf-8"))
        comment_parts = [str(record.get("overall_comment", "")).strip()]
        if record.get("strengths"):
            comment_parts.append("Điểm đạt được: " + "; ".join(record["strengths"]))
        if record.get("improvements"):
            comment_parts.append("Cần cải thiện: " + "; ".join(record["improvements"]))
        flags = record.get("review_flags", [])
        teacher_approval = record.get("teacher_approval", {})
        if teacher_approval.get("status") == "APPROVED":
            total = teacher_approval.get("approved_total_score")
            prefix = "[ĐIỂM ĐÃ ĐƯỢC GIÁO VIÊN PHÊ DUYỆT]"
            if flags:
                prefix += " [ĐÃ XEM XÉT CÁC LƯU Ý: " + ", ".join(flags) + "]"
        else:
            total = record.get("total_proposed_score")
            prefix = "[ĐIỂM ĐỀ XUẤT - CHỜ GIÁO VIÊN PHÊ DUYỆT]"
            if flags:
                prefix += " [CẦN RÀ SOÁT: " + ", ".join(flags) + "]"
        main_rows.append([
            index, record.get("student_name", ""), record.get("class_name", ""),
            prefix + " " + " ".join(x for x in comment_parts if x), total,
        ])
        if total is not None:
            valid_scores.append(float(total))
            class_name = str(record.get("class_name", "Chưa xác định"))
            by_class.setdefault(class_name, []).append(float(total))
        for criterion in rubric["criteria"]:
            cid = criterion["id"]
            ev = record.get("evidence", {}).get(cid, [])
            detail_rows.append([
                sid, record.get("student_name", ""), record.get("class_name", ""), cid,
                criterion["points"],
                (record.get("teacher_approval", {}).get("manual_merge_score")
                 if cid == "Q3_TABLE_MERGE" and record.get("teacher_approval", {}).get("manual_merge_score") is not None
                 else record.get("scores", {}).get(cid)),
                " | ".join(str(x) for x in ev), record.get("rationales", {}).get(cid, ""),
            ])
        if record.get("teacher_approval", {}).get("status") == "APPROVED":
            control_rows.append([sid, "Phê duyệt điểm", "APPROVED", f"Duyệt bởi {record['teacher_approval'].get('approved_by', '')}; điểm {record['teacher_approval'].get('approved_total_score')}"])
        elif not flags and record.get("score_complete"):
            control_rows.append([sid, "Trạng thái điểm", "OK", "Đủ dữ liệu kỹ thuật; vẫn cần giáo viên phê duyệt điểm."])
        else:
            for flag in flags or ["INCOMPLETE_SCORE"]:
                control_rows.append([sid, "Rà soát", "REVIEW", flag])

    control_rows.append(["RUBRIC", "Phê duyệt rubric", "OK" if rubric.get("approval", {}).get("status") == "APPROVED_WITH_TEACHER_DECISION" else "BLOCKER", rubric.get("approval", {}).get("status", "UNKNOWN")])
    summary_rows = [
        ["Chỉ số", "Giá trị", "Ghi chú", ""],
        ["Tổng bài quét", len(state.get("submissions", [])), "Không loại bài lỗi khỏi manifest.", ""],
        ["Bài có điểm hoàn chỉnh", len(valid_scores), "Chỉ tính bản chấm có tổng điểm đầy đủ.", ""],
        ["Điểm trung bình", round(sum(valid_scores) / len(valid_scores), 2) if valid_scores else None, "Không tính bài chưa hoàn chỉnh.", ""],
        ["Điểm cao nhất", max(valid_scores) if valid_scores else None, "", ""],
        ["Điểm thấp nhất", min(valid_scores) if valid_scores else None, "", ""],
        ["Trạng thái đợt", state.get("status", "UNKNOWN"), "Điểm AI luôn cần giáo viên phê duyệt.", ""],
    ]
    for class_name, scores in sorted(by_class.items()):
        summary_rows.append([f"Trung bình lớp {class_name}", round(sum(scores) / len(scores), 2), f"Số bài: {len(scores)}", ""])

    output = out_dir / "KET_QUA_CHAM_DIEM.xlsx"
    write_xlsx(output, main_rows, detail_rows, control_rows, summary_rows)
    log_event("export_excel", settings=settings, batch_id=current, output=str(output.relative_to(root)), main_rows=len(main_rows) - 1)
    return {
        "exported": True,
        "file": str(output),
        "main_sheet": "KET_QUA",
        "main_sheet_columns": main_rows[0],
        "main_sheet_column_count": len(main_rows[0]),
        "student_rows": len(main_rows) - 1,
        "sheets": ["KET_QUA", "CHI_TIET", "KIEM_SOAT", "THONG_KE"],
        "warning": "Tất cả điểm trong file là điểm đề xuất; chỉ được dùng làm điểm chính thức sau khi giáo viên kiểm duyệt.",
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
