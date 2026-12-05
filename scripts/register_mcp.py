from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

project = Path(__file__).resolve().parents[1]
appdata = os.environ.get("APPDATA")
if not appdata:
    raise SystemExit("Không tìm thấy biến môi trường APPDATA. Script này dành cho Windows.")
config_dir = Path(appdata) / "Claude"
config_path = config_dir / "claude_desktop_config.json"
python_exe = project / ".venv" / "Scripts" / "python.exe"
if not python_exe.exists():
    raise SystemExit(f"Không tìm thấy Python môi trường ảo: {python_exe}. Chạy install_windows.bat trước.")

config_dir.mkdir(parents=True, exist_ok=True)
if config_path.exists():
    try:
        data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"File cấu hình Claude hiện tại không phải JSON hợp lệ; không sửa file: {exc}")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = config_path.with_name(f"claude_desktop_config.backup_{stamp}.json")
    shutil.copy2(config_path, backup)
else:
    data = {}

if not isinstance(data, dict):
    raise SystemExit("Cấu hình Claude phải là JSON object; không sửa file.")
servers = data.setdefault("mcpServers", {})
if not isinstance(servers, dict):
    raise SystemExit("Mục mcpServers hiện tại không phải object; không ghi đè cấu hình.")

servers["smart-grader-pro-v3"] = {
    "command": str(python_exe),
    "args": ["-m", "smart_grader.mcp_server"],
    "env": {
        "PYTHONPATH": str(project / "src"),
        "SMART_GRADER_HOME": str(project),
    },
}
config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Đã đăng ký MCP: {config_path}")
if config_path.exists():
    print("Hãy thoát hoàn toàn và mở lại Claude Desktop.")
print("Tên server: smart-grader-pro-v3")
