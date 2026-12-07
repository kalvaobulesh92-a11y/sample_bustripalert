param(
    [Parameter(Mandatory=$true)]
    [string]$BackendUrl
)

$healthUrl = "$($BackendUrl.TrimEnd('/'))/health/"
$response = Invoke-RestMethod -Uri $healthUrl -Method Get -TimeoutSec 30
if ($response.status -ne "ok") {
    throw "Health endpoint did not return status ok."
}
Write-Output "BusTripAlert backend health check passed: $healthUrl"
