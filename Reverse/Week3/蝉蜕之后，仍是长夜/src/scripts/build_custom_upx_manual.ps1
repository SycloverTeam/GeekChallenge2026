param(
    [string]$Source = 'E:\tools\upx-devel\upx-devel',
    [switch]$Stock
)

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Source = (Resolve-Path $Source -ErrorAction Stop).Path
$TempSource = Join-Path $env:TEMP 'faultline-upx-manual-src'
$TempBuild = Join-Path $env:TEMP 'faultline-upx-manual-build'
$OutputName = if ($Stock) { 'build\upx-5.2.1-stock.exe' } else { 'build\faultline-upx.exe' }
$Output = Join-Path $Root $OutputName
$Compat = Join-Path $PSScriptRoot 'upx_legacy_stdlib_compat.h'
$Clang = 'C:\Program Files\LLVM\bin\clang.exe'
$Clangxx = 'C:\Program Files\LLVM\bin\clang++.exe'
$Sysroot = 'E:/BaiduNetdiskDownload/MinGW'

foreach ($path in @($Clang, $Clangxx, $Compat)) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "required build input is missing: $path"
    }
}
foreach ($vendor in @('ucl', 'zlib', 'lzma-sdk')) {
    $path = Join-Path $Source "vendor\$vendor"
    if (!(Get-ChildItem $path -Recurse -File -ErrorAction SilentlyContinue)) {
        throw "UPX vendor/$vendor is empty; obtain the vendor submodule first"
    }
}

if (Test-Path $TempSource) { Remove-Item -Recurse -Force $TempSource }
if (Test-Path $TempBuild) { Remove-Item -Recurse -Force $TempBuild }
Copy-Item -Recurse -Force $Source $TempSource
New-Item -ItemType Directory -Force $TempBuild | Out-Null

if (!$Stock) {
    & (Get-Command python -ErrorAction Stop).Source `
        (Join-Path $PSScriptRoot 'patch_upx_runtime.py') $TempSource
    if ($LASTEXITCODE -ne 0) { throw 'failed to patch UPX runtime loader' }
}

$Common = @(
    '--target=i686-w64-windows-gnu',
    "--sysroot=$Sysroot",
    '-D__USE_MINGW_ANSI_STDIO=0',
    '-DWIN32_LEAN_AND_MEAN',
    '-D_CRT_NONSTDC_NO_DEPRECATE',
    '-D_CRT_NONSTDC_NO_WARNINGS',
    '-D_CRT_SECURE_NO_DEPRECATE',
    '-D_CRT_SECURE_NO_WARNINGS',
    '-D_SCL_SECURE_NO_DEPRECATE',
    '-D_SCL_SECURE_NO_WARNINGS',
    '-DDOCTEST_CONFIG_DISABLE=1',
    '-O2',
    '-DNDEBUG',
    '-fno-delete-null-pointer-checks',
    '-fno-strict-aliasing',
    '-fno-strict-overflow',
    '-funsigned-char',
    '-fno-vectorize',
    '-idirafter',
    'E:/BaiduNetdiskDownload/MinGW/lib/gcc/mingw32/6.3.0/include',
    '-idirafter',
    'E:/BaiduNetdiskDownload/MinGW/lib/gcc/mingw32/6.3.0/include-fixed',
    '-w'
)

$Objects = [System.Collections.Generic.List[string]]::new()
$index = 0
function Compile-One {
    param(
        [string]$Compiler,
        [string]$InputFile,
        [string[]]$Extra
    )

    $script:index++
    $object = Join-Path $TempBuild ('obj-{0:D3}.obj' -f $script:index)
    & $Compiler @Common @Extra -c $InputFile -o $object
    if ($LASTEXITCODE -ne 0) { throw "compile failed: $InputFile" }
    $script:Objects.Add($object)
}

$uclArgs = @(
    '-std=gnu11',
    '-I' + (Join-Path $TempSource 'vendor\ucl\include'),
    '-I' + (Join-Path $TempSource 'vendor\ucl')
)
Get-ChildItem (Join-Path $TempSource 'vendor\ucl\src') -Filter *.c |
    Sort-Object Name | ForEach-Object { Compile-One $Clang $_.FullName $uclArgs }

$zlibArgs = @(
    '-std=gnu11',
    '-DHAVE_UNISTD_H=1',
    '-DHAVE_VSNPRINTF=1',
    '-I' + (Join-Path $TempSource 'vendor\zlib')
)
Get-ChildItem (Join-Path $TempSource 'vendor\zlib') -Filter *.c |
    Sort-Object Name | ForEach-Object { Compile-One $Clang $_.FullName $zlibArgs }

$cppArgs = @(
    '-std=gnu++17',
    '-include',
    $Compat,
    '-I' + (Join-Path $TempSource 'vendor')
)
$cppSources = @(Get-ChildItem (Join-Path $TempSource 'src') -Filter *.cpp)
$cppSources += Get-ChildItem (Join-Path $TempSource 'src') -Directory |
    Where-Object { $_.Name -match '^[cfu]' } |
    ForEach-Object { Get-ChildItem $_.FullName -Filter *.cpp }
$cppSources | Sort-Object FullName |
    ForEach-Object { Compile-One $Clangxx $_.FullName $cppArgs }

$linkArgs = @(
    '--target=i686-w64-windows-gnu',
    "--sysroot=$Sysroot",
    '-O2'
)
$linkArgs += $Objects
$linkArgs += @(
    '-o',
    $Output,
    '-lkernel32',
    '-luser32',
    '-lgdi32',
    '-lwinspool',
    '-lshell32',
    '-lole32',
    '-loleaut32',
    '-luuid',
    '-lcomdlg32',
    '-ladvapi32'
)
& $Clangxx @linkArgs
if ($LASTEXITCODE -ne 0) { throw 'failed to link custom UPX' }

& $Output --version
if ($LASTEXITCODE -ne 0) { throw 'custom UPX executable failed its smoke test' }
Write-Host "Built $Output"
