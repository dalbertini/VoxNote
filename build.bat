@echo off
rem ============================================================
rem  VoxNote — construction de l'executable Windows
rem  Resultat : dist\VoxNote.exe
rem ============================================================
echo [1/2] Installation de PyInstaller...
pip install pyinstaller || goto :err
echo [2/2] Construction de VoxNote.exe (peut prendre plusieurs minutes)...
rem --collect-all kernels : embarque _rust.pyd et ses DLL (sinon DLL load failed)
rem --collect-all transformers : embarque les modeles charges dynamiquement
rem                         (Cohere ASR, Marian/Opus-MT, etc.)
rem --add-binary python3.dll : les extensions Rust (PyO3, ex. kernels._rust)
rem                         se lient a l'API stable python3.dll que
rem                         PyInstaller n'inclut PAS par defaut.
rem --icon/--add-data logo.ico : icone de l'exe et de la fenetre
rem                         (generer logo.ico avec : python make_icon.py)
set PYDIR=%LOCALAPPDATA%\Programs\Python\Python315
if not exist "%PYDIR%\python3.dll" (
  for /f "delims=" %%i in ('python -c "import sys,os;print(os.path.dirname(sys.executable))"') do set PYDIR=%%i
)
pyinstaller --onefile --noconsole --name VoxNote ^
  --collect-all kernels ^
  --collect-all transformers ^
  --collect-all pystray ^
  --add-binary "%PYDIR%\python3.dll;." ^
  --icon=logo.ico ^
  --add-data "logo.ico;." ^
  --add-data "logo_256.png;." ^
  --add-data "VERSION;." ^
  voxnote.py || goto :err
echo.
echo === Termine ! Executable : dist\VoxNote.exe ===
echo Pensez a copier dist\VoxNote.exe ou vous voulez ;
echo config.json et voxnote.log se creeront a cote de lui.
pause
exit /b 0

:err
echo.
echo === ERREUR pendant la construction ===
pause
exit /b 1
