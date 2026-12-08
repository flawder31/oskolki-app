$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:DEMO = '1'
$env:DB_PATH = 'data/demo.db'
Remove-Item Env:BOT_TOKEN -ErrorAction SilentlyContinue
& "$PSScriptRoot/.venv/Scripts/python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8001 --reload
