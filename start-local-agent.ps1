param([switch]$Stop)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) { throw '먼저 setup-local-agent.ps1을 실행하세요.' }
    $mode = if ($Stop) { 'stop' } else { 'start' }
    & $python -X utf8 -u scripts/local_agent.py $mode
    if ($LASTEXITCODE -ne 0) { throw '로컬 실행에 실패했습니다. 위 단계의 오류를 확인하세요.' }
} finally {
    Pop-Location
}
