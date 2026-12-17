# Thin wrapper: the real build lives in installer\build.ps1 (single source of truth).
# Usage: .\build.ps1 [-Version 2.0.0] [-InstallDeps] [-SkipInstaller]
& (Join-Path $PSScriptRoot "installer\build.ps1") @args
exit $LASTEXITCODE
