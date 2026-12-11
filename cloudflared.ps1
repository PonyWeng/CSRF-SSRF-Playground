param(
    [ValidateSet('start','stop','urls','apply')][string]$Action='start',
    [string]$Cloudflared='',
    [ValidateRange(5,180)][int]$TimeoutSeconds=60
)
. (Join-Path $PSScriptRoot 'windows-common.ps1')
New-Item -ItemType Directory -Path $LabStateDirectory -Force | Out-Null
$lock=[System.IO.File]::Open((Join-Path $LabStateDirectory 'tunnels.lock'),[System.IO.FileMode]::OpenOrCreate,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::None)
$stateFile=Join-Path $LabStateDirectory 'tunnels.json'
$endpointScript=Join-Path $LabRoot 'scripts\windows_endpoints.py'
try {
    $records=@(Read-LabTunnels)
    if ($Action -eq 'stop') {
        foreach ($record in $records) { Stop-LabProcess $record }
        Set-Content -LiteralPath $stateFile -Value '[]' -Encoding UTF8
        if (Test-Path -LiteralPath (Join-Path $LabStateDirectory 'endpoint-backup.json')) {
            & $LabPython $endpointScript restore --state-dir $LabStateDirectory
            if ($LASTEXITCODE -ne 0) { throw 'Tunnels stopped, but endpoint restoration failed. Inspect the output.' }
        }
        Write-Host 'Stopped only this lab tunnels. Bank services were left running.'
        return
    }
    if ($Action -eq 'urls') {
        $urls=Get-LabPublicUrls
        if ($null -eq $urls) { throw 'No complete running tunnel pair. Run .\cloudflared.ps1 -Action start.' }
        Show-LabPublicUrls $urls
        return
    }
    if (-not (Test-LabReady)) { throw 'Start the bank, reward and local HTTP services first: .\start.ps1' }
    $running=@($records | Where-Object { Test-LabProcess $_ })
    $startedNow=$false
    if ($running.Count -ne 2) {
        if ($Action -eq 'apply') { throw 'Both managed tunnels must be running before apply.' }
        if ([string]::IsNullOrWhiteSpace($Cloudflared)) {
            $binary=Get-Command cloudflared.exe -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($null -eq $binary) { throw 'cloudflared not found. Install it or use -Cloudflared C:\path\cloudflared.exe.' }
            $Cloudflared=$binary.Source
        }
        if (-not (Test-Path -LiteralPath $Cloudflared)) { throw 'cloudflared executable was not found.' }
        foreach ($record in $running) { Stop-LabProcess $record }
        $created=@()
        try {
            foreach ($port in @(5000,5001)) {
                $stdout=Join-Path $LabStateDirectory ('tunnel-' + $port + '.stdout.log')
                $stderr=Join-Path $LabStateDirectory ('tunnel-' + $port + '.log')
                $process=Start-Process -FilePath $Cloudflared -ArgumentList @('tunnel','--no-autoupdate','--url',('http://127.0.0.1:'+$port)) -WorkingDirectory $LabRoot -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
                $created += [pscustomobject]@{pid=$process.Id; start_ticks=[string]$process.StartTime.ToUniversalTime().Ticks; port=$port}
            }
            ConvertTo-Json -InputObject @($created) | Set-Content -LiteralPath $stateFile -Encoding UTF8
        } catch {
            foreach ($record in $created) { Stop-LabProcess $record }
            Set-Content -LiteralPath $stateFile -Value '[]' -Encoding UTF8
            throw
        }
        $records=$created
        $startedNow=$true
    }
    Write-Host 'Waiting for both Cloudflare URLs...'
    $deadline=(Get-Date).AddSeconds($TimeoutSeconds)
    do {
        foreach ($record in $records) {
            if (-not (Test-LabProcess $record)) {
                $failure='A managed tunnel exited. Inspect instance/windows/tunnel-*.log. Local services remain running.'
                foreach ($item in $records) {
                    $path=Join-Path $LabStateDirectory ('tunnel-'+$item.port+'.log')
                    if ((Test-Path -LiteralPath $path) -and ((Get-Content -LiteralPath $path -Raw) -match 'status 429|Too Many Requests')) {
                        $failure='Cloudflare returned HTTP 429 (rate limited). Wait before retrying; do not restart repeatedly. Local services and existing endpoint settings were preserved.'
                    }
                }
                if ($startedNow) {
                    foreach ($item in $records) { Stop-LabProcess $item }
                    Set-Content -LiteralPath $stateFile -Value '[]' -Encoding UTF8
                }
                throw $failure
            }
        }
        $urls=Get-LabPublicUrls
        if ($null -ne $urls) { break }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)
    if ($null -eq $urls) { throw 'URLs not ready. Tunnels remain running; retry .\cloudflared.ps1 -Action apply.' }
    $applied=& $LabPython $endpointScript apply --state-dir $LabStateDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Endpoint configuration failed. Existing tunnels remain running.' }
    $null=$applied | ConvertFrom-Json
    @(('CSRF bank: '+$urls.bank),('Reward: '+$urls.reward),('SSRF server: '+$urls.ssrf)) | Set-Content -LiteralPath (Join-Path $LabStateDirectory 'public-urls.txt') -Encoding UTF8
    Show-LabPublicUrls $urls
    Write-Host 'Public bank login is separate from the localhost cookie. Log in at the public bank URL.'
} finally { $lock.Dispose() }
