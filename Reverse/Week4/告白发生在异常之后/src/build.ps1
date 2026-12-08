param(
    [switch]$Quick
)

$ErrorActionPreference = "Stop"

$VsWhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path -LiteralPath $VsWhere)) {
    throw "vswhere.exe was not found"
}

$VsRoot = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $VsRoot) {
    throw "No Visual Studio installation with the x64 C++ tools was found"
}

$VcVars = Join-Path $VsRoot "VC\Auxiliary\Build\vcvars64.bat"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BuildDir = Join-Path $Root "build"
$BlockCount = if ($Quick) { 192 } else { 1280 }

$MainObj = Join-Path $BuildDir "main.obj"
$AntiObj = Join-Path $BuildDir "anti_ida.obj"
$FlowerObj = Join-Path $BuildDir "flower.obj"
$LinkExe = Join-Path $BuildDir "challenge.exe"
$LinkMap = Join-Path $BuildDir "challenge.map"
# Windows PowerShell 5.1 may read UTF-8 scripts using the current ANSI code
# page. Construct the Chinese output name from code points so the build stays
# correct on every local code page.
$OutputBase = "ida" + (-join ([char[]](0x5BF9, 0x6297, 0x5F02, 0x5E38, 0x5904, 0x7406)))
$Exe = Join-Path $Root ($OutputBase + ".exe")
$Map = Join-Path $BuildDir ($OutputBase + ".map")

New-Item -ItemType Directory -Force $BuildDir | Out-Null

$Command = 'call "{0}" >nul && ml64.exe /nologo /DANTI_BLOCK_COUNT={1} /Fo"{2}" /c "{3}" && ml64.exe /nologo /Fo"{4}" /c "{5}" && cl.exe /nologo /std:c++17 /EHsc /GR /Od /Ob0 /MD /Fo:"{6}" /Fe:"{7}" "{8}" "{2}" "{4}" /link /INCREMENTAL:NO /OPT:NOREF /OPT:NOICF /SECTION:ANTICODE,ER /MAP:"{9}"' -f `
    $VcVars,
    $BlockCount,
    $AntiObj,
    (Join-Path $Root "anti_ida.asm"),
    $FlowerObj,
    (Join-Path $Root "flower.asm"),
    $MainObj,
    $LinkExe,
    (Join-Path $Root "main.cpp"),
    $LinkMap

& $env:ComSpec /d /s /c $Command
if ($LASTEXITCODE -ne 0) {
    throw "MSVC x64 build failed"
}

Move-Item -LiteralPath $LinkExe -Destination $Exe -Force
Move-Item -LiteralPath $LinkMap -Destination $Map -Force

Get-Item -LiteralPath $Exe, $Map | Select-Object Name, Length, LastWriteTime
