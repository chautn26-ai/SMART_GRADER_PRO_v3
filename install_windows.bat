@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ================================================================
echo SMART GRADER PRO 3.0 - CAI DAT CHO CLAUDE DESKTOP (WINDOWS)
echo ================================================================
where py >nul 2>&1
if errorlevel 1 (
  echo KHONG TIM THAY Python Launcher.
  echo Cai Python 3.11+ tu https://www.python.org/downloads/ va chon Add Python to PATH.
  pause
  exit /b 1
)
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (
  echo SMART GRADER can Python 3.11 tro len.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
if errorlevel 1 (
  echo Khong tao duoc moi truong Python .venv.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto :failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :failed
.venv\Scripts\python.exe -m pip install -e .
if errorlevel 1 goto :failed
.venv\Scripts\python.exe scripts\register_mcp.py
if errorlevel 1 goto :failed
echo.
echo CAI DAT HOAN TAT.
echo 1. Thoat hoan toan Claude Desktop va mo lai.
echo 2. Kiem tra server smart-grader-pro-v3 trong Settings / Developer / Connectors.
echo 3. Chay CHECK_SYSTEM.bat de tu kiem tra.
echo 4. Doc README_VI.md va docs\CHECKLIST_GIAO_VIEN.md truoc dot cham dau tien.
pause
exit /b 0
:failed
echo.
echo CAI DAT THAT BAI. Kiem tra Internet, Python va thong bao loi phia tren.
pause
exit /b 1
