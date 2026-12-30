$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$secret = Read-Host 'PostgreSQL postgres 用户密码' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $env:DATABASE_URL = 'postgresql://postgres@127.0.0.1:5432/new_douban'
    if (Test-Path '.deps') { $env:PYTHONPATH = (Join-Path $PSScriptRoot '.deps') }
    if (-not $env:SECRET_KEY) { $env:SECRET_KEY = [guid]::NewGuid().ToString() + [guid]::NewGuid().ToString() }
    Write-Host '启动中：浏览器打开 http://127.0.0.1:5000/ ，按 Ctrl+C 停止。'
    python app.py
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    Remove-Variable secret,ptr -ErrorAction SilentlyContinue
}
