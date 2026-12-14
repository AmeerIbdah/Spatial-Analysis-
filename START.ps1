$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Existing .env and PostgreSQL volume are preserved.
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose build/start failed' }
$ready = $false
for ($i=0; $i -lt 90; $i++) {
    try { $r = Invoke-RestMethod 'http://localhost:8000/api/status' -TimeoutSec 5; if ($r.layers.buildings.count -gt 0) { $ready=$true; break } } catch {}
    Start-Sleep -Seconds 3
}
if (-not $ready) { docker compose logs --tail=60 backend; throw 'API not ready; see backend logs above' }
Write-Host 'API ready. Opening website.'
Start-Process 'http://localhost:5173'
Write-Host 'Optional full verification: docker compose exec backend python -m app.smoke'
