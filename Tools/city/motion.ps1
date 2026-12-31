# Photograph one spot of the packaged game several times in a row, to see how people and cars move.
# motion.ps1 -Name walk -Spot second_ave_shops [-Shots 8] [-Gap 14]    Pictures go to Saved\Compare\<Name>_<n>.png
param([string]$Name = 'motion', [string]$Spot = 'second_ave_shops', [int]$Shots = 8, [int]$Gap = 14, [int]$Wait = 420, [int]$Eye = 80, [switch]$Dusk, [string]$List = 'spots', [string]$Flags = '')      # -Flags "-stage=80": extra words for the game's command line
$r = Split-Path (Split-Path $PSScriptRoot); $w = "$r\Saved\StagedBuilds\Windows"
if (Get-Process Wow, WowClassic, UnrealEditor, UnrealGame -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
$s = @(Get-Content "$r\Saved\$List.txt" | Where-Object { $_ -match "^$Spot\|" })[0]; if (-not $s) { "STOP: no spot called $Spot"; exit 4 }
$v = ($s -split '\|')[1] -split ' '; $v[2] = [int]$v[2] - $Eye; $c = @("60:BugItGo $($v -join ' ')"); $at = 60 + $Wait
for ($i = 0; $i -lt $Shots; $i++) { $c += "${at}:HighResShot 1280x540"; $at += $Gap }
$start = Get-Date
$p = Start-Process "$w\Engine\Binaries\Win64\UnrealGame.exe" -PassThru -ArgumentList "$w\EscapeNewYork\EscapeNewYork.uproject", '/Game/Maps/EastVillage', '-windowed', '-ResX=1280', '-ResY=540', '-NoSplash', $(if ($Dusk) { '-dusk' } else { '-day' }), $(if ($Flags) { $Flags } else { '-plain' }), '-unattended', "-csvCaptureFrames=$($at + 40)", '-ExecCmds="r.VSync 0,t.MaxFPS 60,DisableAllScreenMessages,DestroyAll LevelSequenceActor,ViewSelf"', "-csvExecCmds=`"$($c -join ',')`""
$got = @()
for ($i = 0; $i -lt 400 -and -not $p.HasExited; $i++) {
    Start-Sleep 1
    $got = @(Get-ChildItem $w -Recurse -Filter 'HighresScreenshot*.png' -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } | Sort-Object LastWriteTime)
    if ($got.Count -ge $Shots) { Start-Sleep 2; break }
}
if (-not $p.HasExited) { Stop-Process -Id $p.Id; $p.WaitForExit() }
New-Item -ItemType Directory "$r\Saved\Compare" -Force | Out-Null
for ($i = 0; $i -lt $got.Count; $i++) { Copy-Item $got[$i].FullName "$r\Saved\Compare\${Name}_$i.png" -Force }
"$($got.Count) pictures"