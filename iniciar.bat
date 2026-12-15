@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py iniciar.py --reiniciar) else (python iniciar.py --reiniciar)
pause
