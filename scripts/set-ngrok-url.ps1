param(
    [Parameter(Mandatory = $true)]
    [string]$NgrokUrl
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $projectRoot ".env"

if (-not (Test-Path $envFile)) {
    throw "Arquivo .env nao encontrado em $envFile"
}

$content = Get-Content $envFile -Raw
$updated = [regex]::Replace($content, "^APP_BASE_URL=.*$", "APP_BASE_URL=$NgrokUrl", "Multiline")
Set-Content -Path $envFile -Value $updated -Encoding UTF8

Write-Host "APP_BASE_URL atualizado para $NgrokUrl" -ForegroundColor Green
