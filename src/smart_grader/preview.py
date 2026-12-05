from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname
from .core import safe_child


def is_safe_preview_url(url: str, workspace_root: Path) -> bool:
    """Allow in-workspace file URLs and inert data/about URLs only.

    Blocks network protocols, file:// references outside the assigned workspace,
    UNC/network shares, and other active/custom schemes.
    """
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    if scheme in {"data", "about", "blob"}:
        return True
    if scheme != "file":
        return False
    if parsed.netloc not in {"", "localhost"}:
        return False
    try:
        local_path = Path(url2pathname(unquote(parsed.path))).resolve()
        local_path.relative_to(workspace_root.resolve())
        return True
    except (OSError, ValueError):
        return False


def capture_static_preview(workspace_root: Path, entry_relative_path: str, output_path: Path,
                           viewport_width: int = 1365, viewport_height: int = 900) -> dict[str, Any]:
    """Capture a static, JS-disabled local preview. External HTTP(S) requests are blocked."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise RuntimeError("Chưa cài Playwright. Chạy setup_browser.bat rồi chạy lại công cụ.") from exc

    entry = safe_child(workspace_root, entry_relative_path)
    if not entry.exists() or entry.suffix.lower() not in {".html", ".htm"}:
        raise ValueError("Không tìm thấy HTML entry hợp lệ để xem trước.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": viewport_width, "height": viewport_height},
            java_script_enabled=False,
            accept_downloads=False,
        )
        page = context.new_page()

        def block_external(route):
            url = route.request.url
            if not is_safe_preview_url(url, workspace_root):
                errors.append(url[:200])
                route.abort()
            else:
                route.continue_()

        page.route("**/*", block_external)
        page.goto(entry.as_uri(), wait_until="load", timeout=15000)
        page.screenshot(path=str(output_path), full_page=True, animations="disabled")
        title = page.title()
        page_size = page.locator("body").evaluate("el => ({width: el.scrollWidth, height: el.scrollHeight})")
        context.close()
        browser.close()
    return {
        "preview_path": str(output_path),
        "title": title,
        "viewport": {"width": viewport_width, "height": viewport_height},
        "document_size": page_size,
        "javascript_enabled": False,
        "external_requests_blocked": True,
        "blocked_external_request_count": len(errors),
        "blocked_external_request_samples": errors[:5],
        "warning": "Preview tĩnh chỉ hỗ trợ đánh giá bố cục; không kiểm thử chức năng JavaScript hoặc nội dung cần mạng.",
    }
