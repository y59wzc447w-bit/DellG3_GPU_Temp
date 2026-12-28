@echo off
setlocal
cd /d "%~dp0"

py -3.12 -m pip install --upgrade pip
if errorlevel 1 goto failed
py -3.12 -m pip install -r requirements.txt
if errorlevel 1 goto failed
py -3.12 -m py_compile app.py
if errorlevel 1 goto failed
py -3.12 -m PyInstaller --clean --noconfirm --onefile --windowed --name DellG3_GPU_Temp app.py
if errorlevel 1 goto failed

echo.
echo EXE is ready: dist\DellG3_GPU_Temp.exe
pause
exit /b 0

:failed
echo.
echo Build failed. Install Python 3.12 and check the error above.
pause
exit /b 1
