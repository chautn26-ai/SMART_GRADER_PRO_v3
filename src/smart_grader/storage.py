from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .core import append_jsonl, now_iso, safe_child


def project_home() -> Path:
    env = os.environ.get("SMART_GRADER_HOME")
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[2]


def settings_path() -> Path:
    return project_home() / "config" / "settings.json"


def load_settings() -> dict[str, Any]:
    path = settings_path()
    if not path.exists():
        raise FileNotFoundError(f"Thiếu file cấu hình: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_settings(settings: dict[str, Any]) -> None:
    atomic_write_json(settings_path(), settings)


def workspace_root(settings: dict[str, Any] | None = None) -> Path:
    settings = settings or load_settings()
    configured = settings.get("workspace_root") or str(project_home())
    root = Path(configured).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"workspace_root không tồn tại hoặc không phải thư mục: {root}")
    return root


def project_path(relative: str | Path, settings: dict[str, Any] | None = None) -> Path:
    return safe_child(workspace_root(settings), relative)


def rubric_path(settings: dict[str, Any] | None = None) -> Path:
    settings = settings or load_settings()
    return project_path(settings["rubric_file"], settings)


def load_rubric(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    return json.loads(rubric_path(settings).read_text(encoding="utf-8"))


def save_rubric(rubric: dict[str, Any], settings: dict[str, Any] | None = None) -> None:
    atomic_write_json(rubric_path(settings), rubric)


def batch_path(batch_id: str, settings: dict[str, Any] | None = None) -> Path:
    if not batch_id or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for ch in batch_id):
        raise ValueError("batch_id không hợp lệ.")
    settings = settings or load_settings()
    return project_path(Path(settings["output_dir"]) / "batches" / batch_id, settings)


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def load_batch(batch_id: str | None = None, settings: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    settings = settings or load_settings()
    current = batch_id or settings.get("active_batch_id")
    if not current:
        raise ValueError("Chưa có đợt chấm. Hãy gọi sg3_scan_submissions trước.")
    path = batch_path(current, settings) / "batch.json"
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy đợt chấm: {current}")
    return current, json.loads(path.read_text(encoding="utf-8"))


def save_batch(batch_id: str, state: dict[str, Any], settings: dict[str, Any] | None = None) -> None:
    atomic_write_json(batch_path(batch_id, settings) / "batch.json", state)


def log_event(event: str, settings: dict[str, Any] | None = None, **details: Any) -> None:
    settings = settings or load_settings()
    root = workspace_root(settings)
    log_rel = settings.get("logs_dir", "05_LOGS")
    path = safe_child(root, Path(log_rel) / "audit.jsonl")
    append_jsonl(path, {"event": event, **details})
