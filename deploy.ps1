# [FE] Run from the project root after gcloud auth login.
param([string]$Project = 'cs3654-hw4-511517', [string]$Region = 'us-central1')
$ErrorActionPreference = 'Stop'
$cloudCommand = Get-Command gcloud -ErrorAction SilentlyContinue
if ($cloudCommand) { $cloudCli = $cloudCommand.Source }
else { $cloudCli = Join-Path $PSScriptRoot '.tools/google-cloud-sdk/bin/gcloud.cmd' }
if (!(Test-Path -LiteralPath $cloudCli)) { throw 'Install the Google Cloud CLI, then run gcloud auth login.' }
& $cloudCli services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project $Project
if ($LASTEXITCODE -ne 0) { throw 'Could not enable the deployment APIs.' }
& $cloudCli run deploy spotify-analytics --source . --project $Project --region $Region --allow-unauthenticated --memory 2Gi --cpu 1 --min-instances 0 --max-instances 2 --concurrency 8 --timeout 120 --quiet
if ($LASTEXITCODE -ne 0) { throw 'Deployment failed; inspect the Cloud Build or Cloud Run error above.' }
$serviceUrl = & $cloudCli run services describe spotify-analytics --project $Project --region $Region --format='value(status.url)'
if ($LASTEXITCODE -ne 0) { throw 'Could not retrieve the deployed URL.' }
$response = $null
for ($attempt = 0; $attempt -lt 8; $attempt++) {
    try { $response = Invoke-RestMethod -Uri ($serviceUrl.Trim() + '/health'); break }
    catch { if ($attempt -eq 7) { throw }; Start-Sleep -Seconds 5 }
}
if ($response.status -ne 'ok') { throw 'Public health check failed.' }
@{url=$serviceUrl.Trim(); project=$Project; region=$Region; verified=$true} | ConvertTo-Json | Set-Content -LiteralPath results/deployment.json
Write-Output "Verified public dashboard: $serviceUrl"
Write-Output 'Run python documents.py to update the report cover with the live URL.'
