# 코드 품질 검사를 한 번에 실행합니다. (코딩 규칙 부록 B)
# 사용: .\scripts\check.ps1            전체
#       .\scripts\check.ps1 -Backend   백엔드만
#       .\scripts\check.ps1 -Frontend  프론트엔드만

param(
    [switch]$Backend,
    [switch]$Frontend
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$runAll = -not ($Backend -or $Frontend)
$failed = @()

function Invoke-Step {
    param([string]$Name, [scriptblock]$Command)
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        $script:failed += $Name
        Write-Host "실패: $Name" -ForegroundColor Red
    }
}

if ($runAll -or $Backend) {
    Push-Location (Join-Path $root "backend")
    try {
        $py = ".venv\Scripts\python.exe"
        Invoke-Step "backend: ruff format" { & $py -m ruff format --check . }
        Invoke-Step "backend: ruff check" { & $py -m ruff check . }
        Invoke-Step "backend: mypy" { & $py -m mypy }
        Invoke-Step "backend: import-linter" { & ".venv\Scripts\lint-imports.exe" }
        Invoke-Step "backend: pytest" { & $py -m pytest --cov=app --cov-report=term-missing }
    }
    finally { Pop-Location }
}

if ($runAll -or $Frontend) {
    Push-Location (Join-Path $root "frontend")
    try {
        Invoke-Step "frontend: prettier" { npm run format:check }
        Invoke-Step "frontend: eslint" { npm run lint }
        Invoke-Step "frontend: typecheck" { npm run typecheck }
        Invoke-Step "frontend: vitest" { npm run test }
    }
    finally { Pop-Location }
}

if ($failed.Count -gt 0) {
    Write-Host "`n실패한 검사: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "`n모든 검사를 통과했습니다." -ForegroundColor Green
