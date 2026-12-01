@echo off
rem Build the client with the frontend project's local Vite and TypeScript.
pushd "%~dp0..\frontend" || exit /b 1
call npm.cmd run build
set "boardgame_exit=%errorlevel%"
popd
exit /b %boardgame_exit%
