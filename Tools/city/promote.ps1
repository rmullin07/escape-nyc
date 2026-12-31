# Make the build in Saved\StagedBuilds the one that "Play Escape New York.bat" opens. Run it only after the build passed its tests.
$r = Split-Path (Split-Path $PSScriptRoot); $a, $b = "$r\Saved\StagedBuilds", "$r\Saved\StagedBuilds_good"
if (-not (Test-Path "$a\Windows\Engine\Binaries\Win64\UnrealGame.exe")) { 'STOP: no build'; exit 4 }
if (Get-Process UnrealGame -ErrorAction SilentlyContinue) { 'STOP: the game is open'; exit 3 }
robocopy $a "${b}_new" /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { "STOP: copy failed ($LASTEXITCODE)"; exit 5 }
if (Test-Path "${b}_old") { Remove-Item "${b}_old" -Recurse -Force }
if (Test-Path $b) { Rename-Item $b 'StagedBuilds_good_old' }
Rename-Item "${b}_new" 'StagedBuilds_good'
"promoted $(Get-Date)"; exit 0
