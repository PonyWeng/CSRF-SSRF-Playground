param([switch]$NoBrowser, [switch]$Public, [string]$Python = '')
. (Join-Path $PSScriptRoot 'windows-common.ps1')
if (-not (Test-Path -LiteralPath $LabPython) -or -not (Test-Path -LiteralPath (Join-Path $LabRoot '.env'))) {
    & (Join-Path $LabRoot 'setup.ps1') -Python $Python
}
New-Item -ItemType Directory -Path $LabStateDirectory -Force | Out-Null
$launchLock = $null
try {
    $lockPath = Join-Path $LabStateDirectory 'launch.lock'
    $launchLock = [System.IO.File]::Open($lockPath, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    $record = Read-LabState
    if (Test-LabProcess $record) {
        if (-not (Test-LabReady)) {
            throw 'Recorded process is running but not all four ports are ready. Run .\stop.ps1 and inspect instance/windows logs.'
        }
        Write-Host 'Lab is already running.'
    } else {
        foreach ($port in @(5000,5001,5202,5203)) {
            if (Test-LabPort $port) { throw "Port $port is occupied. Existing services were not stopped." }
        }
        $stdoutPath = Join-Path $LabStateDirectory 'stdout.log'
        $stderrPath = Join-Path $LabStateDirectory 'stderr.log'
        $runnerPath = Join-Path $LabRoot 'scripts\windows_runner.py'
        $process = Start-Process -FilePath $LabPython -ArgumentList @('-u', ('"' + $runnerPath + '"')) -WorkingDirectory $LabRoot -WindowStyle Hidden -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -PassThru
        $record = [pscustomobject]@{ pid = $process.Id; start_ticks = [string]$process.StartTime.ToUniversalTime().Ticks }
        $record | ConvertTo-Json | Set-Content -LiteralPath $LabStatePath -Encoding UTF8
        try {
            $deadline = (Get-Date).AddSeconds(20)
            while ((Get-Date) -lt $deadline) {
                if (-not (Test-LabProcess $record)) { throw "Lab exited. See $stderrPath" }
                if (Test-LabReady) { break }
                Start-Sleep -Milliseconds 250
            }
            if (-not (Test-LabReady)) { throw "Startup timed out. See $stderrPath" }
            $response = Invoke-WebRequest -Uri 'http://127.0.0.1:5000/login' -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -ne 200) { throw 'Bank login page did not return HTTP 200.' }
        } catch {
            Stop-LabProcess $record
            Set-Content -LiteralPath $LabStatePath -Value 'null' -Encoding UTF8
            throw
        }
        Write-Host 'Lab started in the background. This terminal may be closed.'
    }
    $bankUrl='http://bank.localhost:5000'
    $rewardUrl='http://evil.bank.localhost:5001/playground'
    if ($Public) {
        & (Join-Path $LabRoot 'cloudflared.ps1') -Action start
        $urls=Get-LabPublicUrls
        if ($null -eq $urls) { throw 'Public URLs are unavailable; local services remain running.' }
        $bankUrl=$urls.bank
        $rewardUrl=$urls.reward
    } else { Show-LabUrls }
    Write-Host 'Stop: .\stop.ps1 | Logs: instance\windows\'
    if (-not $NoBrowser) {
        Start-Process $bankUrl
        Start-Process $rewardUrl
    }
} finally {
    if ($null -ne $launchLock) { $launchLock.Dispose() }
}
