# Make a packaged test build in Saved\StagedBuilds (about 5 minutes). Then: perf.ps1 -Packaged
param([string]$Map = 'EastVillage')
$r = Split-Path (Split-Path $PSScriptRoot)
if (Get-Process Wow, WowClassic, UnrealEditor -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
if ((Get-PSDrive C).Free / 1GB -lt 12.6) { 'STOP: C: is low'; exit 5 }
$t = Get-Date
& "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$r\EscapeNewYork.uproject" -noP4 -platform=Win64 -clientconfig=Development -installed -nocompile -nocompileeditor -cook "-map=/Game/Maps/$Map" -stage -pak -iostore -unattended -utf8output "-stagingdirectory=$r\Saved\StagedBuilds" "-AdditionalCookerOptions=-ZenDataPath=$($r.Replace('\','/'))/DerivedDataCache/Zen" |
    Where-Object { $_ -match 'BUILD SUCC|BUILD FAIL|Stage Failed|: Error:|ExitCode=' } | Select-Object -Last 8 | ForEach-Object { $_.Substring(0, [Math]::Min(300, $_.Length)) }
"{0:N0} s | build {1:N2} GB | C {2:N1} GB" -f ((Get-Date) - $t).TotalSeconds, ((Get-ChildItem "$r\Saved\StagedBuilds" -Recurse -File | Measure-Object Length -Sum).Sum / 1GB), ((Get-PSDrive C).Free / 1GB)
