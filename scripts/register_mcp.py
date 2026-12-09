from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from pathlib import Path

SERVER_NAME = "smart-grader-pro-v3"

project = Path(__file__).resolve().parents[1]
python_exe = project / ".venv" / "Scripts" / "python.exe"
if not python_exe.exists():
    raise SystemExit(f"Không tìm thấy Python môi trường ảo: {python_exe}. Chạy install_windows.bat trước.")


def candidate_config_dirs() -> list[Path]:
    """Các thư mục có thể chứa claude_desktop_config.json.

    - Bản cài thông thường: %APPDATA%\\Claude
    - Bản cài từ Microsoft Store (MSIX): %LOCALAPPDATA%\\Packages\\<Claude...>\\LocalCache\\Roaming\\Claude
    Windows chuyển hướng ghi vào %APPDATA% của ứng dụng Store, nên Claude Store đọc thư mục thứ hai.
    """
    dirs: list[Path] = []
    appdata = os.environ.get("APPDATA")
    localappdata = os.environ.get("LOCALAPPDATA")

    # Thư mục MSIX: chỉ dùng khi gói Claude thực sự được cài.
    if localappdata:
        packages = Path(localappdata) / "Packages"
        if packages.is_dir():
            for pkg in sorted(packages.glob("*Claude*")):
                roaming = pkg / "LocalCache" / "Roaming"
                if roaming.is_dir():
                    dirs.append(roaming / "Claude")

    # Thư mục chuẩn: luôn thử, vì bản cài thường đọc ở đây.
    if appdata:
        dirs.append(Path(appdata) / "Claude")

    unique: list[Path] = []
    seen: set[str] = set()
    for d in dirs:
        key = str(d).lower()
        if key not in seen:
            seen.add(key)
            unique.append(d)
    return unique


def server_entry() -> dict:
    return {
        "command": str(python_exe),
        "args": ["-m", "smart_grader.mcp_server"],
        "env": {
            "PYTHONPATH": str(project / "src"),
            "SMART_GRADER_HOME": str(project),
        },
    }


def register(config_dir: Path) -> tuple[bool, str]:
    """Ghi mục MCP vào một thư mục cấu hình. Trả về (thành công, thông báo)."""
    config_path = config_dir / "claude_desktop_config.json"
    try:
        config_dir.mkdir(parents=True, exist_ok=True)
        if config_path.exists():
            try:
                data = json.loads(config_path.read_text(encoding="utf-8-sig"))
            except json.JSONDecodeError as exc:
                return False, f"{config_path}: không phải JSON hợp lệ, bỏ qua và không sửa ({exc})"
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = config_path.with_name(f"claude_desktop_config.backup_{stamp}.json")
            shutil.copy2(config_path, backup)
        else:
            data = {}
        if not isinstance(data, dict):
            return False, f"{config_path}: nội dung phải là JSON object, bỏ qua và không sửa"
        servers = data.setdefault("mcpServers", {})
        if not isinstance(servers, dict):
            return False, f"{config_path}: mục mcpServers không phải object, bỏ qua và không ghi đè"
        servers[SERVER_NAME] = server_entry()
        config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return True, str(config_path)
    except OSError as exc:
        return False, f"{config_path}: không ghi được ({exc})"


candidates = candidate_config_dirs()
if not candidates:
    raise SystemExit("Không tìm thấy biến môi trường APPDATA/LOCALAPPDATA. Script này dành cho Windows.")

print(f"Đăng ký MCP '{SERVER_NAME}' vào {len(candidates)} thư mục cấu hình có thể có:")
ok: list[str] = []
for directory in candidates:
    success, message = register(directory)
    print(("  [OK]   " if success else "  [BỎ QUA] ") + message)
    if success:
        ok.append(message)

if not ok:
    raise SystemExit("Không ghi được vào thư mục cấu hình nào. Xem thông báo ở trên.")

print()
print("Hãy thoát hoàn toàn Claude Desktop (chuột phải biểu tượng ở khay hệ thống -> Quit) rồi mở lại.")
print("Sau đó vào Settings -> Desktop app -> Extensions để xem mục Local MCP servers.")
print(f"Tên server: {SERVER_NAME}")
