@echo off
rem Start the single-worker server using this project's Python environment.
pushd "%~dp0..\backend" || exit /b 1
".venv\Scripts\python.exe" -m app
set "boardgame_exit=%errorlevel%"
popd
exit /b %boardgame_exit%
