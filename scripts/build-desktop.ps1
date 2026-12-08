param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & $Python -c "import platform, struct, sys; sys.exit(platform.system() != 'Windows' or platform.machine() not in ('AMD64', 'x86_64') or struct.calcsize('P') != 8)"
    if ($LASTEXITCODE) { throw 'Finances releases require x64 Windows and x64 Python.' }

    npm.cmd --prefix frontend run build
    if ($LASTEXITCODE) { throw 'The frontend build failed.' }

    & $Python -m PyInstaller --noconfirm --distpath dist/bundle --workpath dist/work desktop/desktop.spec
    if ($LASTEXITCODE) { throw 'PyInstaller failed.' }

    $version = (Get-Content -Raw frontend/package.json | ConvertFrom-Json).version
    $archive = Join-Path (Resolve-Path dist).Path "Finances-$version-windows-x64.zip"
    $bundle = (Resolve-Path dist/bundle/Finances).Path
    & $Python -m zipfile -c $archive $bundle
    if ($LASTEXITCODE) { throw 'Could not create the ZIP archive.' }

    $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -Encoding ascii -LiteralPath "$archive.sha256" -Value "$hash  $(Split-Path -Leaf $archive)"
    Write-Output $archive
}
finally {
    Pop-Location
}
