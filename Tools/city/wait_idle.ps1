# Wait until nobody has touched the keyboard or mouse for a while, so a test window never opens in someone's face.
# wait_idle.ps1 [-Minutes 3] [-Limit 90]    Ends with code 1 when the limit (minutes) passes first.
param([double]$Minutes = 3, [double]$Limit = 90)
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class Idle { [StructLayout(LayoutKind.Sequential)] struct L { public uint s; public uint t; } [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref L l); public static double Seconds() { L l = new L(); l.s = 8; GetLastInputInfo(ref l); return unchecked((uint)Environment.TickCount - l.t) / 1000.0; } }'
$t = Get-Date
while ([Idle]::Seconds() -lt $Minutes * 60) { if (((Get-Date) - $t).TotalMinutes -gt $Limit) { 'STOP: someone is using the PC'; exit 1 }; Start-Sleep 5 }
"nobody at the PC for $([Math]::Round([Idle]::Seconds() / 60, 1)) minutes"