. (Join-Path $PSScriptRoot 'windows-common.ps1')
& (Join-Path $LabRoot 'cloudflared.ps1') -Action stop
New-Item -ItemType Directory -Path $LabStateDirectory -Force | Out-Null
$lock = [System.IO.File]::Open((Join-Path $LabStateDirectory 'launch.lock'), [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
try {
    $record = Read-LabState
    if (Test-LabProcess $record) {
        Stop-LabProcess $record
        Write-Host 'Stopped this lab and its child processes.'
    } else { Write-Host 'No recorded lab process is running.' }
    Set-Content -LiteralPath $LabStatePath -Value 'null' -Encoding UTF8
} finally { $lock.Dispose() }
