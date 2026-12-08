<#
.SYNOPSIS
Runs the backend pytest suite and the frontend vitest suite from the repository root.
.PARAMETER Postgres
Run pytest against TEST_DATABASE_URL instead of the default SQLite test database.
.EXAMPLE
powershell -ExecutionPolicy Bypass -File scripts\run-tests.ps1
.EXAMPLE
$env:TEST_DATABASE_URL = 'postgresql+psycopg://app:***@db.example.internal:5432/podcast_test'
powershell -ExecutionPolicy Bypass -File scripts\run-tests.ps1 -Postgres
#>
param(
    [switch]$Postgres
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

if ($Postgres -and -not $env:TEST_DATABASE_URL) {
    throw 'TEST_DATABASE_URL must be set when -Postgres is used.'
}

Write-Host '== pytest =='
python -m pytest -q
if ($LASTEXITCODE -ne 0) {
    throw "pytest failed with exit code $LASTEXITCODE"
}

Write-Host '== vitest =='
Push-Location (Join-Path $repo 'web')
try {
    npm test
    if ($LASTEXITCODE -ne 0) {
        throw "vitest failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

Write-Host 'All suites passed.'
