# 等待 Docker Hub 登录 -> 推送 432hzrain/phar:latest -> 校验线上 digest 与 www.zip 内容
$ErrorActionPreference = 'Continue'
$img  = '432hzrain/phar:latest'
$repo = '432hzrain/phar'

Write-Host "[*] waiting for docker hub credentials (max 20 min) ..."
$logged = $false
$deadline = (Get-Date).AddMinutes(20)
while ((Get-Date) -lt $deadline) {
    $r = 'https://index.docker.io/v1/' | docker-credential-desktop get 2>&1
    if (($r -join '') -match '"Username"') { $logged = $true; break }
    Start-Sleep -Seconds 3
}
if (-not $logged) { Write-Host "TIMEOUT: no docker hub credential found"; exit 2 }
Write-Host "[+] logged in"

Write-Host "[*] pushing $img ..."
docker push $img 2>&1 | Select-Object -Last 10
if ($LASTEXITCODE -ne 0) { Write-Host "PUSH FAILED (exit $LASTEXITCODE)"; exit 3 }

Write-Host "[*] verifying remote digest ..."
docker inspect $img --format '{{json .RepoDigests}}'

Start-Sleep -Seconds 5
try {
    $t = Invoke-RestMethod -TimeoutSec 25 "https://hub.docker.com/v2/repositories/$repo/tags/latest"
    Write-Host ("[hub] digest    = " + $t.digest)
    Write-Host ("[hub] last_push = " + $t.tag_last_pushed)
} catch { Write-Host "hub api check failed: $($_.Exception.Message)" }

Write-Host "[*] pulling remote digest and checking www.zip ..."
$tmp = Join-Path $env:TEMP ('hubcheck_' + (Get-Random)); New-Item -ItemType Directory -Force -Path $tmp | Out-Null
docker pull $repo 2>&1 | Select-Object -Last 1
docker create --name hubcheck $img | Out-Null
docker cp hubcheck:/var/www/html/www.zip "$tmp\www.zip" | Out-Null
docker rm hubcheck | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::OpenRead("$tmp\www.zip")
$e = $z.Entries | Where-Object Name -eq 'upload.php'
$sr = New-Object IO.StreamReader($e.Open()); $txt = $sr.ReadToEnd(); $sr.Close(); $z.Dispose()
$txt -split "`n" | Select-String -Pattern 'sleep|isPhar|random_bytes'
Write-Host ("[zip] sha256 = " + (Get-FileHash "$tmp\www.zip" -Algorithm SHA256).Hash)
Remove-Item $tmp -Recurse -Force
Write-Host "[DONE]"
