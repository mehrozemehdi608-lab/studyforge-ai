# Safe local rehearsal of the disposable sample preview; never deploys.
param([int]$Port = 8002)
$ErrorActionPreference = 'Stop'
$previewRoot = Split-Path $PSScriptRoot -Parent
$previewPython = Join-Path $previewRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $previewPython)) { throw 'Install the local dependencies using README first.' }
npm run build --prefix (Join-Path $previewRoot 'frontend')
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
$previewData = Join-Path $previewRoot '.audit'
New-Item -ItemType Directory -Force -Path $previewData | Out-Null
$previewDatabase = (Join-Path $previewData 'public-preview.db').Replace('\','/')
$previewValues = @{
 PUBLIC_DEMO='true'; AI_PROVIDER='mock'; NEBIUS_INFERENCE_ENABLED='false';
 DISCOVER_YOUTUBE_ENABLED='false'; DISCOVER_RESEARCH_ENABLED='false';
 DATABASE_URL="sqlite:///$previewDatabase"; FRONTEND_DIST=(Join-Path $previewRoot 'frontend/dist')
}
$previousValues = @{}
foreach ($previewKey in $previewValues.Keys) { $previousValues[$previewKey] = [Environment]::GetEnvironmentVariable($previewKey, 'Process') }
Push-Location (Join-Path $previewRoot 'backend')
try {
 foreach ($previewKey in $previewValues.Keys) { [Environment]::SetEnvironmentVariable($previewKey, $previewValues[$previewKey], 'Process') }
 Write-Host "Sample preview: http://127.0.0.1:$Port (shared disposable data, uploads/live APIs off). Ctrl+C stops it."
 & $previewPython -m uvicorn app.main:app --host 127.0.0.1 --port $Port --workers 1
} finally {
 Pop-Location
 foreach ($previewKey in $previewValues.Keys) { [Environment]::SetEnvironmentVariable($previewKey, $previousValues[$previewKey], 'Process') }
}
