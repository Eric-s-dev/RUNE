@echo off
setlocal DisableDelayedExpansion
if not defined RUNE_ACTION exit /b 2
set "RUNE_PY="
rem Only directly installed runtimes. Avoid Store aliases and automatic installs.
rem Quote each directory separately. Never CALL a line containing PATH data.
set "RUNE_PATH=%PATH:"=%"
for %%D in ("%RUNE_PATH:;=" "%") do if not "%%~D"=="" (
    for %%P in (python.exe python3.exe) do (
        set "CANDIDATE=%%~fD\%%P"
        call :probe
        if defined RUNE_PY goto run
    )
)
for /d %%D in ("%LOCALAPPDATA%\Python\pythoncore-*" "%LOCALAPPDATA%\Programs\Python\Python*" "%ProgramFiles%\Python*" "%ProgramFiles(x86)%\Python*") do (
    set "CANDIDATE=%%~fD\python.exe"
    call :probe
)
if defined RUNE_PY goto run
set "RUNE_APP=%~dp0."
echo Install Python 3.9+ with SQLite from https://www.python.org/downloads/windows/
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$s=[IO.File]::ReadAllText([IO.Path]::Combine($env:RUNE_APP,'python-required.txt'),[Text.Encoding]::UTF8); if ([Console]::IsOutputRedirected) { $b=[Text.Encoding]::UTF8.GetBytes($s); [Console]::OpenStandardOutput().Write($b,0,$b.Length) } else { [Console]::OutputEncoding=[Text.Encoding]::Unicode; [Console]::Write($s) }"
pause
exit /b 2

:probe
if defined RUNE_PY exit /b
if not defined CANDIDATE exit /b
if not exist "%CANDIDATE%" exit /b
for %%F in ("%CANDIDATE%") do if not exist "%%~dpFpython3*.dll" exit /b
"%CANDIDATE%" -I -S -B -c "import sys,sqlite3; sys.exit(sys.version_info < (3,9))" >nul 2>&1
if not errorlevel 1 set "RUNE_PY=%CANDIDATE%"
exit /b

:run
"%RUNE_PY%" -I -S -B "%~dp0..\run.py" %RUNE_ACTION%
set "RUNE_RESULT=%errorlevel%"
if not "%RUNE_RESULT%"=="130" pause
exit /b %RUNE_RESULT%
