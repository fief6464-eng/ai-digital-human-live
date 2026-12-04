@echo off
cd /d "%~dp0"
set OBS_EXE=
for %%P in (
  "C:\Program Files\obs-studio\bin\64bit\obs64.exe"
  "D:\Program Files\obs-studio\bin\64bit\obs64.exe"
  "E:\Program Files\obs-studio\bin\64bit\obs64.exe"
  "F:\Program Files\obs-studio\bin\64bit\obs64.exe"
  "G:\Program Files\obs-studio\bin\64bit\obs64.exe"
) do (
  if exist %%P set OBS_EXE=%%~P
)
if "%OBS_EXE%"=="" (
  echo 未找到 obs64.exe，请先手动打开 OBS Studio 后再运行 setup_obs_stage.py
  pause
  exit /b 1
)
for %%F in ("%OBS_EXE%") do set OBS_DIR=%%~dpF
start "" /d "%OBS_DIR%" "%OBS_EXE%" --disable-shutdown-check
timeout /t 8 /nobreak >nul
"%~dp0.venv\Scripts\python.exe" "%~dp0setup_obs_stage.py"
start "" http://127.0.0.1:8010/live_stage.html
pause
