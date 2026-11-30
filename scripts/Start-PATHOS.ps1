param([switch]$ProductionPreview)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$runtime = Join-Path $root '.runtime'
& "$runtime/pgsql/bin/pg_ctl.exe" -D "$runtime/postgres" status
if ($LASTEXITCODE -ne 0) {
    & "$runtime/pgsql/bin/pg_ctl.exe" -D "$runtime/postgres" -l "$runtime/postgres.log" start
}
Push-Location "$root/backend"
try {
    & "$root/backend/.venv/Scripts/python.exe" -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
    & "$root/backend/.venv/Scripts/python.exe" -m app.catalog_seed
    if ($LASTEXITCODE -ne 0) { throw 'Catalog seed failed' }
    & "$root/backend/.venv/Scripts/python.exe" -m app.covid "$root/data/WHO-COVID-19-weekly.csv"
    if ($LASTEXITCODE -ne 0) { throw 'WHO seed import failed' }
    & "$root/backend/.venv/Scripts/python.exe" -m app.geography
    if ($LASTEXITCODE -ne 0) { throw 'Geography import failed' }
    & "$root/backend/.venv/Scripts/python.exe" -m app.multi_disease
    if ($LASTEXITCODE -ne 0) { throw 'Multi-disease import failed' }
} finally { Pop-Location }
if (-not (Get-NetTCPConnection -LocalPort 8011 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "$root/backend/.venv/Scripts/python.exe" -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8011' -WorkingDirectory "$root/backend" -WindowStyle Hidden -RedirectStandardOutput "$runtime/backend.stdout.log" -RedirectStandardError "$runtime/backend.stderr.log"
}
if (-not (Get-NetTCPConnection -LocalPort 5178 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList 'node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5178','--strictPort' -WorkingDirectory "$root/frontend" -WindowStyle Hidden -RedirectStandardOutput "$runtime/frontend.stdout.log" -RedirectStandardError "$runtime/frontend.stderr.log"
}
$syncPidFile = Join-Path $runtime 'sync.pid'
$syncRunning = $false
if (Test-Path -LiteralPath $syncPidFile) {
    $savedSyncPid = [int](Get-Content -LiteralPath $syncPidFile)
    $existingSync = Get-CimInstance Win32_Process -Filter "ProcessId = $savedSyncPid" -ErrorAction SilentlyContinue
    $syncRunning = $existingSync -and $existingSync.CommandLine -like '*app.sync_service*'
}
if (-not $syncRunning) {
    $syncProcess = Start-Process -FilePath "$root/backend/.venv/Scripts/python.exe" -ArgumentList '-m','app.sync_service' -WorkingDirectory "$root/backend" -WindowStyle Hidden -RedirectStandardOutput "$runtime/sync.stdout.log" -RedirectStandardError "$runtime/sync.stderr.log" -PassThru
    Set-Content -LiteralPath $syncPidFile -Value $syncProcess.Id
}
if ($ProductionPreview) {
    Push-Location "$root/frontend"
    try { & npm.cmd run build; if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' } } finally { Pop-Location }
    if (-not (Get-NetTCPConnection -LocalPort 5180 -State Listen -ErrorAction SilentlyContinue)) {
        Start-Process -FilePath "$root/backend/.venv/Scripts/python.exe" -ArgumentList '-m','uvicorn','app.preview:app','--host','127.0.0.1','--port','5180' -WorkingDirectory "$root/backend" -WindowStyle Hidden -RedirectStandardOutput "$runtime/preview.stdout.log" -RedirectStandardError "$runtime/preview.stderr.log"
    }
    Write-Output 'Production build preview: http://127.0.0.1:5180'
}
Write-Output 'PATHOS: http://127.0.0.1:5178 | API: http://127.0.0.1:8011/docs'
