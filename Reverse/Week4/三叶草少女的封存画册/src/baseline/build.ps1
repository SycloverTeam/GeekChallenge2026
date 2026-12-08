param(
    [switch]$Clean
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $root 'src'
$build = Join-Path $root 'build'
$nativeWorkspace = $null
$nativeRoot = $root

if ($Clean -and (Test-Path -LiteralPath $build)) {
    $resolvedRoot = [System.IO.Path]::GetFullPath($root)
    $resolvedBuild = [System.IO.Path]::GetFullPath($build)
    if (-not $resolvedBuild.StartsWith($resolvedRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to clean a path outside the project: $resolvedBuild"
    }
    Remove-Item -LiteralPath $resolvedBuild -Recurse -Force
}
New-Item -ItemType Directory -Path $build -Force | Out-Null

# Some ml64.exe releases still fail to open source files through Unicode paths.
if ($root -match '[^\x00-\x7f]') {
    $nativeWorkspace = Join-Path ([System.IO.Path]::GetTempPath()) `
        ('PakUnpackerNative_' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $nativeWorkspace -Force | Out-Null
    Copy-Item -LiteralPath $src -Destination $nativeWorkspace -Recurse
    $nativeRoot = $nativeWorkspace
}

$nativeSrc = Join-Path $nativeRoot 'src'
$nativeBuild = Join-Path $nativeRoot 'build'
New-Item -ItemType Directory -Path $nativeBuild -Force | Out-Null

$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (-not (Test-Path -LiteralPath $vswhere)) {
    throw 'Visual Studio Installer (vswhere.exe) was not found.'
}
$vsPath = & $vswhere -latest -products * `
    -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) {
    throw 'A Visual Studio installation with the x64 C++ toolchain was not found.'
}
$vcvars = Join-Path $vsPath 'VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $vcvars)) {
    throw "vcvars64.bat was not found under $vsPath"
}

function Quote-Cmd([string]$Value) { return '"' + $Value + '"' }

$cppFlags = @(
    '/nologo', '/std:c++20', '/O2', '/Ob1', '/Oi', '/Gy', '/Gw', '/EHsc',
    '/W4', '/DWIN32', '/D_WINDOWS', '/DNDEBUG', '/D_CRT_SECURE_NO_WARNINGS',
    '/MT', '/c'
) -join ' '

$obj = @('aes', 'anti_debug', 'crt_init', 'main', 'pak_data') | ForEach-Object {
    Join-Path $nativeBuild ("$_.obj")
}
$commands = @(
    ('call {0} >nul' -f (Quote-Cmd $vcvars)),
    ('ml64 /nologo /c /Fo{0} {1}' -f (Quote-Cmd (Join-Path $nativeBuild 'obfuscation.obj')), (Quote-Cmd (Join-Path $nativeSrc 'obfuscation.asm')))
)
foreach ($name in @('aes', 'anti_debug', 'crt_init', 'main', 'pak_data')) {
    $commands += ('cl {0} {1} /Fo{2}' -f $cppFlags, (Quote-Cmd (Join-Path $nativeSrc ("$name.cpp"))), (Quote-Cmd (Join-Path $nativeBuild ("$name.obj"))))
}
$commands += ('link /nologo /INCREMENTAL:NO /SUBSYSTEM:CONSOLE /MACHINE:X64 /DYNAMICBASE /NXCOMPAT /HIGHENTROPYVA /OPT:REF /OPT:ICF /INCLUDE:g_init_table /EXPORT:PakUnpacker_KeyReady /MAP:{0} /MAPINFO:EXPORTS /OUT:{1} {2}' -f (Quote-Cmd (Join-Path $nativeBuild 'PakUnpacker.map')), (Quote-Cmd (Join-Path $nativeBuild 'PakUnpacker.exe')), (($obj + (Join-Path $nativeBuild 'obfuscation.obj') | ForEach-Object { Quote-Cmd $_ }) -join ' '))

try {
    & $env:ComSpec /d /s /c ($commands -join ' && ')
    if ($LASTEXITCODE -ne 0) { throw "Native build failed with exit code $LASTEXITCODE" }
} finally {
    if ($nativeWorkspace) {
        foreach ($artifact in @('PakUnpacker.exe', 'PakUnpacker.map', 'PakUnpacker.lib', 'PakUnpacker.exp')) {
            $source = Join-Path $nativeBuild $artifact
            if (Test-Path -LiteralPath $source) { Copy-Item -LiteralPath $source -Destination $build -Force }
        }
        Remove-Item -LiteralPath $nativeWorkspace -Recurse -Force
    }
}

Write-Host "Built: $(Join-Path $build 'PakUnpacker.exe')"
