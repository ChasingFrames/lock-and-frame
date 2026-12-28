@echo off
rem Starts the camera rig for this project and opens it in your browser.
cd /d "%~dp0"
start "" http://localhost:4175/rig
node tools\camera-rig\server.mjs
