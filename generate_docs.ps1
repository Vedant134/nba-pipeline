# generate_docs.ps1
# Generates dbt docs and serves the lineage graph locally.
# Usage: .\generate_docs.ps1

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DbtDir = Join-Path $ScriptDir "dbt"

Write-Host ""
Write-Host "======================================================="
Write-Host "  NBA Pipeline — dbt Docs"
Write-Host "======================================================="

Set-Location $DbtDir

Write-Host ""
Write-Host "[dbt] Generating docs catalog..."
dbt docs generate
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] dbt docs generate failed. Check the output above."
    exit 1
}

Write-Host ""
Write-Host "[dbt] Starting docs server on port 8081..."
Write-Host ""
Write-Host "Open http://localhost:8081 in your browser to view the lineage graph"
Write-Host "(Press Ctrl+C to stop the server)"
Write-Host ""

dbt docs serve --port 8081
