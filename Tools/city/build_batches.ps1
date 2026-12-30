# Import and place every planned cell of an area that is not in the map yet, a batch at a time.
# The editor is restarted between batches because imports make Windows grow its page file on C:.
param([string]$Area = 'east_village', [string]$Map = 'EastVillage', [int]$Size = 40)
$r = Split-Path (Split-Path $PSScriptRoot)
$ue = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries"
$py = "$ue\ThirdParty\Python3\3.13\Win64\python.exe"
$enc = New-Object Text.UTF8Encoding $false
$log = "$r\Saved\placed_$Area.txt"
$done = @(if (Test-Path $log) { Get-Content $log })
$cells = @(Get-ChildItem "$r\SourceData\areas\$Area\plan" -Filter cell_*.json | ForEach-Object { $_.BaseName.Substring(5) } | Where-Object { $done -notcontains $_ } |
    Sort-Object { $p = $_ -split '_'; [Math]::Max([Math]::Abs([int]$p[0]), [Math]::Abs([int]$p[1])) })
"to do: $($cells.Count) cells"
$quit = "$r\Content\Python\city\save_quit.py"
for ($b = 0; $b -lt $cells.Count; $b += $Size) {
    if (Get-Process Wow, WowClassic, UnrealEditor -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
    if ((Get-PSDrive D).Free / 1GB -lt 200) { 'STOP: D: is below 200 GB'; exit 6 }
    $part = $cells[$b..([Math]::Min($b + $Size, $cells.Count) - 1)]
    $list = ($part | ForEach-Object { '[' + ($_ -replace '_', ',') + ']' }) -join ','
    [IO.File]::WriteAllText("$r\Saved\city.json", "{`"area`":`"$Area`",`"map`":`"/Game/Maps/$Map`",`"cells`":[$list]}", $enc)
    $p = Start-Process "$ue\Win64\UnrealEditor.exe" -ArgumentList "$r\EscapeNewYork.uproject", "/Game/Maps/$Map", "-ZenDataPath=$($r.Replace('\','/'))/DerivedDataCache/Zen", '-nosplash' -WindowStyle Minimized -PassThru
    $o = powershell -NoProfile -File "$PSScriptRoot\ue.ps1" -Scripts 'city\city_import.py,city\city_level.py' | Out-String
    $o.Trim()
    & $py -I "$r\Tools\mcp.py" run $quit | Out-Null
    if (-not $p.WaitForExit(240000)) { 'STOP: the editor did not close'; exit 7 }
    if ($o -match 'saved True' -and $o -match 'imported \d+ of') { Add-Content $log $part -Encoding ascii } else { 'STOP: batch failed'; exit 8 }
    Start-Sleep 6
    "batch done, {0} of {1} | C {2:N1} GB | D {3:N0} GB" -f [Math]::Min($b + $Size, $cells.Count), $cells.Count, ((Get-PSDrive C).Free / 1GB), ((Get-PSDrive D).Free / 1GB)
}
'all cells placed'
