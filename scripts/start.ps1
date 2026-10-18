# Local launch helper. Run from the project root with: .\scripts\start.ps1
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$pythonPath = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $pythonPath)) { throw 'Run the README setup first: the project virtual environment is missing.' }
$server = Start-Process -FilePath $pythonPath -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000') -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $projectRoot 'backend/server.log') -RedirectStandardError (Join-Path $projectRoot 'backend/server-error.log')
Write-Host "Backend PID: $($server.Id). API docs: http://127.0.0.1:8000/docs"
Write-Host 'Frontend: http://127.0.0.1:5173. Ctrl+C stops frontend; stop the printed backend PID when finished.'
Push-Location (Join-Path $projectRoot 'frontend')
try { npm run dev -- --port 5173 } finally { Pop-Location; if (!$server.HasExited) { Stop-Process -Id $server.Id } }
