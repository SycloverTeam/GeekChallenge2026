param([string]$Compiler = "gcc")
$ErrorActionPreference = "Stop"
$projectDir = $PSScriptRoot
$outDir = Join-Path $projectDir "dist\week1\player"
$checkDir = Join-Path $projectDir "build\week1"
New-Item -ItemType Directory -Path $outDir, $checkDir -Force | Out-Null
$common = @(
    "-std=c11", "-D_WIN32_WINNT=0x0601", "-DUNICODE", "-D_UNICODE",
    "-finput-charset=UTF-8", "-fexec-charset=UTF-8", "-O0", "-fno-inline",
    "-fno-omit-frame-pointer", "-fno-asynchronous-unwind-tables",
    "-ffunction-sections", "-Wall", "-Wextra"
)
$objects = @()
foreach ($name in @("rules", "storage", "net")) {
    $object = Join-Path $checkDir ($name + ".o")
    & $Compiler @common -c (Join-Path $projectDir ("client\" + $name + ".c")) -o $object
    if ($LASTEXITCODE -ne 0) { throw "Compilation failed: $name" }
    $objects += $object
}
& $Compiler @common -s -mconsole "-Wl,--gc-sections" "-Wl,-Map=$checkDir\client.map" (Join-Path $projectDir "client\main.c") @objects -o (Join-Path $outDir "KanYiDao.exe") -lws2_32 -lshell32
if ($LASTEXITCODE -ne 0) { throw "Client compilation failed" }
& $Compiler @common "-Wl,--gc-sections" (Join-Path $projectDir "tests\client_checks.c") @objects -o (Join-Path $checkDir "client_checks.exe") -lws2_32 -lshell32
if ($LASTEXITCODE -ne 0) { throw "Check runner compilation failed" }
Copy-Item -LiteralPath (Join-Path $projectDir "docs\PLAYER.txt") -Destination (Join-Path $outDir "README.txt") -Force
Write-Output "Built: $outDir\KanYiDao.exe"
