@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "PROJECT_ROOT=%%~fI"
if not exist "%PROJECT_ROOT%\logs" mkdir "%PROJECT_ROOT%\logs"

if exist "%PROJECT_ROOT%\.venv\Scripts\python.exe" (
    "%PROJECT_ROOT%\.venv\Scripts\python.exe" "%PROJECT_ROOT%\manage.py" daily_maintenance >> "%PROJECT_ROOT%\logs\daily_maintenance.log" 2>&1
) else (
    python "%PROJECT_ROOT%\manage.py" daily_maintenance >> "%PROJECT_ROOT%\logs\daily_maintenance.log" 2>&1
)

exit /b %ERRORLEVEL%
