param([switch]$SkipBuild)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$dist = Join-Path $root 'dist'
$staging = Join-Path $root '.package-staging'
if (-not $SkipBuild) { & (Join-Path $root 'build.ps1') -Clean }
$exe = Join-Path $root 'build\PakUnpacker.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw 'PakUnpacker.exe is missing. Run build.ps1 first.' }
foreach ($target in @($dist, $staging)) {
    if (Test-Path -LiteralPath $target) {
        $resolvedRoot = [System.IO.Path]::GetFullPath($root)
        $resolvedTarget = [System.IO.Path]::GetFullPath($target)
        if (-not $resolvedTarget.StartsWith($resolvedRoot, [System.StringComparison]::OrdinalIgnoreCase)) { throw "Refusing to remove $resolvedTarget" }
        Remove-Item -LiteralPath $target -Recurse -Force
    }
}
$player = Join-Path $staging 'PakUnpacker_player'
$organizer = Join-Path $staging 'PakUnpacker_organizer'
New-Item -ItemType Directory -Path $player, $organizer, $dist -Force | Out-Null
Copy-Item -LiteralPath $exe -Destination $player
Copy-Item -LiteralPath (Join-Path $root 'assets\flag.png.pak') -Destination $player
Copy-Item -LiteralPath (Join-Path $root 'src') -Destination $organizer -Recurse
Copy-Item -LiteralPath (Join-Path $root 'scripts') -Destination $organizer -Recurse
Copy-Item -LiteralPath (Join-Path $root 'assets') -Destination $organizer -Recurse
foreach ($file in @('build.ps1','package.ps1','challenge.txt','README.md','README_ORGANIZER.md','WRITEUP.md')) {
    Copy-Item -LiteralPath (Join-Path $root $file) -Destination $organizer
}
Copy-Item -LiteralPath $exe -Destination $organizer
Copy-Item -LiteralPath (Join-Path $root 'build\PakUnpacker.map') -Destination $organizer
Compress-Archive -LiteralPath $player -DestinationPath (Join-Path $dist 'PakUnpacker_player.zip') -CompressionLevel Optimal
Compress-Archive -LiteralPath $organizer -DestinationPath (Join-Path $dist 'PakUnpacker_organizer.zip') -CompressionLevel Optimal
Copy-Item -LiteralPath $player -Destination $dist -Recurse
Remove-Item -LiteralPath $staging -Recurse -Force
Write-Host "Packages written to: $dist"
