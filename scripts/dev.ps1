param([switch]$Demo, [switch]$KeepRunning)
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectDirectory
$pythonPath = Join-Path $projectDirectory '.venv\Scripts\python.exe'
$launcherArguments = @('scripts/dev.py')
if ($Demo) { $launcherArguments += '--demo' }
if ($KeepRunning) { $launcherArguments += '--keep-running' }
& $pythonPath @launcherArguments
exit $LASTEXITCODE
