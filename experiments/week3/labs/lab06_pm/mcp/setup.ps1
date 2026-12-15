# 실습 06 · MCP 서버 · 가상환경(venv) 만들고 패키지 설치 (Windows PowerShell)
# 실행:  .\setup.ps1
# 스크립트 실행이 막혀 있으면 먼저:  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    $line = Get-Content ..\backend\.env -ErrorAction SilentlyContinue | Where-Object { $_ -like 'MCP_TOKEN=*' }
    if ($line) {
        (Get-Content .env) -replace '^MCP_TOKEN=.*', $line | Set-Content .env -Encoding utf8
        Write-Host ".env 를 만들고 backend 의 MCP_TOKEN 을 복사했습니다."
    } else {
        Write-Host ".env 를 만들었습니다. backend .env 와 같은 MCP_TOKEN 을 넣으세요."
    }
}
Write-Host "설치 완료. 실행:  .\.venv\Scripts\Activate.ps1 ; python server.py"
