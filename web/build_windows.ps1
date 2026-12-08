$ErrorActionPreference = "Stop"
$webDirectory = $PSScriptRoot
$projectDirectory = Split-Path -Parent $webDirectory
$installerDirectory = Join-Path $projectDirectory "installers"
$buildDirectory = Join-Path $installerDirectory "build"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

Push-Location $webDirectory
try {
    npm run build
    if ($LASTEXITCODE -ne 0) {
        throw "网页构建失败，退出代码 $LASTEXITCODE"
    }

    py -3.13 -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller 安装失败，退出代码 $LASTEXITCODE"
    }

    New-Item -ItemType Directory -Path $buildDirectory -Force | Out-Null
    $arguments = @(
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "KeyboardStatistics",
        "--icon", (Join-Path $webDirectory "app.ico"),
        "--add-data", "$(Join-Path $webDirectory 'dist');dist",
        "--add-data", "$(Join-Path $webDirectory 'app.ico');.",
        "--paths", ".",
        "--distpath", $installerDirectory,
        "--workpath", (Join-Path $buildDirectory "pyinstaller"),
        "--specpath", $buildDirectory,
        "recorder.py"
    )
    py -3.13 -m PyInstaller @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Windows 程序打包失败，退出代码 $LASTEXITCODE"
    }

    Write-Host "已生成 $installerDirectory\KeyboardStatistics.exe"
}
finally {
    Pop-Location
}
