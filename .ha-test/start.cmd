@echo off
setlocal

for %%I in ("%~dp0..") do set "REPO=%%~fI"
set "CONFIG=%~dp0config"
set "INTEGRATION=%REPO%\custom_components\solar_heating"

if not exist "%INTEGRATION%\" (
    echo Integration source directory not found: "%INTEGRATION%"
    exit /b 1
)

if not exist "%CONFIG%\" mkdir "%CONFIG%"

wslc container inspect ha-solar-test >nul 2>&1
if not errorlevel 1 (
    wslc container inspect --format json ha-solar-test | findstr /I /C:"/config/custom_components/solar_heating" >nul
    if errorlevel 1 (
        echo Existing test container has no repository integration mount. Recreating the container.
        wslc container stop ha-solar-test >nul 2>&1
        wslc container remove ha-solar-test
        if errorlevel 1 exit /b 1
    ) else (
        wslc container start ha-solar-test
        if errorlevel 1 exit /b 1
        echo Home Assistant started at http://localhost:8123
        exit /b 0
    )
)

wslc run -d ^
    --name ha-solar-test ^
    -p 8123:8123 ^
    -v "%CONFIG%:/config" ^
    -v "%INTEGRATION%:/config/custom_components/solar_heating" ^
    -e TZ=Europe/Berlin ^
    ghcr.io/home-assistant/home-assistant:stable
if errorlevel 1 exit /b 1

echo Home Assistant is starting at http://localhost:8123
