@echo off
rem Opens the camera rig for this project. Close this window to stop it.
cd /d "%~dp0"
start "" "http://localhost:4175/rig"
node tools\camera-rig\server.mjs
pause
