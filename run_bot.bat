@echo off
rem One bot run.  run_bot.bat all  = Option 1: Easy Apply + collect external jobs to apply manually
rem               run_bot.bat easy = Option 2: Easy Apply jobs only (LinkedIn's Easy Apply filter)
rem Progress: logs\daily_run.log.  State for the control panel: logs\run_status.txt.
cd /d "%~dp0"
if not exist logs mkdir logs
set "JOBBOT_MODE=%~1"
if "%JOBBOT_MODE%"=="" set "JOBBOT_MODE=all"
echo running %JOBBOT_MODE% %DATE% %TIME%> logs\run_status.txt
rem A crashed run can leave the bot's chromedriver running, which locks the driver file for the next run.
powershell -NoProfile -Command "Get-Process chromedriver -EA 0 | ? Path -like '*undetected_chromedriver*' | Stop-Process -Force"
start "" /min "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" serve
powershell -NoProfile -Command "Start-Sleep 10"
venv\Scripts\python.exe runAiBot.py > logs\daily_run.log 2>&1
echo syncing %JOBBOT_MODE% %DATE% %TIME%> logs\run_status.txt
venv\Scripts\python.exe sync_sheet.py > logs\sync.log 2>&1
echo finished %JOBBOT_MODE% %DATE% %TIME%> logs\run_status.txt
