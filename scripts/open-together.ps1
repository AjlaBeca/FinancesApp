param([switch]$NoBrowser, [int]$Port = 5173, [int]$ApiPort = 8000, [string]$LogDirectory = '')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'browser.ps1')
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not $LogDirectory) { $LogDirectory = Join-Path $projectRoot 'backend\data' }
$frontendUrl = "http://127.0.0.1:$Port"
$backendUrl = "http://127.0.0.1:$ApiPort"
$startupTimer = [Diagnostics.Stopwatch]::StartNew()
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
$mutex = New-Object System.Threading.Mutex($false, 'Local\TogetherDesktopLauncher')
$locked = $false

function Test-Ready([string]$Url) {
    $response = $null
    $connection = New-Object System.Net.Sockets.TcpClient
    try {
        $address = [Uri]$Url
        if (-not $connection.ConnectAsync($address.Host, $address.Port).Wait(100) -or -not $connection.Connected) { return $false }
    } catch { return $false } finally { $connection.Dispose() }
    try {
        $probe = [Net.HttpWebRequest]::CreateHttp($Url)
        $probe.Proxy = $null
        $probe.Timeout = 1000
        $probe.ReadWriteTimeout = 1000
        $response = $probe.GetResponse()
        return [int]$response.StatusCode -eq 200
    } catch { return $false } finally { if ($response) { $response.Close() } }
}

function Assert-Free([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        if ($client.ConnectAsync('127.0.0.1', $Port).Wait(100) -and $client.Connected) {
            throw "Port $Port is occupied but Finances is not responding. Close the old server and try again."
        }
    } catch [System.AggregateException] { } finally { $client.Dispose() }
}

function Wait-Ready([string]$Url, $Process) {
    $deadline = [DateTime]::UtcNow.AddSeconds(45)
    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-Ready $Url) { return }
        if ($Process.HasExited) { throw 'A server stopped during startup. Check the desktop server logs.' }
        Start-Sleep -Milliseconds 100
    }
    throw 'Finances did not finish starting in time. Check the desktop server logs.'
}

try {
    try { $locked = $mutex.WaitOne(45000) }
    catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'Another launch is still starting. Try again shortly.' }
    Start-Transcript -Path (Join-Path $logDirectory 'desktop-launcher.log') -Force | Out-Null
    $python = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        $systemPython = Get-Command python -ErrorAction SilentlyContinue
        if (-not $systemPython) { throw 'Install Python 3.11+ and Node.js 22.12+ first, then open Finances again.' }
        & $systemPython.Source -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
    }
    $node = Get-Command node -ErrorAction SilentlyContinue
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $node -or -not $npm) { throw 'Install Node.js 22.12+ first, then open Finances again.' }
    $backendReady = Test-Ready "$backendUrl/api/health"
    $frontendReady = Test-Ready $frontendUrl
    # Closing both servers takes a moment; wait before deciding a session is broken.
    for ($attempt = 0; $attempt -lt 60 -and ($backendReady -ne $frontendReady); $attempt++) {
        Start-Sleep -Milliseconds 250
        $backendReady = Test-Ready "$backendUrl/api/health"
        $frontendReady = Test-Ready $frontendUrl
    }
    if ($backendReady -ne $frontendReady) {
        throw 'Only one Finances server is running. Stop the old session before opening the app again.'
    }
    if (-not $backendReady) {
        Assert-Free $ApiPort
        Assert-Free $Port
        & $python -c "import importlib.util, sys; sys.exit(0 if all(importlib.util.find_spec(m) for m in ('fastapi', 'uvicorn', 'sqlalchemy', 'alembic', 'pydantic', 'multipart', 'PIL')) else 1)"
        if ($LASTEXITCODE -ne 0) {
            & $python -m pip install -r backend/requirements.txt
            if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed. Check desktop-launcher.log.' }
        }
        if (-not (Test-Path 'frontend/node_modules/vite/bin/vite.js')) {
            & $npm.Source --prefix frontend ci
            if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed. Check desktop-launcher.log.' }
        }
        if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend/build/index.js'))) {
            & $npm.Source --prefix frontend run build
            if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed. Check desktop-launcher.log.' }
        }
        $runner = Start-Process -FilePath $python -ArgumentList "-u scripts/dev.py --production --port $Port --api-port $ApiPort" -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDirectory 'desktop-server.log') -RedirectStandardError (Join-Path $logDirectory 'desktop-server-error.log') -PassThru
        Wait-Ready "$backendUrl/api/health" $runner
        Wait-Ready $frontendUrl $runner
    }
    Write-Output ("Finances ready in {0:N1} seconds." -f $startupTimer.Elapsed.TotalSeconds)
    if (-not $NoBrowser) {
        $settings = Invoke-RestMethod -Uri "$backendUrl/api/__browser/config" -TimeoutSec 3
        if ($settings.enabled) {
            $claim = @{ token = $settings.token; tab = 'desktop-launcher'; action = 'launch' } | ConvertTo-Json -Compress
            Invoke-RestMethod -Uri ($backendUrl + $settings.endpoint) -Method Post -ContentType 'application/json' -Body $claim -TimeoutSec 3 | Out-Null
        }
        Open-AppBrowser $frontendUrl
    }

} catch {
    if ($NoBrowser) { Write-Output $_.Exception.Message } else {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show("$($_.Exception.Message)`n`nLogs: $logDirectory", 'Finances could not start', 'OK', 'Error') | Out-Null
    }
    exit 1
} finally {
    if ($locked) {
        try { Stop-Transcript | Out-Null } catch { }
        $mutex.ReleaseMutex()
    }
    $mutex.Dispose()
}
