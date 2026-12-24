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
pyinstaller --onefile --noconsole --name VoxNote ^
  --collect-all kernels ^
  --collect-all transformers ^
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
