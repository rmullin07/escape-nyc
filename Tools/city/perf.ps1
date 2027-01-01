# Run the map as a standalone game, record every frame, then summarise speed and memory.
# perf.ps1 -Map EastVillage [-Shots "600,1500"]   Shots make a second kind of run: pictures, not timings.
param([string]$Map = 'EastVillage', [int]$Frames = 2400, [string]$Shots = '', [string]$Extra = '', [switch]$Packaged, [string]$Size = '2560x1080')
$sx, $sy = $Size -split 'x'                             # the owner's screen; older results in PROGRESS.md were at 1920x1080
$r = Split-Path (Split-Path $PSScriptRoot)
if (Get-Process Wow, WowClassic, UnrealEditor -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
if ((Get-PSDrive C).Free / 1GB -lt 11) { 'STOP: C: has less than 11 GB'; exit 5 }
$exe = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
$saved = "$env:LOCALAPPDATA\UnrealEngine\5.9\Saved"
$a = @("$r\EscapeNewYork.uproject", "/Game/Maps/$Map", '-game', '-windowed', "-ResX=$sx", "-ResY=$sy", '-NoSplash', "-ZenDataPath=$($r.Replace('\','/'))/DerivedDataCache/Zen",
    '-log=CityPerf.log', "-csvCaptureFrames=$Frames", '-ExecCmds="t.MaxFPS 0,r.VSync 0,DisableAllScreenMessages,Ghost"')
if ($Packaged) {                                    # the build made by RunUAT BuildCookRun, in Saved\StagedBuilds
    $w = "$r\Saved\StagedBuilds\Windows"
    if ($env:ENY_BUILD) { $w = $env:ENY_BUILD }      # another build, to compare under the same conditions
    $exe = "$w\Engine\Binaries\Win64\UnrealGame.exe"
    if (-not (Test-Path $exe)) { 'no packaged build found'; exit 4 }
    $saved = "$w\Engine\Saved"
    $a = @("$w\EscapeNewYork\EscapeNewYork.uproject") + ($a | Select-Object -Skip 1 | Where-Object { $_ -ne '-game' -and $_ -notlike '-ZenDataPath*' })
}
if ($Shots) { $a += '-csvExecCmds="' + (($Shots -split ',' | ForEach-Object { "${_}:HighResShot $Size" }) -join ',') + '"' }
if ($Extra) { $a += $Extra }
$start = Get-Date
$p = Start-Process $exe -ArgumentList $a -PassThru
[int64]$ram = 0; $vram = 0; $csv = $null
for ($i = 0; $i -lt 260; $i++) {
    Start-Sleep 1
    $p.Refresh(); if ($p.HasExited) { "game exited early, code $($p.ExitCode)"; break }
    $ram = [Math]::Max([int64]$ram, [int64]$p.WorkingSet64)
    if ($i % 2 -eq 0) { $v = [int]((nvidia-smi --query-gpu=memory.used "--format=csv,noheader,nounits") -join ''); $vram = [Math]::Max($vram, $v) }
    if ((Test-Path "$saved\Logs\CityPerf.log") -and (Select-String -Path "$saved\Logs\CityPerf.log" -Pattern 'Capture Ended|CSV finalize|Capture Stop' -Quiet -ErrorAction SilentlyContinue)) { Start-Sleep 4; break }
}
if (-not $p.HasExited) { Stop-Process -Id $p.Id; $p.WaitForExit() }
$csv = Get-ChildItem "$saved\Profiling" -Recurse -Filter *.csv | Where-Object { $_.LastWriteTime -gt $start } | Sort-Object LastWriteTime | Select-Object -Last 1
"peak memory {0:N1} GB | peak video memory in use on the card {1} MB | C: {2:N1} GB" -f ($ram / 1GB), $vram, ((Get-PSDrive C).Free / 1GB)
if ($csv) {
    $py = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
    & $py -I "$PSScriptRoot\perf_read.py" $csv.FullName
} else { 'no frame record found' }
if ($Shots) { Get-ChildItem "$saved", "$r\Saved" -Recurse -Filter 'HighresScreenshot*.png' -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } | ForEach-Object { $_.FullName } }
