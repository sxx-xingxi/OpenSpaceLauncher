@echo off
setlocal
set "ELECTRON_RUN_AS_NODE="
set "NODE_OPTIONS="
set "APP=%~dp0."
set "EXE=%~dp0node_modules\electron\dist\electron.exe"
if not exist "%EXE%" (
  echo Electron is not installed. Run "npm install" in the launcher folder first.
  exit /b 1
)
cd /d "%TEMP%"
"%EXE%" "%APP%" %*
endlocal
