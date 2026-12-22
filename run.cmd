@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONDONTWRITEBYTECODE=1"
set "PRB_ROOT=%~dp0"
set "PRB_HOME=%USERPROFILE%\.project-report-builder\runtime"
set "PRB_CPU=%PROCESSOR_ARCHITECTURE%"
if defined PROCESSOR_ARCHITEW6432 set "PRB_CPU=%PROCESSOR_ARCHITEW6432%"
set "PRB_ARCH="
if /i "%PRB_CPU%"=="ARM64" set "PRB_ARCH=win-arm64"
if /i "%PRB_CPU%"=="AMD64" set "PRB_ARCH=win-x64"
set "PRB_CHECK=import ensurepip,sys,venv,ssl;sys.exit(not ((3,11) <= sys.version_info < (3,15)))"
where python.exe >nul 2>nul
if not errorlevel 1 (
  python.exe -I -B -c "%PRB_CHECK%" >nul 2>nul
  if not errorlevel 1 goto system
)
where py.exe >nul 2>nul
if not errorlevel 1 (
  py.exe -3 -I -B -c "%PRB_CHECK%" >nul 2>nul
  if not errorlevel 1 goto launcher
)
if not defined PRB_ARCH (
  echo Automatic Python setup needs Windows x64 or ARM64.
  exit /b 1
)
for /f "usebackq tokens=1-4" %%a in ("%PRB_ROOT%runtimes.lock") do if "%%a"=="python" if "%%b"=="%PRB_ARCH%" (
  set "PRB_HASH=%%c"
  set "PRB_URL=%%d"
)
if not defined PRB_HASH exit /b 1
set "PRB_DIR=%PRB_HOME%\python-%PRB_HASH:~0,12%"
if exist "%PRB_DIR%\python.exe" goto portable
echo Preparing private Python runtime for %PRB_ARCH% ...
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $tmp=Join-Path $env:PRB_HOME ([Guid]::NewGuid().ToString('N')); [IO.Directory]::CreateDirectory($tmp) | Out-Null; try { $archive=Join-Path $tmp 'python.tar.gz'; if($env:PRB_URL -notlike 'https://github.com/astral-sh/python-build-standalone/releases/download/*'){throw 'Bad Python URL'}; $client=New-Object Net.WebClient; try {$client.DownloadFile($env:PRB_URL,$archive)} finally {$client.Dispose()}; $sha=[Security.Cryptography.SHA256]::Create(); $stream=[IO.File]::OpenRead($archive); try {$digest=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')} finally {$stream.Dispose();$sha.Dispose()}; if($digest -ne $env:PRB_HASH){throw 'Python checksum mismatch'}; & (Join-Path $env:SystemRoot 'System32\tar.exe') -xzf $archive -C $tmp; if($LASTEXITCODE -ne 0){throw 'Could not extract Python'}; $src=Join-Path $tmp 'python'; if(!(Test-Path -LiteralPath (Join-Path $src 'python.exe'))){throw 'Python runtime incomplete'}; [IO.Directory]::Move($src,$env:PRB_DIR) } finally { if(([IO.Directory]::GetParent($tmp).FullName -eq [IO.Path]::GetFullPath($env:PRB_HOME)) -and ((Split-Path $tmp -Leaf) -match '^[a-f0-9]{32}$')){Remove-Item -LiteralPath $tmp -Recurse -Force} }"
if errorlevel 1 exit /b 1
:portable
"%PRB_DIR%\python.exe" -B "%PRB_ROOT%runtime.py" %*
exit /b %errorlevel%
:system
python.exe -B "%PRB_ROOT%runtime.py" %*
exit /b %errorlevel%
:launcher
py.exe -3 -B "%PRB_ROOT%runtime.py" %*
exit /b %errorlevel%
