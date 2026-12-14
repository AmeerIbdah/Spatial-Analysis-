$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker compose exec backend python -m app.smoke
if ($LASTEXITCODE -ne 0) { throw 'Verification failed; preserve the output.' }
