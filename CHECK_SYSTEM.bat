@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Chua co .venv. Hay chay install_windows.bat.
  pause
  exit /b 1
)
echo [1/3] Compile source...
.venv\Scripts\python.exe -m compileall -q src tests
if errorlevel 1 goto :failed
echo [2/3] Run unit tests...
set PYTHONPATH=src
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto :failed
echo [3/3] Verify MCP and project config...
.venv\Scripts\python.exe -c "from smart_grader.storage import load_settings, load_rubric; from smart_grader.rubric import rubric_structure_errors; s=load_settings(); r=load_rubric(s); e=rubric_structure_errors(r); print('Rubric:', r['rubric_id'], 'total=', r['total_points']); print('Errors:', e); raise SystemExit(1 if e else 0)"
if errorlevel 1 goto :failed
echo.
echo SMART GRADER PRO 3.0 - KIEM TRA DAT.
pause
exit /b 0
:failed
echo Co loi trong qua trinh kiem tra. Xem chi tiet o tren.
pause
exit /b 1
