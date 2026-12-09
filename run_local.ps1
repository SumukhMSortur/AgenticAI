$ErrorActionPreference = "Stop"
$Launcher = Join-Path $PSScriptRoot "run_local.py"

if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $Launcher
    exit $LASTEXITCODE
}
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python $Launcher
    exit $LASTEXITCODE
}
Write-Error "Install Python 3 and add it to PATH, then run this launcher again."
