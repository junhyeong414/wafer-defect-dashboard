# Windows PowerShell 5.1 / PowerShell 7
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64가 필요합니다.' }
    $python = '.\.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        if (Test-Path -LiteralPath '.venv') { throw '기존 .venv가 불완전합니다. 백업한 뒤 다시 시도하세요.' }
        Write-Host 'Python 3.12 가상환경 생성 중...'
        if (Get-Command uv.exe -ErrorAction SilentlyContinue) {
            & uv.exe venv --python 3.12 .venv
        } elseif (Get-Command py.exe -ErrorAction SilentlyContinue) {
            & py.exe -3.12 -m venv .venv
        } else {
            & python.exe -m venv .venv
        }
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $python)) {
            throw 'Python 3.12 x64를 설치하고 PowerShell을 다시 여세요.'
        }
    }
    & $python -c "import sys,platform; print(sys.version); sys.exit(0 if sys.version_info[:2] in [(3,11),(3,12)] and platform.machine().lower() in ('amd64','x86_64') else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 또는 3.12 x64 가상환경이 필요합니다.' }

    $node = Get-Command node.exe -ErrorAction SilentlyContinue
    $pnpm = Get-Command pnpm.cmd,pnpm.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $node) { throw 'Node.js 22.18+ LTS와 npm을 설치한 뒤 다시 실행하세요.' }
    $pnpmArgs = @()
    if (-not $pnpm) {
        $pnpm = Get-Command npm.cmd -ErrorAction SilentlyContinue
        if (-not $pnpm) { throw 'Node.js의 npm 또는 pnpm이 필요합니다.' }
        Write-Host 'npm으로 pnpm 11.25.0 임시 실행 중...'
        $pnpmArgs = @('exec','--yes','--package=pnpm@11.25.0','--','pnpm')
    }
    $nodeVersion = & $node.Source --version
    $pnpmVersion = & $pnpm.Source @pnpmArgs --version
    Write-Host "Node.js $nodeVersion / pnpm $pnpmVersion"
    if ($LASTEXITCODE -ne 0 -or [version]($nodeVersion.TrimStart('v')) -lt [version]'22.18.0' -or [version]$pnpmVersion -lt [version]'10.0.0') {
        throw 'Node.js 22.18+ 및 pnpm 10 이상이 필요합니다.'
    }

    Write-Host 'FastAPI 및 분석 패키지 설치 중...'
    if (Get-Command uv.exe -ErrorAction SilentlyContinue) {
        & uv.exe pip install --python $python -r backend/requirements.txt
    } else {
        & $python -m ensurepip --upgrade
        if ($LASTEXITCODE -ne 0) { throw 'pip 초기화 실패' }
        & $python -m pip install -r backend/requirements.txt
    }
    if ($LASTEXITCODE -ne 0) { throw 'Python 패키지 설치 실패' }
    & $pnpm.Source @pnpmArgs install --frozen-lockfile
    if ($LASTEXITCODE -ne 0) { throw '프론트엔드 패키지 설치 실패. 기존 lockfile 및 네트워크를 확인하세요.' }
    & $python -X utf8 -u scripts/local_agent.py setup
    if ($LASTEXITCODE -ne 0) { throw '로컬 모델 준비 실패. 위 메시지를 확인하세요.' }
    Write-Host '설치 완료. 다음 명령으로 실행하세요.'
    Write-Host 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-local-agent.ps1'
} finally {
    Pop-Location
}
