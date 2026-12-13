@echo off
title Install A1 mini Print Helper
echo Installing the A1 mini Print Helper...
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://hardwaremack-prog.github.io/3D-Prints/install-print-helper.ps1 | iex"
echo.
pause
