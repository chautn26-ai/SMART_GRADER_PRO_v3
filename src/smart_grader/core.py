from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
IGNORED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".idea", ".vscode"}
TEXT_EXTENSIONS = {".html", ".htm", ".css", ".js", ".mjs", ".txt", ".json", ".csv", ".svg"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
ALLOWED_SUBMISSION_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = value.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", value).strip().casefold()


def normalize_identity(value: str) -> str:
    value = (value or "").replace("Đ", "D").replace("đ", "d")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.casefold()
    value = re.sub(r"\.(html?|htm)$", "", value)
    value = re.sub(r"[^a-z0-9]+", "", value)
    return value


def safe_child(root: Path, relative: str | Path) -> Path:
    """Resolve a path and guarantee it remains under root (including symlinks)."""
    root_resolved = root.resolve()
    raw = Path(relative)
    candidate = raw.resolve() if raw.is_absolute() else (root_resolved / raw).resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise ValueError("Đường dẫn vượt khỏi thư mục workspace được phép.")
    return candidate


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list[Any] = field(default_factory=list)
    line: int = 1
    column: int = 0

    def text(self) -> str:
        parts = []
        for child in self.children:
            parts.append(child if isinstance(child, str) else child.text())
        return " ".join(x for x in parts if x).strip()

    def find_all(self, tag: str | None = None) -> list["Node"]:
        found: list[Node] = []
        for child in self.children:
            if isinstance(child, Node):
                if tag is None or child.tag == tag:
                    found.append(child)
                found.extend(child.find_all(tag))
        return found

    def direct(self, tag: str | None = None) -> list["Node"]:
        return [x for x in self.children if isinstance(x, Node) and (tag is None or x.tag == tag)]


class SafeHTMLTreeParser(HTMLParser):
    """A read-only lightweight tree builder. It never executes markup or scripts."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document")
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        # Approximate the browser's common implicit-close behavior for list/table cells.
        if tag in {"li", "td", "th", "tr", "option"}:
            for index in range(len(self.stack) - 1, 0, -1):
                if self.stack[index].tag == tag:
                    self.stack = self.stack[:index]
                    break
                if self.stack[index].tag in {"ul", "ol", "table", "tbody", "thead", "tfoot", "select"}:
                    break
        line, column = self.getpos()
        node = Node(tag, {k.lower(): (v or "") for k, v in attrs}, line=line, column=column)
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                self.stack = self.stack[:index]
                return

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.stack[-1].children.append(data.strip())


def parse_html(source: str) -> Node:
    parser = SafeHTMLTreeParser()
    parser.feed(source)
    parser.close()
    return parser.root


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text_file(path: Path, max_bytes: int = 1_000_000) -> dict[str, Any]:
    path = path.resolve()
    if not path.exists() or not path.is_file():
        return {"path": str(path), "error": "Tệp không tồn tại hoặc không phải tệp thường."}
    size = path.stat().st_size
    if size > max_bytes:
        return {"path": str(path), "size": size, "error": f"Tệp vượt giới hạn {max_bytes} byte."}
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1258"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            text = None
    if text is None:
        text = raw.decode("utf-8", errors="replace")
    return {"path": str(path), "size": size, "text": text, "sha256": hashlib.sha256(raw).hexdigest()}


def load_docx_text(path: Path) -> str:
    try:
        from docx import Document
    except Exception as exc:
        raise RuntimeError("Chưa có python-docx. Hãy chạy install_windows.bat.") from exc
    document = Document(str(path))
    sections: list[str] = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            sections.append(paragraph.text.strip())
    for table_index, table in enumerate(document.tables, start=1):
        sections.append(f"[BẢNG {table_index}]")
        for row in table.rows:
            sections.append(" | ".join(cell.text.replace("\n", " / ").strip() for cell in row.cells))
    return "\n".join(sections)


def list_candidate_submissions(root: Path) -> list[dict[str, Any]]:
    """Detect mixed submissions: standalone HTML files and one folder = one submission."""
    root = root.resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Thư mục bài làm không tồn tại: {root}")
    candidates: list[dict[str, Any]] = []
    for item in sorted(root.iterdir(), key=lambda x: x.name.casefold()):
        if item.is_symlink():
            continue
        if item.is_file() and item.suffix.lower() in {".html", ".htm"}:
            candidates.append({
                "folder": None,
                "submission_root": ".",
                "entry_html": item.relative_to(root).as_posix(),
                "html_files": [item.relative_to(root).as_posix()],
                "label": item.stem,
                "kind": "single_file",
                "status": "PENDING",
            })
        elif item.is_dir() and item.name not in IGNORED_DIRS and not item.name.startswith("."):
            html_files: list[str] = []
            for current, dirs, files in os.walk(item, followlinks=False):
                dirs[:] = [d for d in dirs if d not in IGNORED_DIRS and not d.startswith(".")]
                current_path = Path(current)
                for name in files:
                    p = current_path / name
                    if p.is_symlink() or p.suffix.lower() not in {".html", ".htm"}:
                        continue
                    try:
                        p.resolve().relative_to(root)
                    except ValueError:
                        continue
                    html_files.append(p.relative_to(root).as_posix())
            html_files.sort(key=str.casefold)
            if not html_files:
                continue
            preferred = [p for p in html_files if Path(p).name.casefold() == "index.html"]
            preferred += [p for p in html_files if Path(p).name.casefold().startswith("de1_") and p not in preferred]
            if preferred:
                entry = preferred[0]
            elif len(html_files) == 1:
                entry = html_files[0]
            else:
                entry = None
            candidates.append({
                "folder": item.name,
                "submission_root": item.relative_to(root).as_posix(),
                "entry_html": entry,
                "html_files": html_files,
                "label": item.name,
                "kind": "project_folder",
                "ambiguous_entry": entry is None,
                "status": "NEEDS_ENTRY_SELECTION" if entry is None else "PENDING",
            })
    for index, candidate in enumerate(candidates, start=1):
        candidate["submission_id"] = f"S{index:04d}"
    return candidates


def load_roster(path: Path | None) -> list[dict[str, str]]:
    if path is None or not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"student_id", "ho_ten", "lop"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("Roster CSV phải có các cột student_id, ho_ten, lop, aliases.")
        result = []
        for row in reader:
            name = (row.get("ho_ten") or "").strip()
            class_name = (row.get("lop") or "").strip()
            student_id = (row.get("student_id") or "").strip()
            if not name and not class_name and not student_id:
                continue
            aliases = [x.strip() for x in (row.get("aliases") or "").split(";") if x.strip()]
            aliases.extend([name, student_id])
            result.append({"student_id": student_id, "ho_ten": name, "lop": class_name, "aliases": aliases})
    return result


def match_roster(label: str, roster: list[dict[str, str]]) -> dict[str, str]:
    key = normalize_identity(Path(label).name)
    if not key:
        return {"student_name": "", "class_name": "", "student_id": "", "identity_status": "NEEDS_ROSTER_MATCH"}
    matches = []
    for row in roster:
        alias_keys = {normalize_identity(alias) for alias in row.get("aliases", []) if alias}
        if key in alias_keys:
            matches.append(row)
    if len(matches) == 1:
        row = matches[0]
        return {"student_name": row["ho_ten"], "class_name": row["lop"], "student_id": row["student_id"], "identity_status": "MATCHED_ROSTER"}
    return {
        "student_name": "", "class_name": "", "student_id": "",
        "identity_status": "AMBIGUOUS_ROSTER_MATCH" if len(matches) > 1 else "NEEDS_ROSTER_MATCH",
    }


def _resolve_local_reference(html_path: Path, value: str, workspace_root: Path) -> dict[str, Any]:
    ref = unquote(value.split("?", 1)[0].split("#", 1)[0])
    if not ref or re.match(r"^(?:[a-z][a-z0-9+.-]*:|//|#|data:)", ref, re.I):
        return {"reference": value, "local": False, "reason": "external_or_inline"}
    target = (html_path.parent / ref).resolve()
    try:
        target.relative_to(workspace_root.resolve())
        inside = True
    except ValueError:
        inside = False
    return {"reference": value, "local": True, "resolved": str(target), "inside_workspace": inside,
            "exists": bool(inside and target.exists() and target.is_file())}


def _node_location(node: Node, text: str) -> str:
    excerpt = re.sub(r"\s+", " ", node.text()).strip()
    return f"dòng {node.line}, thẻ <{node.tag}>" + (f": {excerpt[:120]}" if excerpt else "")


def analyze_html(html_path: Path, workspace_root: Path, max_bytes: int = 1_000_000) -> dict[str, Any]:
    source = read_text_file(html_path, max_bytes)
    if "text" not in source:
        return {"error": source.get("error", "Không đọc được tệp HTML."), "file": str(html_path)}
    raw_html = source["text"]
    tree = parse_html(raw_html)
    nodes = tree.find_all()
    tag_counts: dict[str, int] = {}
    for node in nodes:
        tag_counts[node.tag] = tag_counts.get(node.tag, 0) + 1

    title_nodes = tree.find_all("title")
    title = title_nodes[0].text() if title_nodes else ""
    html_nodes, head_nodes, body_nodes = tree.find_all("html"), tree.find_all("head"), tree.find_all("body")
    doctype_present = bool(re.search(r"<!doctype\s+html\s*>", raw_html, re.I))

    list_details = []
    for node in tree.find_all():
        if node.tag in {"ul", "ol"}:
            direct_items = node.direct("li")
            all_items = node.find_all("li")
            list_details.append({
                "tag": node.tag,
                "line": node.line,
                "direct_li_count": len(direct_items),
                "items": [item.text() for item in all_items],
                "item_lines": [item.line for item in all_items],
            })

    table_details = []
    style_texts = [node.text() for node in tree.find_all("style")]
    for link in tree.find_all("link"):
        href = link.attrs.get("href", "")
        if href.lower().split("?", 1)[0].endswith(".css"):
            reference = _resolve_local_reference(html_path, href, workspace_root)
            if reference.get("local") and reference.get("inside_workspace") and reference.get("exists"):
                css_file = Path(reference["resolved"])
                css_read = read_text_file(css_file, max_bytes)
                if "text" in css_read:
                    style_texts.append(css_read["text"])
    for table in tree.find_all("table"):
        rows = []
        for row in table.find_all("tr"):
            cells = []
            for cell in row.direct():
                if cell.tag not in {"td", "th"}:
                    continue
                rowspan = cell.attrs.get("rowspan", "1")
                colspan = cell.attrs.get("colspan", "1")
                try:
                    rowspan_int = int(rowspan)
                except (TypeError, ValueError):
                    rowspan_int = -1
                try:
                    colspan_int = int(colspan)
                except (TypeError, ValueError):
                    colspan_int = -1
                cells.append({
                    "tag": cell.tag, "text": cell.text(), "line": cell.line,
                    "rowspan": rowspan, "rowspan_int": rowspan_int,
                    "colspan": colspan, "colspan_int": colspan_int,
                })
            if cells:
                rows.append(cells)
        occupied_until: dict[int, int] = {}
        effective_widths: list[int] = []
        for row_index, row_cells in enumerate(rows):
            column_index = 0
            for cell in row_cells:
                while occupied_until.get(column_index, -1) >= row_index:
                    column_index += 1
                colspan_value = cell["colspan_int"] if cell["colspan_int"] > 0 else 1
                rowspan_value = cell["rowspan_int"] if cell["rowspan_int"] > 0 else 1
                for column in range(column_index, column_index + colspan_value):
                    occupied_until[column] = max(occupied_until.get(column, -1), row_index + rowspan_value - 1)
                column_index += colspan_value
            active_cols = [column for column, last_row in occupied_until.items() if last_row >= row_index]
            effective_widths.append(max([column_index] + [column + 1 for column in active_cols], default=column_index))
        table_details.append({
            "line": table.line,
            "rows": rows,
            "row_count": len(rows),
            "effective_column_counts": effective_widths,
            "border_attribute": table.attrs.get("border"),
            "style_attribute": table.attrs.get("style", ""),
        })

    css_all = "\n".join(style_texts)
    css_has_border = bool(re.search(r"\bborder(?:-(?:top|right|bottom|left|collapse|width|style|color))?\s*:\s*[^;{}]+", css_all, re.I))
    inline_border = any("border" in (n.attrs.get("style", "").lower()) for n in tree.find_all() if n.tag in {"table", "th", "td"})
    attr_border = any(t.get("border_attribute") not in {None, "", "0"} for t in table_details)
    has_border = css_has_border or inline_border or attr_border

    expected_list = ["Mở máy tính", "Đăng nhập tài khoản", "Mở phần mềm soạn thảo"]
    normalized_items = [normalize_text(item) for lst in list_details for item in lst["items"]]
    expected_list_presence = {item: normalize_text(item) in normalized_items for item in expected_list}
    all_expected_items_in_one_list = any(
        all(normalize_text(expected) in [normalize_text(actual) for actual in list_item["items"]] for expected in expected_list)
        for list_item in list_details
    )
    expected_headers = ["Buổi học", "Nội dung", "Thời lượng"]
    table_checks = []
    for table in table_details:
        cell_texts = [normalize_text(cell["text"]) for row in table["rows"] for cell in row]
        first_row_texts = [normalize_text(cell["text"]) for cell in table["rows"][0]] if table["rows"] else []
        rowspans = [cell for row in table["rows"] for cell in row if cell["rowspan_int"] > 1]
        colspans = [cell for row in table["rows"] for cell in row if cell["colspan_int"] > 1]
        headers = {h: normalize_text(h) in first_row_texts for h in expected_headers}
        buoi1_rowspan_correct = any(
            normalize_text(cell["text"]) == normalize_text("Buổi 1") and cell["rowspan_int"] == 2
            for row in table["rows"] for cell in row
        )
        three_columns = bool(table["effective_column_counts"]) and all(width == 3 for width in table["effective_column_counts"])
        table_checks.append({"headers": headers, "all_headers_present": all(headers.values()),
                             "rowspans": rowspans, "colspans": colspans,
                             "buoi1_rowspan_correct": buoi1_rowspan_correct,
                             "three_columns_each_row": three_columns, "has_border": has_border})

    local_resources = []
    for node in nodes:
        reference_value = None
        if node.tag in {"link", "script"}:
            reference_value = node.attrs.get("href") if node.tag == "link" else node.attrs.get("src")
        elif node.tag in {"img", "source"}:
            reference_value = node.attrs.get("src")
        if reference_value:
            local_resources.append(_resolve_local_reference(html_path, reference_value, workspace_root))

    expected_table_data = [
        ["Buổi 1", "Khởi động máy", "15 phút"],
        ["Buổi 1", "Thực hành HTML", "30 phút"],
        ["Buổi 2", "Ôn tập", "45 phút"],
    ]
    table_content_matches = []
    for table in table_details:
        data_rows = []
        for row in table["rows"]:
            data_rows.append([normalize_text(cell["text"]) for cell in row])
        flat = [item for row in data_rows for item in row]
        table_content_matches.append({
            "all_expected_text_present": all(normalize_text(x) in flat for r in expected_table_data for x in r),
            "expected_cell_presence": {x: normalize_text(x) in flat for r in expected_table_data for x in r},
            "row_cell_texts": data_rows,
        })

    filename_pattern = bool(re.fullmatch(r"de1_.+\.html?", html_path.name, re.I))
    findings = {
        "html_structure": bool(html_nodes and head_nodes and body_nodes),
        "doctype_html": doctype_present,
        "title_exact": normalize_text(title) == normalize_text("Bài kiểm tra thực hành – Đề 1"),
        "filename_pattern_de1_name": filename_pattern,
        "list_found": bool(list_details),
        "list_type_tags": sorted({x["tag"] for x in list_details}),
        "list_items_expected": expected_list_presence,
        "all_expected_items_in_one_list": all_expected_items_in_one_list,
        "table_found": bool(table_details),
        "table_headers_present": any(x["all_headers_present"] for x in table_checks),
        "table_has_three_columns_each_row": any(x["three_columns_each_row"] for x in table_checks),
        "table_has_rowspan": any(x["rowspans"] for x in table_checks),
        "buoi1_rowspan_correct": any(x["buoi1_rowspan_correct"] for x in table_checks),
        "table_has_colspan": any(x["colspans"] for x in table_checks),
        "table_has_border": has_border,
        "expected_table_content_present": any(x["all_expected_text_present"] for x in table_content_matches),
    }
    warnings = [
        "Phân tích tĩnh không chạy JavaScript và không chứng minh chức năng động hoạt động.",
        "Đánh giá bố cục/thẩm mỹ phải xem ảnh preview hoặc do giáo viên xác nhận trực quan.",
    ]
    if not doctype_present:
        warnings.append("Không tìm thấy DOCTYPE html; cần xem xét khi đánh giá cấu trúc tài liệu.")
    if any(not r.get("inside_workspace", True) for r in local_resources):
        warnings.append("Có tài nguyên tham chiếu vượt ra ngoài workspace; hệ thống không mở tài nguyên đó.")
    if any(r.get("local") and not r.get("exists") for r in local_resources):
        warnings.append("Có ít nhất một tài nguyên cục bộ không tồn tại hoặc không đọc được.")

    return {
        "file": html_path.resolve().relative_to(workspace_root.resolve()).as_posix(),
        "sha256": source["sha256"],
        "size": source["size"],
        "title": title,
        "tag_counts": tag_counts,
        "findings": findings,
        "lists": list_details,
        "tables": table_details,
        "table_checks": table_checks,
        "table_content_checks": table_content_matches,
        "local_resources": local_resources,
        "source_evidence": {
            "html_nodes": [_node_location(x, raw_html) for x in html_nodes[:2]],
            "title_nodes": [_node_location(x, raw_html) for x in title_nodes[:2]],
            "list_nodes": [_node_location(x, raw_html) for x in tree.find_all() if x.tag in {"ul", "ol"}],
            "table_nodes": [_node_location(x, raw_html) for x in tree.find_all("table")],
        },
        "warnings": warnings,
        "raw_html_excerpt": raw_html[:16000],
    }


def extract_submission_files(workspace_root: Path, submission_root_rel: str, entry_rel: str,
                             max_files: int = 100, max_bytes: int = 1_000_000, recursive: bool = False) -> list[dict[str, Any]]:
    submission_root = safe_child(workspace_root, submission_root_rel)
    entry = safe_child(workspace_root, entry_rel)
    if not entry.exists() or entry.suffix.lower() not in {".html", ".htm"}:
        raise ValueError("File HTML chính không tồn tại hoặc sai định dạng.")
    try:
        entry.relative_to(submission_root)
    except ValueError as exc:
        raise ValueError("File HTML chính không nằm trong thư mục bài làm đã khai báo.") from exc
    collected: list[dict[str, Any]] = []
    if recursive:
        candidates = []
        for current, dirs, files in os.walk(submission_root, followlinks=False):
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRS and not d.startswith(".")]
            for filename in files:
                p = Path(current) / filename
                if p.is_symlink() or p.suffix.lower() not in ALLOWED_SUBMISSION_EXTENSIONS:
                    continue
                candidates.append(p)
    else:
        candidates = [entry]
        # A standalone HTML may use sibling CSS/JS/assets. Collect only same-level siblings.
        candidates.extend(p for p in entry.parent.iterdir() if p.is_file() and p != entry and p.suffix.lower() in (TEXT_EXTENSIONS | IMAGE_EXTENSIONS) and p.suffix.lower() not in {".html", ".htm"})
    unique = sorted({p.resolve() for p in candidates}, key=lambda p: p.as_posix().casefold())
    if entry.resolve() not in unique:
        unique.insert(0, entry.resolve())
    for path in unique[:max_files]:
        try:
            path.relative_to(workspace_root.resolve())
        except ValueError:
            continue
        extension = path.suffix.lower()
        item: dict[str, Any] = {
            "relative_path": path.relative_to(workspace_root.resolve()).as_posix(),
            "size": path.stat().st_size,
            "extension": extension,
        }
        if extension in TEXT_EXTENSIONS:
            read = read_text_file(path, max_bytes)
            if "text" in read:
                item.update({"content": read["text"], "sha256": read["sha256"]})
            else:
                item["read_error"] = read.get("error")
        else:
            item["sha256"] = sha256_file(path)
            item["note"] = "Tài nguyên nhị phân: chỉ ghi nhận metadata/hash, không thực thi."
        collected.append(item)
    return collected


def append_jsonl(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"time": now_iso(), **event}, ensure_ascii=False) + "\n")
