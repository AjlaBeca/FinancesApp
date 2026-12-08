# Open local web apps in dedicated windows, without browser tabs or the address bar.
function Open-AppBrowser([string]$Url) {
    $browserPath = $null
    # Prefer Chrome consistently, including when Edge is also running.
    foreach ($candidate in @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
        "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
    )) {
        if (Test-Path -LiteralPath $candidate) { $browserPath = $candidate; break }
    }
    if (-not $browserPath) {
        $runningBrowser = Get-Process -Name chrome,msedge,firefox -ErrorAction SilentlyContinue |
            Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
        if ($runningBrowser) {
            try { $browserPath = $runningBrowser.Path } catch { }
        }
    }
    if (-not $browserPath) {
        $association = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice' -ErrorAction SilentlyContinue
        if ($association.ProgId) {
            $command = Get-ItemProperty -LiteralPath ("Registry::HKEY_CLASSES_ROOT\" + $association.ProgId + '\shell\open\command') -ErrorAction SilentlyContinue
            if ($command.'(default)' -match '^"([^"\r\n]+\.exe)"') { $browserPath = $Matches[1] }
        }
    }
    if ($browserPath -and (Test-Path -LiteralPath $browserPath)) {
        $browserName = [IO.Path]::GetFileNameWithoutExtension($browserPath)
        $browserArguments = if ($browserName -in @('chrome', 'msedge')) {
            @("--app=$Url")
        } elseif ($browserName -eq 'firefox') {
            @('-new-window', $Url)
        } else { @($Url) }
        Write-Output "Opening $Url in $browserName."
        Start-Process -FilePath $browserPath -ArgumentList $browserArguments -WindowStyle Normal
    } else {
        Write-Output "Opening $Url in the default browser."
        Start-Process -FilePath $Url -WindowStyle Normal
    }
}
