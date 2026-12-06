# Builds the Windows x64 desktop app: frontend, native inference libraries, frozen API, then the NSIS installer.
# Run from a Visual Studio developer shell (x64) with the Vulkan SDK installed; see BUILDING.md.
# -SkipNative reuses the libraries already built by scripts/build-native.ps1 (CI restores them from a cache).
# -Cpu builds without Vulkan, for machines and CI runners without a GPU; the result only runs with MUSIC_RECS_ALLOW_CPU=1.
param(
    [switch]$SkipNative,
    [switch]$Cpu
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"

function Invoke-Step([string]$Description, [scriptblock]$Command) {
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Description failed" }
}

Push-Location (Join-Path $Root "frontend")
try { Invoke-Step "Building the frontend" { npm run build } } finally { Pop-Location }

if (-not $SkipNative) {
    & (Join-Path $PSScriptRoot "build-native.ps1") -Python $Python -Cpu:$Cpu
}

Push-Location (Join-Path $Root "api")
try { Invoke-Step "Freezing the API" { & $Python -m PyInstaller --noconfirm music-recs-api.spec } } finally { Pop-Location }

Push-Location (Join-Path $Root "frontend")
try { Invoke-Step "Building the installer" { npm run tauri:build:windows } } finally { Pop-Location }

Write-Host "Installer: $(Join-Path $Root 'frontend\src-tauri\target\x86_64-pc-windows-msvc\release\bundle\nsis')"
