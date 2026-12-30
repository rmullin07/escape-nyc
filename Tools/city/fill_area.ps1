# Put people, traffic and the test drive into a map after build_batches.ps1. The editor restarts between steps to give memory back.
# fill_area.ps1 -Area lower_east_side -Map EastVillage [-Refill east_village]   Refill: neighbours that lost border cells to this area
param([string]$Area, [string]$Map = 'EastVillage', [string[]]$Refill = @(), [string[]]$Only = @('refill', 'people', 'traffic', 'drive'))
$r = Split-Path (Split-Path $PSScriptRoot)
$ue = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries"
$py = "$ue\ThirdParty\Python3\3.13\Win64\python.exe"
$enc = New-Object Text.UTF8Encoding $false

function Invoke-Step([string]$Name, [string]$For, [string[]]$Cells, [string]$Script, [string]$Part = '0,1') {
    if (Get-Process Wow, WowClassic, UnrealEditor -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is running'; exit 3 }
    $list = ($Cells | ForEach-Object { '[' + ($_ -replace '_', ',') + ']' }) -join ','
    [IO.File]::WriteAllText("$r\Saved\city.json", "{`"area`":`"$For`",`"map`":`"/Game/Maps/$Map`",`"only`":`"props`",`"part`":[$Part],`"cells`":[$list]}", $enc)
    $p = Start-Process "$ue\Win64\UnrealEditor.exe" -ArgumentList "$r\EscapeNewYork.uproject", "/Game/Maps/$Map", "-ZenDataPath=$($r.Replace('\','/'))/DerivedDataCache/Zen", '-nosplash' -WindowStyle Minimized -PassThru
    "== $Name ($For, $($Cells.Count) cells)"
    $o = powershell -NoProfile -File "$PSScriptRoot\ue.ps1" -Scripts $Script | Out-String
    $o.Trim()
    for ($q = 0; $q -lt 15 -and -not $p.HasExited; $q++) { & $py -I "$r\Tools\mcp.py" run "$r\Content\Python\city\save_quit.py" | Out-Null; $null = $p.WaitForExit(20000) }
    if (-not $p.WaitForExit(60000)) { 'STOP: the editor did not close'; exit 7 }
    if ($o -notmatch 'saved True|drive \d+|imported \d+ of') { "STOP: $Name failed"; exit 8 }
    Start-Sleep 6
}
function Get-PeopleKey([string]$For, [string[]]$Cells) {                      # what the placed people depend on
    $h = (Get-FileHash "$r\SourceData\areas\$For\people.json" -Algorithm MD5).Hash
    $h + ' ' + (($Cells | Sort-Object) -join ' ')
}
function Test-Same([string]$For, [string[]]$Cells) {
    $f = "$r\Saved\people_done_$For.txt"
    (Test-Path $f) -and ([IO.File]::ReadAllText($f) -eq (Get-PeopleKey $For $Cells))
}
function Invoke-People([string]$Name, [string]$For, [string[]]$Cells) {      # about 50 cells at a time: thousands of loaded people fill C: and the memory
    $n = [Math]::Max(1, [Math]::Ceiling($Cells.Count / 50))
    for ($k = 0; $k -lt $n; $k++) { Invoke-Step "$Name, part $($k + 1) of $n" $For $Cells 'city\people_place.py' "$k,$n" }
    [IO.File]::WriteAllText("$r\Saved\people_done_$For.txt", (Get-PeopleKey $For $Cells), $enc)
}
function Invoke-Parks([string]$For, [string[]]$Cells) {                       # props again, only where plan_parks.py put a bench or a fence
    $c = @(Get-Content "$r\Saved\parks_$For.txt" -ErrorAction SilentlyContinue | Where-Object { $Cells -contains $_ })
    if ($c.Count) { Invoke-Step 'benches and lawn fences' $For $c 'city\city_level.py' }
}
# -Only props,...: replace trees, cars, signals and paint in finished cells without touching the buildings
$own = @(Get-Content "$r\Saved\placed_$Area.txt")
if ($Only -contains 'taxi') { Invoke-Step 'parked taxi model' $Area $own 'city\taxi_join.py' }
if ($Only -contains 'kit') { Invoke-Step 'bench and fence models' $Area $own 'city\park_kit.py' }
$taken = $own                                       # list the newest neighbour first: each cell belongs to the newest area that built it
foreach ($a in $Refill) {
    $left = @(Get-Content "$r\Saved\placed_$a.txt" | Where-Object { $taken -notcontains $_ })
    $taken += $left
    if ($Only -contains 'ground') { Invoke-Step 'ground of the neighbour' $a $left 'city\city_import.py' }
    if ($Only -contains 'props') { Invoke-Step 'street props of the neighbour' $a $left 'city\city_level.py' }
    if ($Only -contains 'parks') { Invoke-Parks $a $left }
    if ($Only -contains 'refill') {
        if (Test-Same $a $left) { "people of $a`: unchanged, skipped" } else { Invoke-People 'people of the neighbour' $a $left }
    }
}
if ($Only -contains 'ground') { Invoke-Step 'ground' $Area $own 'city\city_import.py' }      # changed ground meshes only
if ($Only -contains 'props') { Invoke-Step 'street props' $Area $own 'city\city_level.py' }
if ($Only -contains 'parks') { Invoke-Parks $Area $own }
if ($Only -contains 'people') { Invoke-People 'people' $Area $own }
if ($Only -contains 'traffic') { Invoke-Step 'traffic' $Area $own 'city\traffic_place.py' }
if ($Only -contains 'water') { Invoke-Step 'rivers' $Area $own 'city\water_place.py' }
if ($Only -contains 'banks') { Invoke-Step 'far banks' $Area $own 'city\banks_place.py' }
if ($Only -contains 'tint' -or (Test-Path "$r\Saved\todo_tint")) { Invoke-Step 'car colours' $Area $own 'city\car_tint.py'; Remove-Item "$r\Saved\todo_tint" -ErrorAction SilentlyContinue }
if ($Only -contains 'drive') { Invoke-Step 'test drive' $Area $own 'city\perf_drive.py' }
'filled'
