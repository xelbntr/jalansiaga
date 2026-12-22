@echo off
setlocal EnableExtensions

for %%I in ("%~dp0.") do set "BACKEND_DIR=%%~fI"
for %%I in ("%~dp0..\frontend") do set "FRONTEND_DIR=%%~fI"

if not exist "%FRONTEND_DIR%\package.json" (
    echo [JalanSiaga] Frontend directory not found: "%FRONTEND_DIR%"
    pause
    exit /b 1
)

pushd "%FRONTEND_DIR%"

set "NEED_INSTALL=0"
if not exist "node_modules\.package-lock.json" set "NEED_INSTALL=1"
if "%NEED_INSTALL%"=="0" pwsh -NoProfile -Command "$m=(Get-Item 'node_modules\.package-lock.json').LastWriteTimeUtc; if ((Get-Item 'package.json').LastWriteTimeUtc -gt $m -or ((Test-Path 'package-lock.json') -and (Get-Item 'package-lock.json').LastWriteTimeUtc -gt $m)) { exit 1 }"
if errorlevel 1 set "NEED_INSTALL=1"

if "%NEED_INSTALL%"=="1" (
    echo [JalanSiaga] Installing frontend dependencies...
    call npm install
    if errorlevel 1 (
        if not exist "node_modules" (
            echo [JalanSiaga] Frontend dependency installation failed. Server was not started.
            popd
            pause
            exit /b 1
        )
        echo [JalanSiaga] Warning: npm install failed ^(possibly offline^). Continuing with existing node_modules...
    )
)

echo [JalanSiaga] Building frontend...
call npm run build
if errorlevel 1 (
    echo [JalanSiaga] Frontend build failed. Server was not started.
    popd
    pause
    exit /b 1
)

popd
wt.exe -d "%BACKEND_DIR%" pwsh -NoExit -Command ".\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload"
