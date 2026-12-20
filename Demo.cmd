@echo off
setlocal DisableDelayedExpansion
if not exist "%~dp0app\launch.cmd"
exit /b %errorlevel%

:missing
echo Extract the entire folder first.
rem Unicode code points keep this file readable on every cmd code page.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$s=-join [char[]](35831,20808,35299,21387,25972,20010,25991,20214,22841,12290,13,10,47676,51200,32,51204,52404,32,54260,45908,51032,32,50517,52629,51012,32,54400,50612,32,51452,49464,50836,46,13,10); if ([Console]::IsOutputRedirected) { $b=[Text.Encoding]::UTF8.GetBytes($s); [Console]::OpenStandardOutput().Write($b,0,$b.Length) } else { Write-Host $s }"
pause
exit /b 2 goto missing
if not exist "%~dp0run.py" goto missing
set "RUNE_ACTION=demo --open-browser"
"%~dp0app\launch.cmd"
exit /b %errorlevel%

:missing
echo Extract the entire folder first.
rem Unicode code points keep this file readable on every cmd code page.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$s=-join [char[]](35831,20808,35299,21387,25972,20010,25991,20214,22841,12290,13,10,47676,51200,32,51204,52404,32,54260,45908,51032,32,50517,52629,51012,32,54400,50612,32,51452,49464,50836,46,13,10); if ([Console]::IsOutputRedirected) { $b=[Text.Encoding]::UTF8.GetBytes($s); [Console]::OpenStandardOutput().Write($b,0,$b.Length) } else { Write-Host $s }"
pause
exit /b 2
