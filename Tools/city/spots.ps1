# Photograph the packaged game from the spots in Saved\spots.txt at the size of this screen, and time it standing at each one.
# spots.ps1 -Name before [-Extra "r.Something 1"]    Pictures go to Saved\Compare\<Name>_<spot>.png
param([string]$Name = 'test', [string]$Extra = '', [int]$Wait = 330, [string]$Size = '2560x1080', [switch]$Quick, [int]$Eye = 80, [string]$Only = '', [switch]$Dusk, [string]$List = 'spots', [string]$Flags = '')      # -Flags "-stage=80": extra words for the game's command line
# -Quick runs the unpackaged game: for looks only, never for speed. -Eye: how far the eyes sit above the middle of the player (0 for builds before the walker).
$r = Split-Path (Split-Path $PSScriptRoot); $w = "$r\Saved\StagedBuilds\Windows"
if (Get-Process Wow, WowClassic, UnrealEditor, UnrealGame -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
$exe, $proj, $pics = "$w\Engine\Binaries\Win64\UnrealGame.exe", "$w\EscapeNewYork\EscapeNewYork.uproject", $w
if ($Quick) { $exe, $proj, $pics = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe", "$r\EscapeNewYork.uproject", "$r\Saved\Screenshots" }
$out = "$r\Saved\Compare"; New-Item -ItemType Directory $out -Force | Out-Null
$spots = @(Get-Content "$r\Saved\$List.txt" | Where-Object { $_ -and ($_ -match $Only) }); $c = @(); $at = 60
foreach ($s in $spots) { $p = $s -split '\|'; $v = $p[1] -split ' '; $v[2] = [int]$v[2] - $Eye; $c += "${at}:BugItGo $($v -join ' ')"; $at += $Wait; $c += "$($at - 20):HighResShot $Size" }
$env:TEMP = $env:TMP = "$r\Saved\Temp"; if ((Get-PSDrive C).Free / 1GB -lt 12.2) { 'STOP: too little space on C:'; exit 4 }
$x = $Size -split 'x'; $start = Get-Date
$cmds = (@('r.VSync 0', 't.MaxFPS 0', 'DisableAllScreenMessages', 'DestroyAll LevelSequenceActor', 'ViewSelf') + @($Extra -split ',' | Where-Object { $_ })) -join ','
$p = Start-Process $exe -PassThru -ArgumentList $proj, '/Game/Maps/EastVillage', '-windowed', "-ResX=$($x[0])", "-ResY=$($x[1])", '-NoSplash', $(if ($Dusk) { '-dusk' } else { '-day' }), $(if ($Flags) { $Flags } else { '-plain' }), $(if ($Quick) { '-game' } else { '-unattended' }), "-ZenDataPath=$($r.Replace('\','/'))/DerivedDataCache/Zen", "-csvCaptureFrames=$($at + 40)", "-ExecCmds=`"$cmds`"", "-csvExecCmds=`"$($c -join ',')`""
$shots = @()
for ($i = 0; $i -lt 240 -and -not $p.HasExited; $i++) {
    Start-Sleep 1; if ((Get-PSDrive C).Free / 1GB -lt 12.05) { Stop-Process -Id $p.Id -Force; 'GUARD: C: is getting full, stopped'; exit 5 }
    $shots = @(Get-ChildItem $pics -Recurse -Filter 'HighresScreenshot*.png' -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } | Sort-Object LastWriteTime)
    if ($shots.Count -ge $spots.Count) { Start-Sleep 4; break }
}
if (-not $p.HasExited) { Stop-Process -Id $p.Id; $p.WaitForExit() }
for ($i = 0; $i -lt $shots.Count; $i++) { Copy-Item $shots[$i].FullName "$out\${Name}_$(($spots[$i] -split '\|')[0]).png" -Force }
$csv = Get-ChildItem $w -Recurse -Filter *.csv | Where-Object { $_.LastWriteTime -gt $start } | Sort-Object LastWriteTime | Select-Object -Last 1
"$($shots.Count) pictures"
if ($csv -and -not $Quick) { & "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" -I "$PSScriptRoot\perf_read.py" $csv.FullName | Select-Object -First 7 }