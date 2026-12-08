$ErrorActionPreference = "Stop"
$projectDir = $PSScriptRoot
$dist = Join-Path $projectDir "dist\week1"
$exe = Join-Path $dist "player\KanYiDao.exe"
if (-not (Test-Path -LiteralPath $exe)) { throw "Run build.ps1 first" }
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
function Write-Package([string]$Name, [string[]]$Entries) {
    $archivePath = Join-Path $dist $Name
    $stream = [System.IO.File]::Open($archivePath, [System.IO.FileMode]::Create)
    $archive = [System.IO.Compression.ZipArchive]::new($stream, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($entry in $Entries) {
            $item = Get-Item -LiteralPath (Join-Path $projectDir $entry)
            $files = if ($item.PSIsContainer) { Get-ChildItem -LiteralPath $item.FullName -Recurse -File } else { @($item) }
            foreach ($file in $files) {
                if ($file.Extension -eq '.pyc' -or $file.FullName -match '[\\/]__pycache__[\\/]') { continue }
                $relative = $file.FullName.Substring($projectDir.Length + 1).Replace('\','/')
                if ($relative.StartsWith('dist/week1/player/')) { $relative = $relative.Substring(11) }
                [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $file.FullName, $relative, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
            }
        }
    } finally { $archive.Dispose(); $stream.Dispose() }
}
Write-Package '拼刀刀_选手附件.zip' @('dist\week1\player\KanYiDao.exe','dist\week1\player\README.txt')
Write-Package '拼刀刀_服务端.zip' @('server','docs\DEPLOY.md')
Write-Package '拼刀刀_出题人源码.zip' @('client','server','organizer','tests','docs','README.md','build.ps1','package.ps1','.gitignore')
Get-ChildItem -LiteralPath $dist -Filter '*.zip' | Select-Object Name,Length
