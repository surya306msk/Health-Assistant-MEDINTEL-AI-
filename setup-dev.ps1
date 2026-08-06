# MedIntel AI – Local Development Environment Setup Script

Write-Host "=== Setting up MedIntel AI Dev Environment ===" -ForegroundColor Cyan

# 1. Root .env setup
$rootEnv = Join-Path $PSScriptRoot ".env"
$rootEnvExample = Join-Path $PSScriptRoot ".env.example"

if (-not (Test-Path $rootEnv)) {
    if (Test-Path $rootEnvExample) {
        Copy-Item $rootEnvExample $rootEnv
        Write-Host "[+] Created root .env from .env.example" -ForegroundColor Green
    } else {
        Write-Host "[-] Root .env.example not found!" -ForegroundColor Red
    }
} else {
    Write-Host "[*] Root .env already exists" -ForegroundColor Yellow
}

# 2. Frontend .env.local setup
$frontendEnv = Join-Path $PSScriptRoot "frontend\.env.local"
$frontendEnvExample = Join-Path $PSScriptRoot "frontend\.env.local.example"

if (-not (Test-Path $frontendEnv)) {
    if (Test-Path $frontendEnvExample) {
        Copy-Item $frontendEnvExample $frontendEnv
        Write-Host "[+] Created frontend/.env.local from .env.local.example" -ForegroundColor Green
    } else {
        Write-Host "[-] frontend/.env.local.example not found!" -ForegroundColor Red
    }
} else {
    Write-Host "[*] frontend/.env.local already exists" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Configure your OPENAI_API_KEY in the root '.env' file."
Write-Host "2. Start Docker infrastructure: 'docker compose up -d postgres qdrant'"
Write-Host "3. Run setup-dev.ps1 or seed-knowledge.ps1 if you want to seed guidelines."
Write-Host "=== Setup completed ===" -ForegroundColor Cyan
