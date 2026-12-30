# Start the editor if needed, wait for it, then run editor scripts in order.
# Stops when C: is close to its 12 GB limit or a game is running.
param([string]$Scripts)
$r = Split-Path (Split-Path $PSScriptRoot)
$ue = Get-ChildItem "$env:USERPROFILE\Epic Games\UE_5.9","C:\Program Files\Epic Games\UE_5.9","D:\Epic Games\UE_5.9" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1 | ForEach-Object { Split-Path $_.FullName }
$py = "$ue\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
if (Get-Process Wow,WowClassic -ErrorAction SilentlyContinue) { 'STOP: a game is running'; exit 3 }
function Test-Port { [bool](Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) }
for ($i = 0; $i -lt 60 -and -not (Test-Port); $i++) { Start-Sleep 5 }
if (-not (Test-Port)) { 'STOP: editor is not listening'; exit 4 }
foreach ($s in $Scripts -split ',') {
    $free = (Get-PSDrive C).Free / 1GB
    if ($free -lt 13.5) { "STOP: C: has {0:N1} GB free" -f $free; exit 5 }
    $t = Get-Date
    for ($i = 0; $i -lt 40; $i++) { $o = & $py -I "$r\Tools\mcp.py" run "$r\Content\Python\$s" | Out-String; if ($o -notmatch '^Not run|Closest registered toolsets') { break }; Start-Sleep 10 }
    "[$s] $($o.Trim())"
    if ($o -match '^\s*\w*(Error|Exception):') { 'STOP: script failed'; exit 6 }
    "   {0:N0} s | C {1:N1} GB | RAM free {2:N1} GB" -f ((Get-Date) - $t).TotalSeconds, ((Get-PSDrive C).Free / 1GB), ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
}