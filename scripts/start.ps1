param([int]$Port = 3000, [switch]$KeepRunning)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
$pythonPath = Join-Path $projectDirectory '.venv\Scripts\python.exe'
$launcherArguments = @('scripts/dev.py', '--production', '--port', "$Port")
if ($KeepRunning) { $launcherArguments += '--keep-running' }
& $pythonPath @launcherArguments
exit $LASTEXITCODE
