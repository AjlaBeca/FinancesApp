$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $desktop 'Finances.lnk'))
$shortcut.TargetPath = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
$shortcut.Arguments = '"' + (Join-Path $projectRoot 'launch.pyw') + '"'
$shortcut.WorkingDirectory = $projectRoot
$shortcut.IconLocation = (Join-Path $projectRoot 'frontend\static\together.ico') + ',0'
$shortcut.Description = 'Finances desktop - household spending'
$shortcut.Save()
Write-Output "Created $desktop\Finances.lnk"
