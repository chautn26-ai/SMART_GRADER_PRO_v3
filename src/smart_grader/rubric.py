from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

REQUIRED_DECISIONS = {
    "filename_policy": {"pattern_de1_name", "any_html", "literal_de1_hoten"},
    "list_type_policy": {"ul_only", "ul_or_ol", "ol_only"},
    "list_content_policy": {"proportional_by_items", "all_or_nothing"},
    "table_merge_policy": {"rowspan_only", "rowspan_and_colspan", "manual_review"},
    "q1_scoring_policy": {"holistic_teacher_review", "ai_proposal_with_teacher_review"},
    "q3_content_policy": {"proportional_by_cells", "all_or_nothing"},
    "score_step": {"0.01", "0.25", "0.5", "1.0"},
}


def read_rubric(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def rubric_structure_errors(rubric: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    try:
        total = float(rubric["total_points"])
        criteria = rubric["criteria"]
    except (KeyError, TypeError, ValueError):
        return ["Rubric thiếu total_points hoặc criteria hợp lệ."]
    ids: set[str] = set()
    criterion_total = 0.0
    if not isinstance(criteria, list) or not criteria:
        return ["Rubric phải có ít nhất một criterion."]
    for criterion in criteria:
        cid = str(criterion.get("id", "")).strip()
        if not cid:
            errors.append("Có criterion thiếu id.")
        elif cid in ids:
            errors.append(f"Trùng criterion id: {cid}")
        ids.add(cid)
        try:
            points = float(criterion["points"])
            if points < 0:
                errors.append(f"Điểm tối đa âm ở criterion {cid}.")
            criterion_total += points
        except (KeyError, TypeError, ValueError):
            errors.append(f"Điểm tối đa không hợp lệ ở criterion {cid}.")
        if not criterion.get("evidence_requirements"):
            errors.append(f"Criterion {cid} thiếu yêu cầu bằng chứng.")
    if round(criterion_total, 2) != round(total, 2):
        errors.append(f"Tổng điểm criterion ({criterion_total:.2f}) không bằng total_points ({total:.2f}).")
    if abs(total - 10.0) > 0.001:
        errors.append("Đề K12 L3 dự kiến tổng 10 điểm; cần xác minh nếu rubric không phải 10.")
    source_total = rubric.get("source_integrity", {}).get("original_total_verified")
    if source_total is not None and abs(float(source_total) - total) > 0.001:
        errors.append("Tổng điểm rubric không khớp tổng đã xác minh từ nguồn.")
    return errors


def approve_rubric(rubric: dict[str, Any], approved_by: str, decisions: dict[str, Any]) -> dict[str, Any]:
    if not approved_by.strip():
        raise ValueError("Cần ghi họ tên/người phê duyệt rubric.")
    errors = rubric_structure_errors(rubric)
    if errors:
        raise ValueError("Không thể phê duyệt rubric: " + " | ".join(errors))
    missing = set(REQUIRED_DECISIONS) - set(decisions)
    extra = set(decisions) - set(REQUIRED_DECISIONS) - {"colspan_specification"}
    decision_errors = []
    if missing:
        decision_errors.append("Thiếu quyết định: " + ", ".join(sorted(missing)))
    if extra:
        decision_errors.append("Quyết định không được hỗ trợ: " + ", ".join(sorted(extra)))
    for key, allowed in REQUIRED_DECISIONS.items():
        if key in decisions and str(decisions[key]) not in allowed:
            decision_errors.append(f"Giá trị {key} không hợp lệ: {decisions[key]}")
    if decisions.get("table_merge_policy") == "rowspan_and_colspan":
        spec = str(decisions.get("colspan_specification", "")).strip()
        if len(spec) < 12:
            decision_errors.append("Chọn rowspan_and_colspan phải mô tả vị trí/kết quả colspan cụ thể (tối thiểu 12 ký tự).")
    elif decisions.get("colspan_specification"):
        decision_errors.append("Chỉ khai báo colspan_specification khi chọn rowspan_and_colspan.")
    if decision_errors:
        raise ValueError("Không thể phê duyệt rubric: " + " | ".join(decision_errors))

    rubric["approval"] = {
        "status": "APPROVED_WITH_TEACHER_DECISION",
        "approved_by": approved_by.strip(),
        "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "decisions": decisions,
        "notes": ["Quyết định được ghi nhận bởi giáo viên. Thay đổi rubric sau phê duyệt cần tăng version và duyệt lại."],
    }
    return rubric


def criteria_map(rubric: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(c["id"]): c for c in rubric["criteria"]}


def validate_grade_record(record: dict[str, Any], rubric: dict[str, Any],
                           expected_submission_id: str | None = None) -> list[str]:
    errors: list[str] = []
    criteria = criteria_map(rubric)
    expected_ids = set(criteria)
    scores = record.get("scores")
    evidence = record.get("evidence")
    rationales = record.get("rationales")
    if not isinstance(scores, dict):
        return ["scores phải là JSON object."]
    if not isinstance(evidence, dict):
        return ["evidence phải là JSON object."]
    if not isinstance(rationales, dict):
        return ["rationales phải là JSON object."]
    missing = expected_ids - set(scores)
    extra = set(scores) - expected_ids
    if missing:
        errors.append("Thiếu điểm tiêu chí: " + ", ".join(sorted(missing)))
    if extra:
        errors.append("Có criterion ID không tồn tại: " + ", ".join(sorted(extra)))
    if expected_submission_id and record.get("submission_id") != expected_submission_id:
        errors.append("submission_id trong bản chấm không khớp bài đang xử lý.")
    if not str(record.get("student_name", "")).strip():
        errors.append("Thiếu họ tên học sinh.")
    if not str(record.get("class_name", "")).strip():
        errors.append("Thiếu lớp học sinh.")
    if not str(record.get("overall_comment", "")).strip():
        errors.append("Thiếu nhận xét tổng hợp.")
    if not isinstance(record.get("strengths"), list) or not record.get("strengths"):
        errors.append("Cần có ít nhất một điểm mạnh hoặc ghi rõ chưa xác định được điểm mạnh.")
    if not isinstance(record.get("improvements"), list):
        errors.append("improvements phải là danh sách.")
    if not isinstance(record.get("review_flags", []), list):
        errors.append("review_flags phải là danh sách.")
    source_hash = str(record.get("source_sha256", ""))
    if not source_hash:
        errors.append("Thiếu source_sha256 của HTML entry.")

    approval = rubric.get("approval", {})
    decisions = approval.get("decisions", {})
    manual_merge = decisions.get("table_merge_policy") == "manual_review"
    valid_scores: dict[str, float | None] = {}
    score_step = float(decisions.get("score_step", "0.01"))
    for criterion_id, criterion in criteria.items():
        raw_score = scores.get(criterion_id)
        if criterion_id == "Q3_TABLE_MERGE" and manual_merge and raw_score is None:
            valid_scores[criterion_id] = None
            if not isinstance(evidence.get(criterion_id), list) or not evidence.get(criterion_id):
                errors.append("Tiêu chí Q3_TABLE_MERGE đang chờ giáo viên nhưng vẫn phải có bằng chứng kỹ thuật.")
            if not str(rationales.get(criterion_id, "")).strip():
                errors.append("Tiêu chí Q3_TABLE_MERGE đang chờ giáo viên nhưng vẫn phải ghi rõ lý do chưa chấm.")
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            errors.append(f"Điểm {criterion_id} phải là số." if raw_score is not None else f"Thiếu điểm {criterion_id}.")
            continue
        maximum = float(criterion["points"])
        if score < -1e-8 or score > maximum + 1e-8:
            errors.append(f"Điểm {criterion_id} phải nằm trong khoảng 0 đến {maximum:g}.")
        if score_step > 0 and abs(score / score_step - round(score / score_step)) > 1e-6:
            errors.append(f"Điểm {criterion_id} không theo bước điểm {score_step:g}.")
        valid_scores[criterion_id] = round(score, 2)
        if not isinstance(evidence.get(criterion_id), list) or not evidence.get(criterion_id):
            errors.append(f"Tiêu chí {criterion_id} phải có ít nhất một bằng chứng cụ thể, kể cả khi điểm bằng 0.")
        if not str(rationales.get(criterion_id, "")).strip():
            errors.append(f"Tiêu chí {criterion_id} thiếu lý do giải thích điểm.")

    if approval.get("status") != "APPROVED_WITH_TEACHER_DECISION":
        # Draft scores may be stored for calibration, but they must never be labeled ready.
        pass
    if manual_merge and scores.get("Q3_TABLE_MERGE") is not None:
        errors.append("Chính sách manual_review yêu cầu Q3_TABLE_MERGE để null để giáo viên chấm riêng.")
    if not manual_merge and scores.get("Q3_TABLE_MERGE") is None:
        errors.append("Q3_TABLE_MERGE không được để trống khi không chọn manual_review.")
    return errors


def calculate_total(record: dict[str, Any]) -> tuple[float | None, float, bool]:
    scores = record.get("scores", {})
    values = list(scores.values())
    complete = all(value is not None for value in values)
    partial = round(sum(float(value) for value in values if value is not None), 2)
    return (partial if complete else None, partial, complete)
