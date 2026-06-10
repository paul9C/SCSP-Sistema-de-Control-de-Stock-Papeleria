Start-Sleep -Seconds 60
$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectDir
docker compose up -d
