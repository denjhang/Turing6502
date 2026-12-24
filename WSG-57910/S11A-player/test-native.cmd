@echo off
setlocal
cd /d "%~dp0"
if not defined MINGW_BIN set "MINGW_BIN=D:\msys64\mingw64\bin"
set "PATH=%MINGW_BIN%;%PATH%"
set "testexe=%TEMP%\s11d-driver-test-%RANDOM%-%RANDOM%.exe"
gcc.exe -O2 -std=c11 -Wall -Wextra -Werror -D_WIN32_WINNT=0x0a00 -static -o "%testexe%" native\test_driver.c native\clock.c native\pitch.c native\cJSON.c -lavrt -luser32
if errorlevel 1 exit /b 1
"%testexe%"
if errorlevel 1 exit /b 1
gcc.exe -O2 -std=c11 -Wall -Wextra -Werror -municode -static -o "%testexe%" native\test_levels.c native\midi.c native\cJSON.c
if errorlevel 1 exit /b 1
"%testexe%"
exit /b %errorlevel%
