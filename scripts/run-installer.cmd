@echo off
setlocal

rem Edit this path to point to your cloned repo's installer script.
set "INSTALLER=C:\Path\To\Your\Repo\scripts\install-wovenbasketwb.ps1"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALLER%"

echo.
pause
