$ErrorActionPreference = "Stop"

$appName = "Java APS"
$installDir = Join-Path $env:LOCALAPPDATA "JavaAPS"
$desktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "$appName.lnk"

if (Test-Path $desktopShortcut) {
    Remove-Item -Force -Path $desktopShortcut
}

if (Test-Path $installDir) {
    Remove-Item -Recurse -Force -Path $installDir
}

Write-Host "Removed $appName"
