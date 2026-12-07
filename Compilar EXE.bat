@echo off
cd /d "%~dp0"
echo Instalando dependencias...
python -m pip install pyinstaller pillow
echo.
echo Gerando o .exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name ConversorDeImagens --icon icone.ico conversor.py
echo.
echo Pronto! O arquivo esta em dist\ConversorDeImagens.exe
pause
