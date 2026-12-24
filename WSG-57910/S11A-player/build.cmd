@echo off
setlocal
cd /d "%~dp0"
if not defined MINGW_BIN set "MINGW_BIN=D:\msys64\mingw64\bin"
set "PATH=%MINGW_BIN%;%PATH%"
gcc.exe -O2 -std=c11 -Wall -Wextra -Werror -D_WIN32_WINNT=0x0a00 -DCJSON_NESTING_LIMIT=64 -municode -static -o s11d-player.exe native\http.c native\player.c native\engine.c native\clock.c native\bus.c native\pitch.c native\midi.c native\envelope.c native\cJSON.c -lws2_32 -lshell32 -lavrt -luser32
exit /b %errorlevel%
