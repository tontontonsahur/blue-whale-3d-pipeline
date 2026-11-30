@echo off
chcp 65001 >nul
cd /d "%~dp0"
set /p IMG=把参考图拖进这个窗口后回车: 
set IMG=%IMG:"=%
set /p NAME=角色英文名（如 whale）: 
set /p STEPS=步数（直接回车=24）: 
if "%STEPS%"=="" set STEPS=24
echo.
echo === 开始生成 %NAME% ===
"C:\ai\py312\python.exe" "%~dp0service.py" gen --image "%IMG%" --name "%NAME%" --steps %STEPS%
echo.
echo === 完成，已释放内存和显存 ===
pause
