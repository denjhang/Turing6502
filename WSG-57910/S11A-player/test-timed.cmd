@echo off
setlocal
cd /d "%~dp0"
if not defined MINGW_BIN set "MINGW_BIN=D:\msys64\mingw64\bin"
set "PATH=%MINGW_BIN%;%PATH%"
set "testexe=%TEMP%\s11d-timed-%RANDOM%-%RANDOM%.exe"
gcc.exe -O2 -std=c11 -Wall -Wextra -Werror -D_WIN32_WINNT=0x0a00 -municode -static -o "%testexe%" native\test_timed.c native\engine.c native\midi.c native\envelope.c native\clock.c native\pitch.c native\cJSON.c -lavrt -luser32
if errorlevel 1 exit /b 1
"%testexe%" %*
exit /b %errorlevel%
