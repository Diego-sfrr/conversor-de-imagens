@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw "%~dp0conversor.py" %*) || (start "" python "%~dp0conversor.py" %*)
