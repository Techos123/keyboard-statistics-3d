$ErrorActionPreference = "Stop"
$package = Join-Path $PSScriptRoot "installers\KeyboardStatistics.exe"
if (-not (Test-Path -LiteralPath $package -PathType Leaf)) {
    throw "找不到安装包，请先运行 web\build_windows.ps1"
}

$installDirectory = Join-Path $env:LOCALAPPDATA "Programs\KeyboardStatistics"
$application = Join-Path $installDirectory "KeyboardStatistics.exe"
$dataFile = Join-Path $env:APPDATA "KeyboardStatistics\activity.db"
$legacyDataFile = Join-Path $PSScriptRoot "web\data\activity.db"

if (Get-Process -Name KeyboardStatistics -ErrorAction SilentlyContinue) {
    throw "请先从托盘菜单退出键盘统计，再重新运行安装脚本。"
}

New-Item -ItemType Directory -Path $installDirectory -Force | Out-Null
Copy-Item -LiteralPath $package -Destination $application -Force
if (-not (Test-Path -LiteralPath $dataFile) -and (Test-Path -LiteralPath $legacyDataFile)) {
    & $application --migrate-from $legacyDataFile
    if ($LASTEXITCODE -ne 0) {
        throw "迁移现有统计数据失败，退出代码 $LASTEXITCODE"
    }
}

$runKey = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey("Software\Microsoft\Windows\CurrentVersion\Run")
try {
    $runCommand = [char]34 + $application + [char]34 + " --startup"
    $runKey.SetValue("KeyboardStatistics", $runCommand, [Microsoft.Win32.RegistryValueKind]::String)
}
finally {
    $runKey.Dispose()
}

$programsDirectory = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
New-Item -ItemType Directory -Path $programsDirectory -Force | Out-Null
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $programsDirectory "键盘统计.lnk"))
$shortcut.TargetPath = $application
$shortcut.WorkingDirectory = $installDirectory
$shortcut.IconLocation = "$application,0"
$shortcut.Save()

Start-Process -FilePath $application -ArgumentList "--startup" -WindowStyle Hidden
Write-Host "键盘统计已安装，已加入当前用户的开机启动并开始记录。"
