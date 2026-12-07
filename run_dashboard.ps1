# [FE] Start the basic local dashboard. Keep this terminal open while using it.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Write-Output 'Open http://127.0.0.1:8050 after the server starts.'
python app.py
