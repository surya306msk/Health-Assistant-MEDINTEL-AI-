# MedIntel AI – Seed Knowledge Script Helper

$venvPython = Join-Path $PSScriptRoot "backend\.venv\Scripts\python.exe"
$scriptPath = Join-Path $PSScriptRoot "backend\scripts\seed_knowledge.py"

if (Test-Path $venvPython) {
    Write-Host "[*] Running seed_knowledge.py using virtual environment..." -ForegroundColor Cyan
    & $venvPython $scriptPath
} else {
    Write-Host "[!] Virtual environment python not found at $venvPython." -ForegroundColor Yellow
    Write-Host "[*] Trying system 'python' command..." -ForegroundColor Cyan
    & python $scriptPath
}
