@echo off
rem Stop a running job bot: its python process, its chromedriver and its Chrome window.
rem Your own Chrome is untouched (only the bot's profile is closed).
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name like 'python%%'\" | ? { $_.CommandLine -like '*runAiBot*' } | %% { Stop-Process -Id $_.ProcessId -Force }; Get-Process chromedriver* -EA 0 | ? Path -like '*undetected_chromedriver*' | Stop-Process -Force; Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | ? { $_.CommandLine -like '*auto-job-apply-profile*' } | %% { Stop-Process -Id $_.ProcessId -Force -EA 0 }"
echo Job bot stopped.
timeout /t 3 >nul
