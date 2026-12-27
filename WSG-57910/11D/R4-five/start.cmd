@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || exit /b 1
if not defined WSG_MIDI_ROOT if exist "..\..\..\docs\本地MIDI曲库.md" (
    for /f "usebackq tokens=1,* delims=:" %%A in ("..\..\..\docs\本地MIDI曲库.md") do (
        if not defined WSG_MIDI_ROOT if not "%%B"=="" if exist "%%A:%%B\." set "WSG_MIDI_ROOT=%%A:%%B"
    )
)
if not exist "player-local\R4-player\start-isolated.cmd" (
    echo Run python -B prepare_player.py before starting R4.
    exit /b 1
)
if /i "%~1"=="--check" (
    if not defined WSG_MIDI_ROOT exit /b 2
    if not exist "%WSG_MIDI_ROOT%\." exit /b 3
    echo R4 player and MIDI folder found.
    exit /b 0
)
call "player-local\R4-player\start-isolated.cmd"
