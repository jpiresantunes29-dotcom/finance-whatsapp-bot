$ErrorActionPreference = "Stop"

$baseUrl = "http://127.0.0.1:8000"
$userId = "5541988364172"

Write-Host "Testando healthcheck..." -ForegroundColor Cyan
$health = Invoke-RestMethod "$baseUrl/health"
$health | ConvertTo-Json -Depth 10

Write-Host "Registrando cafe 12..." -ForegroundColor Cyan
$tx1 = Invoke-RestMethod -Method Post `
    -Uri "$baseUrl/webhook/whatsapp" `
    -ContentType "application/json" `
    -Body (@{ user_id = $userId; message = "cafe 12" } | ConvertTo-Json)
$tx1 | ConvertTo-Json -Depth 10

Write-Host "Registrando uber 40..." -ForegroundColor Cyan
$tx2 = Invoke-RestMethod -Method Post `
    -Uri "$baseUrl/webhook/whatsapp" `
    -ContentType "application/json" `
    -Body (@{ user_id = $userId; message = "uber 40" } | ConvertTo-Json)
$tx2 | ConvertTo-Json -Depth 10

Write-Host "Consultando resumo do dia..." -ForegroundColor Cyan
$summary = Invoke-RestMethod "$baseUrl/summary?user_id=$userId&period=today"
$summary | ConvertTo-Json -Depth 10

