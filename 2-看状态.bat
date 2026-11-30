@echo off
chcp 65001 >nul
"C:\ai\py312\python.exe" "%~dp0service.py" status
pause
