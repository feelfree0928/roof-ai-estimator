# Run RoofScope API without Docker (PowerShell).
# Execute from project root: .\run.ps1

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
if (-not $root) { $root = (Get-Location).Path }

Set-Location $root
$env:PYTHONPATH = $root

if (Test-Path .env) {
    Get-Content .env | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
            $key = $matches[1]
            $val = $matches[2].Trim().Trim('"').Trim("'")
            [Environment]::SetEnvironmentVariable($key, $val, 'Process')
        }
    }
}

Write-Host "Starting RoofScope at http://localhost:8000"
uvicorn backend.main:app --host 0.0.0.0 --port 8000
