@echo off
setlocal
cd /d "%~dp0"
set "PYW=%~dp0runtime\python\pythonw.exe"
if exist "%PYW%" goto run
echo ==================================================
echo   Game Arabizer - first-time setup (one time only)
echo   Downloading required components (~30 MB)...
echo ==================================================
if not exist runtime mkdir runtime
set "URL=https://github.com/astral-sh/python-build-standalone/releases/download/20261026/cpython-3.12.16+20261026-x86_64-pc-windows-msvc-install_only.tar.gz"
curl.exe -L --fail --retry 3 -o runtime\py.tar.gz "%URL%"
if errorlevel 1 powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -Uri '%URL%' -OutFile 'runtime\py.tar.gz'"
tar -xzf runtime\py.tar.gz -C runtime
del /q runtime\py.tar.gz 2>nul
if not exist "%PYW%" goto fail
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Game Arabizer.lnk'); $s.TargetPath='%PYW%'; $s.Arguments=[char]34+'%~dp0arabizer.py'+[char]34; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0icon.ico'; $s.Save()" >nul 2>nul
:run
"%~dp0runtime\python\python.exe" -c "import PySide6" >nul 2>nul
if not errorlevel 1 goto launch
echo ==================================================
echo   Installing interface components - one time only
echo   About 100 MB, please wait...
echo ==================================================
"%~dp0runtime\python\python.exe" -m pip install --disable-pip-version-check -q PySide6-Essentials
:launch
start "" "%PYW%" "%~dp0arabizer.py"
exit /b 0
:fail
echo.
echo Setup failed. Please check your internet connection and run this file again.
pause
exit /b 1
