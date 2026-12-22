@echo off
setlocal
if not "%~1"=="" set "SKILL_NONINTERACTIVE=1"
(
  call "%~dp0run.cmd" manage.py install %*
  if errorlevel 1 (
    echo Setup failed. Check the error above.
    if not defined SKILL_NONINTERACTIVE pause
    exit /b 1
  ) else (
    if not defined SKILL_NONINTERACTIVE pause
    exit /b 0
  )
)
