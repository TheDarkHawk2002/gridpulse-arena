# Einmaliger Tageslauf: vergleicht Prognose vs. Realitaet, speichert kompakt (~100 KB) und beendet sich sofort wieder (0% Dauerlast).
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

# Startet kurz einen Einmal-Container (--rm), fuehrt den ~5s-Job aus und loescht den Container sofort wieder
docker run --rm `
  -v "${RepoRoot}\data:/data" `
  -v "${RepoRoot}\backend\app:/app/app:ro" `
  -w /app `
  gridpulse-arena-backend:latest `
  python -c "from pathlib import Path; from app.daily_tracker import run_daily_cycle; print(run_daily_cycle(Path('/data')))"
