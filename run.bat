@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0" || goto :failed

set "NO_BROWSER=0"
set "NO_LOGS=0"
:parse_args
if "%~1"=="" goto :args_done
if /i "%~1"=="--no-browser" set "NO_BROWSER=1"
if /i "%~1"=="--no-logs" set "NO_LOGS=1"
shift
goto :parse_args
:args_done

if not exist ".env" copy /y ".env.example" ".env" >nul || goto :failed
if not exist "frontend\.env" copy /y "frontend\.env.example" "frontend\.env" >nul || goto :failed
if not exist "backend\.env" (
    powershell -NoProfile -Command "$ErrorActionPreference = 'Stop'; $key = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'); (Get-Content 'backend/.env.example' -Raw) -replace '(?m)^SECRET_KEY[^\r\n]*', ('SECRET_KEY=' + $key) | Set-Content 'backend/.env' -Encoding ASCII"
    if errorlevel 1 goto :failed
)

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Desktop is required. Install it and run this file again.
    goto :failed
)

docker info >nul 2>&1
if errorlevel 1 (
    echo Waiting for Docker Desktop...
    powershell -NoProfile -Command "$desktop = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe'; if (Test-Path $desktop) { Start-Process -FilePath $desktop -WindowStyle Hidden }; for ($i = 0; $i -lt 60; $i++) { docker info 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { exit 0 }; Start-Sleep -Seconds 2 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] Open Docker Desktop and wait for the engine to start.
        goto :failed
    )
)

set "compose=docker compose -f docker-compose.yaml"
if exist ".docker-compose.local.yaml" set "compose=%compose% -f .docker-compose.local.yaml"

echo [1/4] Starting containers...
%compose% up -d || goto :failed

echo [2/4] Waiting for PostgreSQL and running migrations...
%compose% exec -T postgres sh -c "for attempt in $(seq 1 30); do pg_isready -q -h 127.0.0.1 && exit 0; sleep 2; done; exit 1" || goto :failed
%compose% exec -T -e POSTGRES_ALEMBIC_HOST=postgres backend /app/.venv/bin/alembic upgrade heads || goto :failed

echo [3/4] Waiting for Backend and Frontend...
curl.exe --fail --silent --show-error --retry 30 --retry-all-errors --retry-delay 2 --max-time 5 http://localhost:8000/health >nul 2>&1 || goto :failed
curl.exe --fail --silent --show-error --retry 30 --retry-all-errors --retry-delay 2 --max-time 5 http://localhost:5173/ >nul 2>&1 || goto :failed

echo.
echo [4/4] TechNova is ready!
echo   Store:    http://localhost:5173/
echo   API docs: http://localhost:8000/docs
echo   Stop:     docker compose down
echo.

if "%NO_LOGS%"=="0" (
    where wt.exe >nul 2>&1
    if not errorlevel 1 (
        start "" wt.exe -w technova-logs new-tab --title "Backend Logs" -d "%cd%" cmd /k "%compose% logs -f --tail=100 backend" ^; new-tab --title "Frontend Logs" -d "%cd%" cmd /k "%compose% logs -f --tail=100 frontend"
    ) else (
        start "TechNova - Backend Logs" cmd /k "%compose% logs -f --tail=100 backend"
        start "TechNova - Frontend Logs" cmd /k "%compose% logs -f --tail=100 frontend"
    )
)

if "%NO_BROWSER%"=="0" start "" "http://localhost:5173/"
exit /b 0

:failed
echo.
echo [ERROR] Unable to start the project. See the output above.
if "%NO_BROWSER%"=="0" pause
exit /b 1
