@echo off
chcp 65001 >nul
set PYTHONUTF8=1
pushd "%~dp0..\src"
where py >nul 2>&1
if errorlevel 1 (
  python launcher.py
) else (
  py -3 launcher.py
)
popd
pause
