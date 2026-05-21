$ErrorActionPreference = "Stop"

$appName = "Java APS"
$sourceDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$installDir = Join-Path $env:LOCALAPPDATA "JavaAPS"
$desktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "$appName.lnk"
$launcherPath = Join-Path $installDir "run_hidden.vbs"

New-Item -ItemType Directory -Force -Path $installDir | Out-Null

Copy-Item -Force -Path (Join-Path $sourceDir "app.py") -Destination (Join-Path $installDir "app.py")
Copy-Item -Force -Path (Join-Path $sourceDir "run_hidden.vbs") -Destination $launcherPath

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($desktopShortcut)
$shortcut.TargetPath = "$env:WINDIR\System32\wscript.exe"
$shortcut.Arguments = "`"$launcherPath`""
$shortcut.WorkingDirectory = $installDir
$shortcut.WindowStyle = 7
$shortcut.Description = "Open Java APS"
$shortcut.Save()

Write-Host "Installed $appName"
Write-Host "Desktop shortcut: $desktopShortcut"
Write-Host "App folder: $installDir"
