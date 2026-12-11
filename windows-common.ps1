Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$LabRoot = $PSScriptRoot
$LabPython = Join-Path $LabRoot '.venv\Scripts\python.exe'
$LabStateDirectory = Join-Path $LabRoot 'instance\windows'
$LabStatePath = Join-Path $LabStateDirectory 'service.json'

function Test-LabProcess($Record) {
    if ($null -eq $Record) { return $false }
    $process = Get-Process -Id ([int]$Record.pid) -ErrorAction SilentlyContinue
    if ($null -eq $process) { return $false }
    return ([string]$process.StartTime.ToUniversalTime().Ticks -eq [string]$Record.start_ticks)
}

function Read-LabState {
    if (Test-Path -LiteralPath $LabStatePath) {
        return (Get-Content -LiteralPath $LabStatePath -Raw | ConvertFrom-Json)
    }
    return $null
}

function Test-LabPort([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $result = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        if (-not $result.AsyncWaitHandle.WaitOne(300)) { return $false }
        $client.EndConnect($result)
        return $true
    } catch { return $false }
    finally { $client.Dispose() }
}

function Stop-LabProcess($Record) {
    if (Test-LabProcess $Record) {
        # Verify PID + creation time before stopping only this process tree.
        & taskkill.exe /PID ([string]$Record.pid) /T /F | Out-Null
        if ($LASTEXITCODE -ne 0 -and (Test-LabProcess $Record)) {
            throw 'Unable to stop the recorded lab process. Inspect instance/windows logs.'
        }
    }
}

function Show-LabUrls {
    Write-Host 'Bank:   http://bank.localhost:5000'
    Write-Host 'Reward: http://evil.bank.localhost:5001/playground'
    Write-Host 'SSRF:   http://bank.localhost:5000/ssrf/'
    Write-Host 'Local HTTP backends: 127.0.0.1:5202 (receipt), 127.0.0.1:5203 (internal demo). Not tunneled.'
}

function Test-LabReady {
    foreach ($port in @(5000,5001,5202,5203)) {
        if (-not (Test-LabPort $port)) { return $false }
    }
    return $true
}

function Read-LabTunnels {
    $path = Join-Path $LabStateDirectory 'tunnels.json'
    if (Test-Path -LiteralPath $path) {
        $items = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
        foreach ($item in $items) { Write-Output $item }
        return
    }
    return @()
}

function Get-LabPublicUrls {
    $records = @(Read-LabTunnels)
    if ($records.Count -ne 2) { return $null }
    $urls = @{}
    foreach ($record in $records) {
        if (-not (Test-LabProcess $record)) { return $null }
        $path = Join-Path $LabStateDirectory ('tunnel-' + $record.port + '.log')
        if (-not (Test-Path -LiteralPath $path)) { return $null }
        $content = [string](Get-Content -LiteralPath $path -Raw)
        $match = [regex]::Match($content, 'https://[a-zA-Z0-9-]+\.trycloudflare\.com')
        if (-not $match.Success) { return $null }
        $urls[[int]$record.port] = $match.Value
    }
    if (-not $urls.ContainsKey(5000) -or -not $urls.ContainsKey(5001)) { return $null }
    return @{ bank = $urls[5000]; reward = $urls[5001] + '/playground'; ssrf = $urls[5000] + '/ssrf/' }
}

function Show-LabPublicUrls($Urls) {
    Write-Host ('CSRF bank:   ' + $Urls.bank)
    Write-Host ('Reward:      ' + $Urls.reward)
    Write-Host ('SSRF server: ' + $Urls.ssrf)
    Write-Host 'SSRF shares the bank service and login; no third tunnel is needed.'
}
