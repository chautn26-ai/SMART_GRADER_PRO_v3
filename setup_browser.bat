@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Hay chay install_windows.bat truoc.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install "playwright>=1.45,<2"
if errorlevel 1 goto :failed
.venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 goto :failed
echo Da cai Playwright va Chromium. Khoi dong lai Claude Desktop neu dang mo.
pause
exit /b 0
:failed
echo Cai preview that bai. He thong van co the cham theo phan tich ma nguon.
pause
exit /b 1
