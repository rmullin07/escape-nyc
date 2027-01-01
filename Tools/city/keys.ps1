# A test with real keys: keys.ps1 -At '3390 640 95 -5 20 0' -Do 'shot;W 1500;shot;wait 2000;shot' -Tag name [-Flags '-stage=80']   Pictures only while the game is in front.
param([string]$At, [string]$Do, [string]$Tag = 'keys', [string]$Flags = '-plain', [string]$Extra = '')
$r = Split-Path (Split-Path $PSScriptRoot); $sp="$r\Saved\Compare"; Add-Type -AssemblyName System.Drawing,System.Windows.Forms
Add-Type @"
using System; using System.Runtime.InteropServices;
public class K { [DllImport("user32.dll")] public static extern void keybd_event(byte v, byte s, uint f, UIntPtr e); [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint c, uint t); [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p); [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); [StructLayout(LayoutKind.Sequential)] public struct L { public uint c; public uint t; } [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref L l); public static double Idle() { L l = new L(); l.c = 8; GetLastInputInfo(ref l); return (uint)(Environment.TickCount - (int)l.t) / 1000.0; } }
"@
[K]::SetProcessDPIAware() | Out-Null
if (Get-Process UnrealGame, Wow, WowClassic, UnrealEditor -ErrorAction SilentlyContinue) { 'STOP: a game or the editor is open'; exit 3 }
if ((Get-PSDrive C).Free / 1GB -lt 11) { 'STOP: C: has less than 11 GB'; exit 5 }
if ([K]::Idle() -lt 120) { 'STOP: someone is using the PC'; exit 6 }
$env:TEMP = $env:TMP = "$r\Saved\Temp"
$w="$r\Saved\StagedBuilds\Windows"; Start-Process "$w\Engine\Binaries\Win64\UnrealGame.exe" -ArgumentList "`"$w\EscapeNewYork\EscapeNewYork.uproject`"", "/Game/Maps/EastVillage", "-fullscreen", "-NoSplash", "-csvCaptureFrames=100000", "-ExecCmds=`"r.SetRes 2560x1080wf,t.MaxFPS 60,DisableAllScreenMessages,DestroyAll LevelSequenceActor,ViewSelf$(if ($Extra) { ",$Extra" })`"", $Flags, "-csvExecCmds=`"300:BugItGo $At,330:Walk`""
Start-Sleep 75; $p = @(Get-Process UnrealGame -ErrorAction SilentlyContinue)[0]; if (-not $p) { 'STOP: launcher did not open the game'; exit 4 }
function Test-Front { $q = [uint32]0; [K]::GetWindowThreadProcessId([K]::GetForegroundWindow(), [ref]$q) | Out-Null; $q -eq $p.Id }
function Press([int]$v, [int]$ms) { if (-not (Test-Front)) { "STOP: game not in front"; Stop-Process -Id $p.Id; exit 5 }; $s = [byte][K]::MapVirtualKey($v, 0); [K]::keybd_event($v, $s, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds $ms; [K]::keybd_event($v, $s, 2, [UIntPtr]::Zero) }
function Shot($n) { if (Test-Front) { $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $i = New-Object Drawing.Bitmap $b.Width, $b.Height; $g = [Drawing.Graphics]::FromImage($i); $g.CopyFromScreen(0, 0, 0, 0, $i.Size); $t = New-Object Drawing.Bitmap 960, 405; $h = [Drawing.Graphics]::FromImage($t); $h.DrawImage($i, 0, 0, 960, 405); $t.Save("$sp\key_$n.png"); $g.Dispose(); $h.Dispose(); $i.Dispose(); $t.Dispose(); "shot $n" } }
Remove-Item "$sp\key_*.png" -ErrorAction SilentlyContinue
function Hold([int[]]$vs, [int]$ms) { if (-not (Test-Front)) { "STOP: game not in front"; Stop-Process -Id $p.Id; exit 5 }; foreach ($v in $vs) { [K]::keybd_event($v, [byte][K]::MapVirtualKey($v, 0), 0, [UIntPtr]::Zero) }; Start-Sleep -Milliseconds $ms; foreach ($v in $vs) { [K]::keybd_event($v, [byte][K]::MapVirtualKey($v, 0), 2, [UIntPtr]::Zero) } }
$code = @{ Space = 0x20; Shift = 0x10 }; $n = 0
foreach ($q in $Do -split ';') { $a = $q.Trim() -split ' '
    if ($a[0] -eq 'shot') { Shot $n | Out-Null; $n++ } elseif ($a[0] -eq 'wait') { Start-Sleep -Milliseconds $a[1] }
    else { Hold @($a[0] -split '\+' | ForEach-Object { if ($code[$_]) { $code[$_] } else { [int][char]$_ } }) ([int]$a[1]) } }
Stop-Process -Id $p.Id
$rows = [Math]::Ceiling($n / 2); $b = New-Object Drawing.Bitmap 1920, (405 * $rows); $g = [Drawing.Graphics]::FromImage($b); for ($k = 0; $k -lt $n; $k++) { if (Test-Path "$sp\key_$k.png") { $i = [Drawing.Image]::FromFile("$sp\key_$k.png"); $g.DrawImage($i, 960 * ($k % 2), 405 * [Math]::Floor($k / 2), 960, 405); $i.Dispose() } }; $b.Save("$sp\$Tag.png"); "$n pictures"
