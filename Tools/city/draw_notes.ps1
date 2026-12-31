# Draw the hand-lettered signs and the spray paint of the falling city. All words are invented here.
# Writes SourceAssets\Signs\T_Notes.png (4 x 8 cardboard signs) and T_Spray.png (4 x 8 messages, clear background; the last 8 are the marks of four crews).
# The crews live from a trade or a place: the Tollmen take a toll for crossing their blocks, the Dockhands move goods on the river,
# the Boilermen sell heat and fuel, the Night Market trades after dark.
$head = Get-Content "$PSScriptRoot\draw_signs.ps1" -Raw
$PSRoot2 = $PSScriptRoot
Invoke-Expression ($head.Substring(0, $head.IndexOf('# name | small line')).Replace('$PSScriptRoot', '$PSRoot2'))
$rnd = New-Object Random 23
$notes = 'CASH|ONLY', 'ONE PER|PERSON', 'NO WATER|LEFT', 'NO BATTERIES|NO CANDLES', 'LINE STARTS|HERE', 'BRIDGES|CLOSED', 'NO GAS', 'ATM EMPTY|DO NOT ASK',
    'NO BREAD|NO MILK', 'CLOSED|SORRY', 'WE ARE OUT|OF EVERYTHING', 'CLOSED UNTIL|FURTHER NOTICE', 'WILL TRADE FOR|INSULIN', 'GONE TO MY|SISTERS', '31 YEARS|THANK YOU', 'RICE  BEANS|TRADE ONLY',
    'NO POWER|NO FOOD', 'CANDLES|10 EACH', 'SOUP 5 PM|CHURCH STEPS', 'WATER PUMP|2ND AVE', 'HAVE YOU SEEN|ELENA', 'STAY WARM|KNOCK 3A', 'DOCTOR|4TH FLOOR', 'PHONES|CHARGED 5',
    'NOTHING LEFT|TO TAKE', 'PLEASE|FAMILY INSIDE', 'TOOK THE KIDS|UPTOWN', 'DO NOT DRINK|TAP WATER', 'STILL OPEN|STILL HERE', 'BOIL|EVERYTHING', 'DAD WE ARE|AT ROSAS', 'WOOD WANTED|WILL PAY'
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::White)
for ($i = 0; $i -lt 32; $i++) {
    $x, $y = (($i % 4) * 1024), ([Math]::Floor($i / 4) * 512)
    $paper = ('#b08d62', '#a88458', '#ece8dc', '#b99870', '#e8e2c8')[$rnd.Next(5)]; $ink = ('#141414', '#141414', '#191f3a', '#8c1717')[$rnd.Next(4)]
    $br = New-Object Drawing.SolidBrush ([Draw]::C($paper)); $g.SetClip((Box $x $y 1024 512)); $g.FillRectangle($br, $x, $y, 1024, 512); $br.Dispose()
    if ($paper -notmatch '#e') { $pen = New-Object Drawing.Pen ([Drawing.Color]::FromArgb(26, 60, 40, 20)), 5; for ($k = 0; $k -lt 44; $k++) { $g.DrawLine($pen, $x + 24 * $k, $y, $x + 24 * $k, $y + 512) }; $pen.Dispose() }
    $l = $notes[$i] -split '\|'; $h = 420 / $l.Count
    for ($k = 0; $k -lt $l.Count; $k++) {
        $st = $g.Save(); $g.TranslateTransform($x + 512, $y + 256); $g.RotateTransform($rnd.Next(-3, 4)); $g.TranslateTransform(-$x - 512, -$y - 256)
        $w = [Math]::Min(900, 95 * $l[$k].Length + 120)
        Put-Text $g $l[$k] ('PermanentMarker', 'PermanentMarker', 'SedgwickAveDisplay')[$i % 3] (Box ($x + 512 - $w / 2 + $rnd.Next(-20, 20)) ($y + 50 + $h * $k) $w ($h * .78)) $ink $ink (3 + $rnd.Next(8)) $true
        $g.Restore($st)
    }
    foreach ($q in @(20, 40), @(880, 30)) { $br = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(150, 205, 196, 160)); $g.FillRectangle($br, $x + $q[0], $y + $q[1] - 40, 120, 60); $br.Dispose() }
    $g.ResetClip()
}
[Draw]::Weather($b, 1024, 512, .9); $b.Save("$out\T_Notes.png"); $g.Dispose(); $b.Dispose()
$says = 'NO WAY OUT', 'THEY SEALED|US IN', 'WHO IS LEFT', 'LOOTED', 'NOTHING|LEFT', 'KEEP OUT', 'WE ARE|STILL HERE', 'NO MORE|RULES', 'EAT FIRST|ASK LATER', 'HELP', 'THE RIVER|IS MINED', 'WHERE IS|THE ARMY',
    'GO HOME', 'WATER', 'LIARS', 'DAY 40', 'DAY 112', 'TRADE HERE', 'NOBODY IS|COMING', 'TAKEN', 'STAY OFF|THIS BLOCK', 'PAY OR WALK', 'WATCHED', 'X',
    'TOLLMEN', 'PAY THE|TOLL', 'DOCKHANDS', 'DOCKHANDS|MOVE IT', 'BOILERMEN', 'HEAT COSTS', 'NIGHT|MARKET', 'NM AFTER|DARK'
$col = '#101010', '#a3161a', '#e6e4dc', '#101010', '#c9591a'; $crew = '#d8a413', '#1f4f9a', '#c4301c', '#3d8a4a'
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::Transparent)
for ($i = 0; $i -lt 32; $i++) {
    $x, $y = (($i % 4) * 1024), ([Math]::Floor($i / 4) * 512); $c = if ($i -ge 24) { $crew[[Math]::Floor(($i - 24) / 2)] } else { $col[$rnd.Next(5)] }
    $g.SetClip((Box $x $y 1024 512)); $st = $g.Save(); $g.TranslateTransform($x + 512, $y + 256); $g.RotateTransform($rnd.Next(-6, 5)); $g.TranslateTransform(-$x - 512, -$y - 256)
    $l = $says[$i] -split '\|'; $h = 370 / $l.Count
    for ($k = 0; $k -lt $l.Count; $k++) {
        $w = [Math]::Min(860, 130 * $l[$k].Length + 60); $bx = Box ($x + 512 - $w / 2) ($y + 50 + $h * $k) $w ($h * .72)
        # soft overspray first, then the line itself, then runs of paint
        foreach ($s in 46, 34, 22) { $p = [Draw]::Fit($l[$k], $f['PermanentMarker'], $bx, $true); $q = [Draw]::C($c); $pen = New-Object Drawing.Pen ([Drawing.Color]::FromArgb(24, $q.R, $q.G, $q.B)), $s; $pen.LineJoin = 'Round'; $g.DrawPath($pen, $p); $pen.Dispose(); $p.Dispose() }
        Put-Text $g $l[$k] 'PermanentMarker' $bx $c $c 9 $true
        $pen = New-Object Drawing.Pen ([Draw]::C($c)), 6; for ($m = 0; $m -lt 5; $m++) { $q = $bx.X + 30 + $rnd.Next([int]$w - 50); $g.DrawLine($pen, $q, $bx.Y + $bx.Height * .7, $q, $bx.Y + $bx.Height + 10 + $rnd.Next(70)) }; $pen.Dispose()
    }
    $g.Restore($st); $g.ResetClip()
}
$b.Save("$out\T_Spray.png"); $g.Dispose(); $b.Dispose()
"notes $($notes.Count), messages $($says.Count)"
