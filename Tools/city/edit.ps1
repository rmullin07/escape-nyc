# Run editor scripts on some cells of the city map in one editor session, then save and close.
# -Keep leaves the editor open for the next call; without it the editor closes at the end.
# edit.ps1 -Area east_village -List dress_east_village -Only dress -Scripts "city\dress_import.py,city\city_level.py"      List: a file of cells in Saved
param([string]$Area, [string]$List, [string]$Only = 'dress', [string]$Scripts, [string]$Map = 'EastVillage', [switch]$Keep, [switch]$Close, [string]$Part = '0,1')      # -Part 0,4: the first of four shares, for scripts that work in shares
$r = Split-Path (Split-Path $PSScriptRoot); $ue = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries"
$open = Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" | Where-Object { $_.CommandLine -match 'EscapeNewYork.uproject' } | Select-Object -First 1
if (Get-Process Wow, WowClassic, UnrealGame -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
$c = (Get-Content "$r\Saved\$List.txt" | Where-Object { $_ } | ForEach-Object { '[' + ($_ -replace '_', ',') + ']' }) -join ','
[IO.File]::WriteAllText("$r\Saved\city.json", "{`"area`":`"$Area`",`"map`":`"/Game/Maps/$Map`",`"only`":`"$Only`",`"part`":[$Part],`"cells`":[$c]}", (New-Object Text.UTF8Encoding $false))
if (-not $open -and (Get-PSDrive C).Free / 1GB -lt 11) { 'STOP: C: has less than 11 GB'; exit 5 }
if ($open) { $p = Get-Process -Id $open.ProcessId } else { $p = Start-Process "$ue\Win64\UnrealEditor.exe" -ArgumentList "$r\EscapeNewYork.uproject", "/Game/Maps/$Map", "-ZenDataPath=$($r.Replace('\','/'))/DerivedDataCache/Zen", '-nosplash' -WindowStyle Minimized -PassThru }
if ($Scripts) { powershell -NoProfile -File "$PSScriptRoot\ue.ps1" -Scripts $Scripts | ForEach-Object { "$_".Substring(0, [Math]::Min(1500, "$_".Length)) } }
if ($Keep) { exit 0 }
for ($q = 0; $q -lt 15 -and -not $p.HasExited; $q++) { & "$ue\ThirdParty\Python3\3.13\Win64\python.exe" -I "$r\Tools\mcp.py" run "$r\Content\Python\city\save_quit.py" | Out-Null; $null = $p.WaitForExit(20000) }
if ($p.HasExited) { 'editor closed' } else { 'STOP: the editor did not close' }