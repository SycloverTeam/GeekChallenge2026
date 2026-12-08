$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Challenge = Join-Path $Root 'dist\challenge.exe'
$Decoy = Join-Path $Root 'dist\challenge-unpacked-decoy.exe'
$Flag = 'SYC{UPX_St4g3_F4ult_L1n3_32}'
$Manifest = Get-Content (Join-Path $Root 'dist\manifest.json') | ConvertFrom-Json
$StageKey = $Manifest.stage_key

if (!(Test-Path $Challenge) -or !(Test-Path $Decoy)) {
    throw 'build artifacts are missing; run scripts\build.ps1 first'
}

$PackedText = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($Challenge))
foreach ($forbidden in @('FLTLINE2', 'FLTLINEFIX', 'PEAUX01', 'stage integrity failure',
                          'stage key rejected')) {
    if ($PackedText.Contains($forbidden)) {
        throw "player binary contains forbidden diagnostic marker: $forbidden"
    }
}

& $Challenge $StageKey $Flag
if ($LASTEXITCODE -ne 0) { throw 'packed challenge did not accept the real flag' }

& $Challenge $StageKey 'SYC{definitely_wrong_payload}'
if ($LASTEXITCODE -ne 5) { throw 'packed challenge did not reject a wrong flag' }

$DecoyOutput = & $Decoy $StageKey $Flag | Out-String
$DecoyExitCode = $LASTEXITCODE
if ($DecoyExitCode -ne 2 -or $DecoyOutput -notmatch '(?m)^validation failed\s*$') {
    throw 'ordinary upx -d output did not fail with the generic validation message'
}

$WrongKeyOutput = & $Challenge '0000' $Flag | Out-String
$WrongKeyExitCode = $LASTEXITCODE
if ($WrongKeyExitCode -ne 2 -or $WrongKeyOutput -notmatch '(?m)^validation failed\s*$') {
    throw 'packed challenge did not reject a wrong stage key generically'
}

Write-Host 'Verification passed.'
exit 0
