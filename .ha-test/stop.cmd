@echo off
setlocal

wslc container inspect ha-solar-test >nul 2>&1
if errorlevel 1 (
    echo Home Assistant container ha-solar-test does not exist.
    exit /b 0
)

wslc container remove --force ha-solar-test
if errorlevel 1 exit /b 1

echo Home Assistant test container ha-solar-test removed.
echo Configuration remains in "%~dp0config".
