param(
    [string]$Source = 'E:\tools\upx-devel\upx-devel'
)

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Source = (Resolve-Path $Source -ErrorAction Stop).Path
$PatchedSource = Join-Path $Root 'build\upx-custom-src-preoep'
$BuildDir = Join-Path $Root 'build\upx-custom-build-preoep'
$Output = Join-Path $Root 'build\faultline-upx.exe'

if (!(Test-Path (Join-Path $Source 'vendor\ucl') -PathType Container)) {
    throw 'UPX source tree is missing vendor/ucl'
}
if (!(Get-ChildItem (Join-Path $Source 'vendor\ucl') -Recurse -File -ErrorAction SilentlyContinue)) {
    throw 'UPX vendor/ucl is empty; obtain a recursive clone or initialize the vendor submodules'
}

if (!(Test-Path $PatchedSource)) {
    Copy-Item -Recurse -Force $Source $PatchedSource
}

& (Get-Command python -ErrorAction Stop).Source `
    (Join-Path $PSScriptRoot 'patch_upx_runtime.py') $PatchedSource
if ($LASTEXITCODE -ne 0) { throw 'failed to patch UPX runtime loader' }

cmake -S $PatchedSource -B $BuildDir
if ($LASTEXITCODE -ne 0) { throw 'failed to configure custom UPX' }
cmake --build $BuildDir --config Release
if ($LASTEXITCODE -ne 0) { throw 'failed to build custom UPX' }

$BuiltUpx = Get-ChildItem $BuildDir -Recurse -Filter upx.exe |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if (!$BuiltUpx) { throw 'custom upx.exe was not found in the CMake build directory' }
Copy-Item -Force $BuiltUpx.FullName $Output
Write-Host "Built $Output"
