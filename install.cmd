@echo off
setlocal
if not "%~1"=="" set "SKILL_NONINTERACTIVE=1"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "runner=python"
python -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>nul
if errorlevel 1 set "runner=py -3"
(
  %runner% -B "%~dp0manage.py" install %*
  if errorlevel 1 (
    echo Operation failed. Check the message above.
    if not defined SKILL_NONINTERACTIVE pause
    exit /b 1
  ) else (
    if not defined SKILL_NONINTERACTIVE pause
    exit /b 0
  )
)
