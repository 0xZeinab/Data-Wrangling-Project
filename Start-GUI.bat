@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist "gui\web\index.html" (
    echo The atlas files are missing. Extract the project before starting the GUI.
    goto :failed
)
if "%~1"=="" goto :open
if /i not "%~1"=="--refresh" (
    echo Usage: Start-GUI.bat [--refresh]
    goto :failed
)
if not exist ".venv\Scripts\python.exe" (
    echo The project environment .venv is missing. Create it in this folder with:
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    goto :failed
)
".venv\Scripts\python.exe" "gui\refresh.py"
if errorlevel 1 (
    echo Refresh failed. Check the files in data\final.
    echo Run Start-GUI.bat without arguments to open the saved snapshot.
    goto :failed
)

:open
start "" "%CD%\gui\web\index.html"
if errorlevel 1 goto :failed
popd
exit /b 0

:failed
popd
pause
exit /b 1
