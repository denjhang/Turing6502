@echo off
setlocal
cd /d "%~dp0"
if not exist s11d-player.exe (
    call build.cmd
    if errorlevel 1 (
        pause
        exit /b 1
    )
)
s11d-player.exe --open %*
if errorlevel 1 pause
