@echo off
rem Builds one versioned portable executable from fpkg2zar.__version__.
setlocal
cd /d "%~dp0"
for /f %%V in ('py -3 -c "from fpkg2zar import __version__; print(__version__)"') do set "APP_VERSION=%%V"
if not defined APP_VERSION (
  echo Could not read the application version from fpkg2zar\__init__.py
  exit /b 1
)
if not exist "fpkg2zar\kraken.dll" call native\build.bat || exit /b 1
py -3 -m pip install --user pyinstaller PyQt6 zstandard || exit /b 1
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name "fPKG2Zar-%APP_VERSION%-windows" ^
  --icon "fpkg2zar\assets\icon.ico" ^
  --add-binary "fpkg2zar\kraken.dll;fpkg2zar" ^
  --add-data "fpkg2zar\assets;fpkg2zar\assets" ^
  --collect-submodules zstandard ^
  --exclude-module tkinter --exclude-module numpy --exclude-module pyqtgraph ^
  run_gui.py || exit /b 1
echo.
echo Built dist\fPKG2Zar-%APP_VERSION%-windows.exe
