$CustomUpxPath = $env:FAULTLINE_UPX

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Build = Join-Path $Root 'build'
$Dist = Join-Path $Root 'dist'
$Generated = Join-Path $Build 'generated'

New-Item -ItemType Directory -Force $Build, $Dist, $Generated | Out-Null

$Gcc = (Get-Command gcc -ErrorAction Stop).Source
$Gxx = (Get-Command g++ -ErrorAction Stop).Source
$Python = (Get-Command python -ErrorAction Stop).Source
$OfficialUpx = (Get-Command upx -ErrorAction Stop).Source
if ([string]::IsNullOrWhiteSpace($CustomUpxPath)) {
    throw 'FAULTLINE_UPX must point to the project-local custom packer'
}
$PackUpx = (Resolve-Path $CustomUpxPath -ErrorAction Stop).Path

$StageSource = Join-Path $Generated 'stage.c'
& $Python (Join-Path $PSScriptRoot 'patch_stage_expected.py') `
    (Join-Path $Root 'src\stage.c') $StageSource
if ($LASTEXITCODE -ne 0) { throw 'failed to generate stage source' }

$StageDll = Join-Path $Build 'stage.dll'
& $Gcc -Os -s -shared -fno-ident -fno-asynchronous-unwind-tables `
    '-Wl,--dynamicbase' '-Wl,--nxcompat' '-Wl,--kill-at' `
    -o $StageDll $StageSource
if ($LASTEXITCODE -ne 0) { throw 'failed to build stage.dll' }

& $Python (Join-Path $PSScriptRoot 'make_payload.py') $StageDll `
    (Join-Path $Root 'src\payload_blob.h') `
    --manifest (Join-Path $Dist 'manifest.json')
if ($LASTEXITCODE -ne 0) { throw 'failed to generate encrypted payload' }

$Loader = Join-Path $Build 'loader.exe'
$LoaderArgs = @('-std=c++11', '-Os', '-s', '-fno-ident', '-fno-exceptions', '-fno-rtti')
$LoaderArgs += @(
    '-Wl,--dynamicbase',
    '-Wl,--nxcompat',
    '-o',
    $Loader,
    (Join-Path $Root 'src\loader.cpp')
)
& $Gxx @LoaderArgs
if ($LASTEXITCODE -ne 0) { throw 'failed to build loader.exe' }

$Challenge = Join-Path $Dist 'challenge.exe'
Copy-Item -Force $Loader $Challenge
& $PackUpx --best --lzma --force $Challenge
if ($LASTEXITCODE -ne 0) { throw 'UPX packing failed' }

$Decoy = Join-Path $Dist 'challenge-unpacked-decoy.exe'
Copy-Item -Force $Challenge $Decoy
& $OfficialUpx -d --force $Decoy
if ($LASTEXITCODE -ne 0) { throw 'UPX demonstration unpack failed' }

Copy-Item -Force $StageDll (Join-Path $Dist 'stage.dll')
Write-Host "Built $Challenge"
