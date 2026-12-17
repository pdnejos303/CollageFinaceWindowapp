<#
.SYNOPSIS
    Builds SPVC Smart Receipt with PyInstaller (onedir) and compiles the Windows installer with Inno Setup.
.DESCRIPTION
    Single source of truth for the build lives in installer\ (spec, version template, setup.iss).
    The version given by -Version is used for the PyInstaller exe resource (SPVC_VERSION env var,
    rendered by the spec) and for the installer (ISCC /DMyAppVersion=...).
    Output: SPVC_SmartReceipt_Setup_v<Version>.exe at the project root (single installer EXE).
.PARAMETER Version
    Application version, format X.Y.Z (default 2.0.0).
.PARAMETER InstallDeps
    Install or verify dependencies from requirements.txt before building.
.PARAMETER SkipInstaller
    Skip Inno Setup compilation and only build the PyInstaller dist folder.
.PARAMETER KeepIntermediate
    Keep intermediate build\ and dist\ folders after the installer .exe is created.
#>
param(
    [string]$Version = "2.0.0",
    [switch]$InstallDeps,
    [switch]$SkipInstaller,
    [switch]$KeepIntermediate
)

$ErrorActionPreference = "Stop"
$InstallerDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $InstallerDir
Set-Location $ProjectRoot

$AppName = "SPVC_Smart_Receipt"
$DistApp = Join-Path "dist" $AppName
$ExePath = Join-Path $DistApp "$AppName.exe"

if ($Version -notmatch '^\d+\.\d+\.\d+$') {
    Write-Error "Invalid -Version '$Version'. Expected format X.Y.Z (e.g. 2.0.0)."
    exit 1
}

Write-Host "=== SPVC Smart Receipt Build Pipeline (v$Version) ===" -ForegroundColor Cyan

# 1. Verify Python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Error "Python was not found in PATH. Please install Python 3.10+ and try again."
    exit 1
}
$pyVersion = & python --version 2>&1
Write-Host "[1/4] Using $pyVersion" -ForegroundColor Green

# 2. Verify / Install Dependencies & PyInstaller
if ($InstallDeps) {
    Write-Host "[2/4] Installing dependencies from requirements.txt..." -ForegroundColor Yellow
    & python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& python -m PyInstaller --version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[2/4] PyInstaller not found. Installing pyinstaller..." -ForegroundColor Yellow
    & python -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    $piVer = & python -m PyInstaller --version 2>&1
    Write-Host "[2/4] PyInstaller $piVer is ready." -ForegroundColor Green
}

# 3. Run PyInstaller (onedir)
Write-Host "[3/4] Building application bundle with PyInstaller..." -ForegroundColor Yellow
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path $DistApp) { Remove-Item -Recurse -Force $DistApp }

$env:SPVC_VERSION = $Version
& python -m PyInstaller --clean --noconfirm --distpath "dist" --workpath "build" "installer\CollegeFinanceGodApp.spec"
if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller build failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

if (-not (Test-Path $ExePath)) {
    Write-Error "Expected output $ExePath was not produced."
    exit 1
}
Write-Host "[3/4] PyInstaller build succeeded: $ExePath" -ForegroundColor Green

if ($SkipInstaller) {
    Write-Host "[4/4] Skipping Inno Setup compilation (-SkipInstaller)." -ForegroundColor Cyan
    exit 0
}

# 4. Locate ISCC.exe and compile installer
$isccCandidates = @(
    (Get-Command ISCC.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
) | Where-Object { $_ -and (Test-Path $_) }

$isccPath = $isccCandidates | Select-Object -First 1

if (-not $isccPath) {
    Write-Warning "Inno Setup 6 (ISCC.exe) was not found on this machine."
    Write-Host "The portable/app bundle is ready at: $DistApp\" -ForegroundColor Yellow
    Write-Host "To compile the Windows Setup .exe, install Inno Setup 6:" -ForegroundColor Yellow
    Write-Host "  winget install JRSoftware.InnoSetup" -ForegroundColor White
    Write-Host "  or download from https://jrsoftware.org/isdl.php" -ForegroundColor White
    Write-Host "Then re-run: .\installer\build.ps1" -ForegroundColor White
    exit 0
}

Write-Host "[4/4] Compiling Windows installer with $isccPath..." -ForegroundColor Yellow
# Remove any older installer EXE(s) at the project root so only one installer EXE exists
Get-ChildItem -Path $ProjectRoot -Filter "SPVC_SmartReceipt_Setup*.exe" -File -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
& $isccPath "/DMyAppVersion=$Version" "installer\setup.iss"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Inno Setup compilation failed with exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

$installerExe = Get-ChildItem -Path (Join-Path $ProjectRoot "SPVC_SmartReceipt_Setup_v$Version.exe") -ErrorAction SilentlyContinue | Select-Object -First 1
if ($installerExe) {
    if (-not $KeepIntermediate) {
        if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
        if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
    }
    $sizeMB = [math]::Round($installerExe.Length / 1MB, 2)
    Write-Host "=== Build Complete ===" -ForegroundColor Green
    Write-Host "Installer (Root): $($installerExe.FullName) ($sizeMB MB)" -ForegroundColor Green
} else {
    Write-Error "Expected installer SPVC_SmartReceipt_Setup_v$Version.exe at project root was not produced."
    exit 1
}
