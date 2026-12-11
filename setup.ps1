param([string]$Python = '')
. (Join-Path $PSScriptRoot 'windows-common.ps1')
Push-Location -LiteralPath $LabRoot
try {
    if (-not (Test-Path -LiteralPath $LabPython)) {
        if ([string]::IsNullOrWhiteSpace($Python)) {
            $candidates = @()
            foreach ($name in @('python.exe','py.exe')) {
                $command = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($null -ne $command -and $command.Source -notlike '*\WindowsApps\*') { $candidates += $command.Source }
            }
            $candidates += (Join-Path $env:USERPROFILE 'anaconda3\python.exe')
            $candidates += (Join-Path $env:USERPROFILE 'miniconda3\python.exe')
            $pythonDirectory = Join-Path $env:LOCALAPPDATA 'Programs\Python'
            if (Test-Path -LiteralPath $pythonDirectory) {
                $candidates += @(Get-ChildItem -Path (Join-Path $pythonDirectory 'Python*\python.exe') -File -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -ExpandProperty FullName)
            }
            $Python = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
            if ([string]::IsNullOrWhiteSpace($Python)) { throw 'Python not found. Install Python 3.10+ or specify -Python C:\path\python.exe.' }
        }
        & $Python -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10 or newer is required"'
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.10+ or specify -Python C:\path\python.exe.' }
        & $Python -m venv (Join-Path $LabRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Unable to create the local Python virtual environment.' }
    }
    & $LabPython -m pip install -r (Join-Path $LabRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    & $LabPython (Join-Path $LabRoot 'scripts\bootstrap.py')
    if ($LASTEXITCODE -ne 0) { throw 'Lab initialization failed. Existing data was not reset.' }
    Write-Host 'Setup complete. Existing accounts and balances are preserved.'
    Write-Host 'Start: .\start.ps1 | Stop: .\stop.ps1'
} finally { Pop-Location }
