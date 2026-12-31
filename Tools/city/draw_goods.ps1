# Draw the labels of everything on the shop shelves (Tools\city\goods.txt). Writes SourceAssets\Signs\T_Goods.png, 4096 x 4096:
# 8 x 8 cells of 512 x 480, in each the front (352 wide) and the back panel (160 wide). Cells 60-63: price tags, lottery tickets, screens.
# The last 256 lines are plain colours, 64 x 64 each: two rows for the bodies, two for the caps.
$head = Get-Content "$PSScriptRoot\draw_signs.ps1" -Raw
$PSRoot2 = $PSScriptRoot
Invoke-Expression ($head.Substring(0, $head.IndexOf('# name | small line')).Replace('$PSScriptRoot', '$PSRoot2'))
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::Black)
$g.PixelOffsetMode = 'HighQuality'
$rnd = New-Object Random 11
function Br($c) { New-Object Drawing.SolidBrush ([Draw]::C($c)) }
function Tint($c, $k) { $q = [Draw]::C($c); $m = if ($k -gt 0) { 255 } else { 0 }; $a = [Math]::Abs($k); '#{0:x2}{1:x2}{2:x2}' -f [int]($q.R + ($m - $q.R) * $a), [int]($q.G + ($m - $q.G) * $a), [int]($q.B + ($m - $q.B) * $a) }
function Fill($c, $x, $y, $w, $h) { $q = Br $c; $g.FillRectangle($q, [single]$x, [single]$y, [single]$w, [single]$h); $q.Dispose() }
function Oval($c, $x, $y, $w, $h) { $q = Br $c; $g.FillEllipse($q, [single]($x - $w / 2), [single]($y - $h / 2), [single]$w, [single]$h); $q.Dispose() }
# a round thing with light from the upper left
function Ball($c, $x, $y, $w, $h) {
    $p = New-Object Drawing.Drawing2D.GraphicsPath; $p.AddEllipse([single]($x - $w / 2), [single]($y - $h / 2), [single]$w, [single]$h)
    $q = New-Object Drawing.Drawing2D.PathGradientBrush $p; $q.CenterPoint = New-Object Drawing.PointF ([single]($x - $w * .18)), ([single]($y - $h * .22))
    $q.CenterColor = [Draw]::C((Tint $c .45)); $q.SurroundColors = @([Draw]::C((Tint $c -.32))); $g.FillPath($q, $p); $q.Dispose(); $p.Dispose()
}
function Shape($c, $pts) { $q = Br $c; $a = New-Object 'Drawing.PointF[]' ($pts.Count / 2); for ($i = 0; $i -lt $a.Length; $i++) { $a[$i] = New-Object Drawing.PointF ([single]$pts[2 * $i]), ([single]$pts[2 * $i + 1]) }; $g.FillClosedCurve($q, $a, 'Winding', .35); $q.Dispose() }
function Star($c, $x, $y, $r, $n, $in) { $q = Br $c; $a = New-Object 'Drawing.PointF[]' (2 * $n); for ($i = 0; $i -lt 2 * $n; $i++) { $k = if ($i % 2) { $r * $in } else { $r }; $t = [Math]::PI * $i / $n - [Math]::PI / 2; $a[$i] = New-Object Drawing.PointF ([single]($x + $k * [Math]::Cos($t))), ([single]($y + $k * [Math]::Sin($t))) }; $g.FillPolygon($q, $a); $q.Dispose() }
function Leaf($c, $x, $y, $s, $turn) { $m = $g.Transform; $g.TranslateTransform([single]$x, [single]$y); $g.RotateTransform([single]$turn); Shape $c @(0, (-$s), ($s * .42), (-$s * .2), 0, $s, (-$s * .42), (-$s * .2)); $pen = New-Object Drawing.Pen ([Draw]::C((Tint $c .35))), ([single]($s * .06)); $g.DrawLine($pen, [single]0, [single](-$s * .8), [single]0, [single]($s * .8)); $pen.Dispose(); $g.Transform = $m }
function Motif($k, $x, $y, $s, $acc) {
    switch ($k) {
        'bowl' { Oval '#00000030' $x ($y + $s * .42) ($s * 1.5) ($s * .3); $q = Br '#f7f7f5'; $g.FillPie($q, [single]($x - $s * .8), [single]($y - $s * .65), [single]($s * 1.6), [single]($s * 1.15), 0, 180); $q.Dispose(); Oval '#dedbd3' $x ($y - $s * .08) ($s * 1.6) ($s * .5); Oval '#f3e6c4' $x ($y - $s * .06) ($s * 1.45) ($s * .4)
            for ($i = 0; $i -lt 26; $i++) { $t = $rnd.NextDouble() * 6.28; $r = [Math]::Sqrt($rnd.NextDouble()); Ball '#c9811f' ($x + $r * [Math]::Cos($t) * $s * .62) ($y - $s * .07 + $r * [Math]::Sin($t) * $s * .15) ($s * .2) ($s * .12) } }
        'tomato' { Ball '#cf2a18' ($x - $s * .3) ($y + $s * .08) ($s * .95) ($s * .85); Ball '#d8321c' ($x + $s * .36) ($y + $s * .14) ($s * .82) ($s * .74); foreach ($a in 0, 72, 144, 216, 288) { Leaf '#2f7a2b' ($x - $s * .3 + $s * .14 * [Math]::Sin($a / 57.3)) ($y - $s * .27 - $s * .05 * [Math]::Cos($a / 57.3)) ($s * .17) $a } }
        'leaf' { Leaf '#3f8a35' ($x - $s * .26) $y ($s * .55) -32; Leaf '#58a046' ($x + $s * .26) ($y + $s * .04) ($s * .5) 34; Leaf '#2f6f2c' $x ($y - $s * .08) ($s * .6) 2 }
        'chip' { for ($i = 0; $i -lt 9; $i++) { $a = $x + ($rnd.NextDouble() - .5) * $s * 1.5; $c = $y + ($rnd.NextDouble() - .5) * $s * .7; $m = $g.Transform; $g.TranslateTransform([single]$a, [single]$c); $g.RotateTransform([single]($rnd.Next(-60, 60))); Ball '#e6ac3a' 0 0 ($s * .68) ($s * .46); $pen = New-Object Drawing.Pen ([Draw]::C('#c98a24')), ([single]($s * .02)); foreach ($e in -.1, 0, .1) { $g.DrawArc($pen, [single](-$s * .28), [single]($s * ($e - .16)), [single]($s * .56), [single]($s * .3), 200, 140) }; $pen.Dispose(); $g.Transform = $m } }
        'bean' { for ($i = 0; $i -lt 22; $i++) { $c = if ($acc -match '^#14') { '#2a1d1c' } else { '#d9b56b' }; Ball $c ($x + ($rnd.NextDouble() - .5) * $s * 1.7) ($y + ($rnd.NextDouble() - .5) * $s * .7) ($s * .3) ($s * .21) } }
        'cracker' { foreach ($o in @(-.4, .06), @(.38, .12), @(0, -.1)) { $m = $g.Transform; $g.TranslateTransform([single]($x + $o[0] * $s), [single]($y + $o[1] * $s)); $g.RotateTransform([single]($o[0] * 30)); Fill '#d9a450' (-$s * .36) (-$s * .36) ($s * .72) ($s * .72); Fill '#edc983' (-$s * .33) (-$s * .33) ($s * .66) ($s * .66); foreach ($i in -1, 0, 1) { foreach ($j in -1, 0, 1) { Oval '#b98038' ($i * $s * .2) ($j * $s * .2) ($s * .05) ($s * .05) } }; $g.Transform = $m } }
        'noodle' { for ($i = 0; $i -lt 30; $i++) { $pen = New-Object Drawing.Pen ([Draw]::C((Tint '#e9bb55' (($i % 5 - 2) * .12)))), ([single]($s * .045)); $u = $x + ($i - 15) * $s * .05; $g.DrawBezier($pen, [single]$u, [single]($y - $s), [single]($u + $s * .1), [single]($y - $s * .3), [single]($x - ($u - $x)), [single]($y + $s * .2), [single]($x - ($u - $x) * 1.1), [single]($y + $s)); $pen.Dispose() } }
        'cookie' { foreach ($o in @(-.36, .1, .85), @(.4, .14, .8), @(0, -.14, .9)) { Ball '#c98a45' ($x + $o[0] * $s) ($y + $o[1] * $s) ($s * $o[2]) ($s * $o[2] * .86); for ($i = 0; $i -lt 8; $i++) { Oval '#4a2412' ($x + $o[0] * $s + ($rnd.NextDouble() - .5) * $s * .55) ($y + $o[1] * $s + ($rnd.NextDouble() - .5) * $s * .5) ($s * .1) ($s * .08) } } }
        'peanut' { foreach ($o in -.34, .34) { $m = $g.Transform; $g.TranslateTransform([single]($x + $o * $s), [single]$y); $g.RotateTransform([single]($o * 70)); Ball '#c98f48' 0 (-$s * .22) ($s * .42) ($s * .5); Ball '#d29a52' 0 ($s * .2) ($s * .48) ($s * .54); $g.Transform = $m } }
        'berry' { foreach ($o in @(-.34, .08), @(.34, .1), @(0, -.12)) { $u = $x + $o[0] * $s; $w = $y + $o[1] * $s; Ball '#c21a35' $u $w ($s * .62) ($s * .66); for ($i = 0; $i -lt 9; $i++) { Oval '#f2cf74' ($u + ($i % 3 - 1) * $s * .16) ($w + ([Math]::Floor($i / 3) - 1) * $s * .16) ($s * .03) ($s * .045) }; Leaf '#2f7a2b' ($u - $s * .08) ($w - $s * .32) ($s * .16) -60; Leaf '#2f7a2b' ($u + $s * .08) ($w - $s * .32) ($s * .16) 60 } }
        'fish' { Shape '#c9d6dd' @(($x - $s * .8), $y, ($x - $s * .2), ($y - $s * .3), ($x + $s * .5), ($y - $s * .05), ($x + $s * .85), ($y - $s * .3), ($x + $s * .8), ($y + $s * .3), ($x + $s * .5), ($y + $s * .05), ($x - $s * .2), ($y + $s * .3)); Oval '#1a2a36' ($x - $s * .5) ($y - $s * .06) ($s * .08) ($s * .08) }
        'lemon' { Ball '#f3d21c' ($x - $s * .25) $y ($s * .95) ($s * .74); Oval '#f8efb0' ($x + $s * .38) ($y + $s * .12) ($s * .7) ($s * .7); for ($i = 0; $i -lt 8; $i++) { $q = Br '#efc91a'; $g.FillPie($q, [single]($x + $s * .09), [single]($y - $s * .17), [single]($s * .58), [single]($s * .58), [single]($i * 45 + 4), 37); $q.Dispose() }; Leaf '#2f7a2b' ($x - $s * .5) ($y - $s * .36) ($s * .24) -50 }
        'orange' { Ball '#f08a12' ($x - $s * .25) $y ($s * .92) ($s * .88); Oval '#fbe0b0' ($x + $s * .38) ($y + $s * .12) ($s * .74) ($s * .74); for ($i = 0; $i -lt 8; $i++) { $q = Br '#f09a1e'; $g.FillPie($q, [single]($x + $s * .07), [single]($y - $s * .19), [single]($s * .62), [single]($s * .62), [single]($i * 45 + 4), 37); $q.Dispose() }; Leaf '#2f7a2b' ($x - $s * .3) ($y - $s * .5) ($s * .24) 60 }
        'drop' { Shape $acc @($x, ($y - $s * .75), ($x + $s * .42), ($y + $s * .2), $x, ($y + $s * .6), ($x - $s * .42), ($y + $s * .2)); Oval '#ffffff90' ($x - $s * .14) ($y + $s * .16) ($s * .16) ($s * .3) }
        'wave' { foreach ($e in 0, 1) { $c = if ($e) { $acc } else { Tint $acc -.2 }; Shape $c @(($x - $s * 2.2), ($y + $s * (.1 + .16 * $e)), ($x - $s * .7), ($y - $s * (.26 - .16 * $e)), ($x + $s * .7), ($y + $s * (.2 + .16 * $e)), ($x + $s * 2.2), ($y - $s * (.2 - .16 * $e)), ($x + $s * 2.2), ($y + $s * (.05 + .16 * $e)), ($x + $s * .7), ($y + $s * (.38 + .16 * $e)), ($x - $s * .7), ($y + $s * (.0 + .16 * $e)), ($x - $s * 2.2), ($y + $s * (.32 + .16 * $e))) } }
        'star' { Star $acc $x $y ($s * .62) 5 .4 }
        'sun' { Star $acc $x $y ($s * .72) 14 .66; Ball '#f7c91c' $x $y ($s * .78) ($s * .78) }
        'cross' { Fill $acc ($x - $s * .16) ($y - $s * .5) ($s * .32) $s; Fill $acc ($x - $s * .5) ($y - $s * .16) $s ($s * .32) }
        'tooth' { Shape '#ffffff' @(($x - $s * .4), ($y - $s * .3), $x, ($y - $s * .22), ($x + $s * .4), ($y - $s * .3), ($x + $s * .3), ($y + $s * .2), ($x + $s * .16), ($y + $s * .5), $x, ($y + $s * .15), ($x - $s * .16), ($y + $s * .5), ($x - $s * .3), ($y + $s * .2)) }
        'cow' { foreach ($o in @(-.6, -.2, .5, .34), @(.3, -.32, .62, .3), @(-.1, .3, .7, .32), @(.75, .2, .4, .4)) { Shape '#24211f' @(($x + ($o[0] - $o[2] / 2) * $s), ($y + $o[1] * $s), ($x + $o[0] * $s), ($y + ($o[1] - $o[3] / 2) * $s), ($x + ($o[0] + $o[2] / 2) * $s), ($y + ($o[1] + .06) * $s), ($x + ($o[0] - .06) * $s), ($y + ($o[1] + $o[3] / 2) * $s)) } }
        'bubbles' { $cs = '#f4d21c', '#e8412a', '#3fae49', '#2b8fd6', '#a24bc0', '#f58a1c'; for ($i = 0; $i -lt 22; $i++) { $r = $s * (.18 + .16 * $rnd.NextDouble()); Ball $cs[$i % 6] ($x + ($rnd.NextDouble() - .5) * $s * 1.7) ($y + ($rnd.NextDouble() - .5) * $s * .8) $r $r } }
    }
}
$list = Get-Content "$PSScriptRoot\goods.txt" -Encoding UTF8 | Where-Object { $_ -and $_ -notmatch '^#' }
$k = 0
foreach ($line in $list) {
    $group, $shape, $w, $h, $t, $brand, $name, $note, $bg, $acc, $ink, $font, $motif, $style, $body, $cap = $line -split '\|'
    $fw = [double]$w; $fh = [double]$h                 # how large the front really is: round things show a little more than half
    if ($shape -in 'can', 'soda', 'pill', 'pet', 'jar', 'bottle') { $fw = [Math]::PI * $fw * .5 }
    if ($shape -eq 'can' -or $shape -eq 'soda') { $fh *= .93 }; if ($shape -eq 'jar') { $fh *= .56 }; if ($shape -eq 'pill') { $fh *= .66 }; if ($shape -eq 'pet') { $fh *= .30 }; if ($shape -in 'bottle', 'flask') { $fh *= .56 }
    $H = 480.0; $W = $H * $fw / $fh
    $ox = 512 * ($k % 8); $oy = 480 * [Math]::Floor($k / 8)
    $g.ResetTransform(); $g.SetClip((Box $ox $oy 512 480)); Fill $bg $ox $oy 512 480
    # front
    $g.SetClip((Box $ox $oy 352 480)); $g.TranslateTransform([single]$ox, [single]$oy); $g.ScaleTransform([single](352 / $W), 1)
    $q = New-Object Drawing.Drawing2D.LinearGradientBrush (Box 0 -2 $W ($H + 4)), ([Draw]::C((Tint $bg .10))), ([Draw]::C((Tint $bg -.10))), 90.0; $g.FillRectangle($q, [single]0, [single]0, [single]$W, [single]$H); $q.Dispose()
    $s = [Math]::Min($W, $H); $cx = $W / 2; $inkOn = $ink
    switch ($style) {
        'band' {
            Motif $motif $cx ($H * .74) ([Math]::Min($W * .42, $H * .3)) $acc
            Fill $acc 0 ($H * .39) $W ($H * .15); Put-Text $g $name 'BebasNeue' (Box ($W * .06) ($H * .42) ($W * .88) ($H * .09)) $(if ([Draw]::C($acc).GetBrightness() -gt .6) { '#1c1a18' } else { '#ffffff' })
            Put-Text $g $brand $font (Box ($W * .07) ($H * .08) ($W * .86) ($H * .25)) $ink (Tint $bg -.45) 5
            Put-Text $g $note 'Overpass' (Box ($W * .25) ($H * .945) ($W * .5) ($H * .028)) $ink }
        'half' {
            Fill $acc 0 ($H * .5) $W ($H * .5); Motif $motif ($W * .5) ($H * .82) ([Math]::Min($W * .3, $H * .24)) $bg
            Put-Text $g $brand $font (Box ($W * .1) ($H * .1) ($W * .8) ($H * .3)) $ink; Oval '#c9a24a' $cx ($H * .5) ($H * .13) ($H * .13)
            Put-Text $g $name 'OldStandard' (Box ($W * .12) ($H * .57) ($W * .76) ($H * .085)) $bg; Put-Text $g $note 'Overpass' (Box ($W * .3) ($H * .945) ($W * .4) ($H * .03)) $bg }
        'burst' {
            Star (Tint $bg .18) $cx ($H * .5) ($H * .95) 22 .72; Motif $motif $cx ($H * .72) ([Math]::Min($W * .5, $H * .3)) $acc
            Put-Text $g $brand $font (Box ($W * .06) ($H * .12) ($W * .88) ($H * .24)) $ink (Tint $bg -.6) 9; $m = $g.Transform; $g.TranslateTransform([single]$cx, [single]($H * .455)); $g.RotateTransform(-4)
            Fill $acc (-$W * .46) (-$H * .05) ($W * .92) ($H * .1); Put-Text $g $name 'BebasNeue' (Box (-$W * .42) (-$H * .034) ($W * .84) ($H * .068)) $(if ([Draw]::C($acc).GetBrightness() -gt .55) { '#1c1a18' } else { '#ffffff' }); $g.Transform = $m
            Put-Text $g $note 'Overpass' (Box ($W * .25) ($H * .93) ($W * .5) ($H * .028)) $ink }
        'tall' {
            Motif $motif $cx ($H * .73) ([Math]::Min($W * .4, $H * .2)) $acc; Fill $acc 0 0 $W ($H * .05); Fill $acc 0 ($H * .95) $W ($H * .05)
            Put-Text $g $brand $font (Box ($W * .09) ($H * .1) ($W * .82) ($H * .16)) $ink; Fill $acc ($W * .2) ($H * .3) ($W * .6) 4
            Put-Text $g $name 'BebasNeue' (Box ($W * .09) ($H * .345) ($W * .82) ($H * .11)) $ink; Put-Text $g $note 'Overpass' (Box ($W * .15) ($H * .49) ($W * .7) ($H * .035)) $ink }
        'slim' {
            Fill $acc 0 ($H * .8) $W ($H * .2); Put-Text $g $brand $font (Box ($W * .04) ($H * .14) ($W * .52) ($H * .52)) $ink; Put-Text $g $name 'BebasNeue' (Box ($W * .6) ($H * .2) ($W * .36) ($H * .24)) $ink
            Put-Text $g $note 'Overpass' (Box ($W * .6) ($H * .52) ($W * .36) ($H * .14)) $ink; if ($motif -notin 'none', 'fish') { Motif $motif ($W * .5) ($H * .42) ($H * .22) $acc } }
        'soda' {
            Motif $motif $cx ($H * .7) ([Math]::Min($W * .5, $H * .24)) $acc; Put-Text $g $brand $font (Box ($W * .05) ($H * .16) ($W * .9) ($H * .3)) $ink
            Put-Text $g $name 'BebasNeue' (Box ($W * .22) ($H * .5) ($W * .56) ($H * .065)) $ink; Put-Text $g $note 'Overpass' (Box ($W * .36) ($H * .93) ($W * .28) ($H * .025)) $ink }
        'label' {
            Fill $acc 0 0 $W ($H * .06); Fill $acc 0 ($H * .94) $W ($H * .06); if ($motif -eq 'wave') { Motif 'wave' $cx ($H * .76) ($H * .4) (Tint $bg .3) } else { Motif $motif ($W * .84) ($H * .66) ($H * .3) $acc }
            Put-Text $g $brand $font (Box ($W * .06) ($H * .16) ($W * .88) ($H * .38)) $ink; Put-Text $g $name 'BebasNeue' (Box ($W * .1) ($H * .62) ($W * .56) ($H * .15)) $ink; Put-Text $g $note 'Overpass' (Box ($W * .2) ($H * .84) ($W * .4) ($H * .05)) $ink }
        'drug' {
            Shape $acc @((-$W * .1), ($H * .74), ($W * .4), ($H * .8), ($W * 1.1), ($H * .56), ($W * 1.1), ($H * 1.1), (-$W * .1), ($H * 1.1)); if ($motif -ne 'none') { Motif $motif ($W * .82) ($H * .55) ([Math]::Min($W, $H) * .26) $acc }
            Put-Text $g $brand $font (Box ($W * .06) ($H * .09) ($W * .86) ($H * .25)) $ink; $m = $g.Transform; Put-Text $g $name 'BebasNeue' (Box ($W * .06) ($H * .42) ($W * .6) ($H * .15)) $ink
            Put-Text $g $note 'Overpass' (Box ($W * .06) ($H * .87) ($W * .6) ($H * .06)) $(if ([Draw]::C($acc).GetBrightness() -gt .6) { '#1c1a18' } else { '#ffffff' }) }
    }
    # back panel: facts, small print, bar code
    $g.ResetTransform(); $x = $ox + 352; $g.SetClip((Box $x $oy 160 480)); Fill $bg $x $oy 160 480
    Fill '#f7f7f3' ($x + 14) ($oy + 40) 132 232; $pen = New-Object Drawing.Pen ([Drawing.Color]::Black), 2; $g.DrawRectangle($pen, $x + 16, $oy + 42, 128, 228); $pen.Dispose()
    Put-Text $g $(if ($group -eq 'drug') { 'Drug Facts' } else { 'Nutrition Facts' }) 'Overpass' (Box ($x + 22) ($oy + 48) 116 20) '#000000'; Fill '#000000' ($x + 20) ($oy + 72) 120 6
    for ($i = 0; $i -lt 11; $i++) { $y = $oy + 88 + 16 * $i; Fill '#3a3a38' ($x + 22) $y ($rnd.Next(34, 78)) 5; Fill '#3a3a38' ($x + 122) $y 16 5; Fill '#9a9a96' ($x + 20) ($y + 10) 120 1 }
    for ($i = 0; $i -lt 7; $i++) { Fill $ink ($x + 18) ($oy + 292 + 11 * $i) ($rnd.Next(84, 124)) 3 }
    Fill '#ffffff' ($x + 26) ($oy + 384) 108 66; $u = $x + 34; while ($u -lt $x + 124) { $z = $rnd.Next(1, 4); Fill '#000000' $u ($oy + 390) $z 48; $u += $z + $rnd.Next(1, 4) }
    # plain colours
    $g.ResetClip(); $px = 64 * ($k % 64)
    Fill $body $px 3840 64 128; Fill $cap $px 3968 64 128
    $k++
}
$g.ResetClip()
# price tags: 2 cells of 4 x 4
for ($i = 0; $i -lt 32; $i++) {
    $x = 512 * (4 + [Math]::Floor($i / 16)) + 128 * ($i % 4); $y = 480 * 7 + 120 * ([Math]::Floor($i / 4) % 4); $sale = $i % 5 -eq 3
    Fill $(if ($sale) { '#ffd91c' } else { '#fbfaf5' }) $x $y 128 120; Fill $(if ($sale) { '#c4201f' } else { '#dcdad2' }) $x $y 128 26
    if ($sale) { Put-Text $g 'SALE' 'Anton' (Box ($x + 30) ($y + 4) 68 18) '#ffffff' } else { Fill '#55534e' ($x + 8) ($y + 7) ($rnd.Next(50, 100)) 5; Fill '#55534e' ($x + 8) ($y + 16) ($rnd.Next(30, 70)) 4 }
    Put-Text $g ('{0}.{1}9' -f $rnd.Next(1, 9), (4, 7, 9, 2, 8)[$rnd.Next(0, 5)]) 'BebasNeue' (Box ($x + 10) ($y + 34) 108 56) $(if ($sale) { '#c4201f' } else { '#161513' })
    $u = $x + 12; while ($u -lt $x + 84) { $z = $rnd.Next(1, 3); Fill '#1a1a1a' $u ($y + 98) $z 14; $u += $z + $rnd.Next(1, 4) }
}
# scratch tickets: 4 x 2 in cell 62
$names = 'LUCKY 7s|#c4201f|#ffd21f', 'CASH CAB|#f2c01c|#1c1a18', 'GOLD RUSH|#8a5a12|#ffe08a', 'TRIPLE CHERRY|#1d7d43|#ffffff', 'NYC NIGHTS|#1b2360|#7fd4ff', 'PAYDAY|#2f8f3a|#fff27a', 'HOT DICE|#e2621b|#ffffff', 'DIAMOND $10|#6a2a8c|#ffffff'
for ($i = 0; $i -lt 8; $i++) {
    $n, $c, $o = $names[$i] -split '\|'; $x = 512 * 6 + 128 * ($i % 4); $y = 480 * 7 + 240 * [Math]::Floor($i / 4)
    Fill $c $x $y 128 240; $g.SetClip((Box $x $y 128 240)); Star (Tint $c .22) ($x + 64) ($y + 120) 170 16 .6; $g.ResetClip()
    Put-Text $g $n 'Bungee' (Box ($x + 8) ($y + 14) 112 48) $o '#1c1a18' 4; for ($j = 0; $j -lt 9; $j++) { Ball '#c3c5c6' ($x + 30 + 34 * ($j % 3)) ($y + 92 + 34 * [Math]::Floor($j / 3)) 28 28 }
    Put-Text $g 'WIN UP TO $50,000' 'BebasNeue' (Box ($x + 10) ($y + 204) 108 22) $o; Fill '#00000040' $x ($y + 237) 128 3
}
# cell 63: till screen, coffee label, lottery board, deli scale
$x = 512 * 7; $y = 480 * 7
Fill '#0f2036' $x $y 256 240; Fill '#1d5fa3' $x $y 256 34; Put-Text $g 'REGISTER 1' 'Overpass' (Box ($x + 10) ($y + 9) 110 16) '#ffffff'; for ($i = 0; $i -lt 12; $i++) { Fill ('#2b7f4b', '#a3602a', '#4a5f86', '#8a2f3a')[$i % 4] ($x + 8 + 40 * ($i % 4)) ($y + 44 + 48 * [Math]::Floor($i / 4)) 36 42 }; Fill '#e9eef2' ($x + 172) ($y + 44) 78 138; for ($i = 0; $i -lt 7; $i++) { Fill '#5b6670' ($x + 178) ($y + 52 + 16 * $i) 42 5; Fill '#5b6670' ($x + 232) ($y + 52 + 16 * $i) 14 5 }; Put-Text $g '$ 12.48' 'BebasNeue' (Box ($x + 150) ($y + 194) 96 34) '#8dff9a'
Fill '#3a1c10' ($x + 256) $y 256 240; Put-Text $g 'FRESH' 'Lobster' (Box ($x + 286) ($y + 24) 196 70) '#f6e3bd'; Put-Text $g 'BREWED COFFEE' 'BebasNeue' (Box ($x + 280) ($y + 112) 208 40) '#ffcf4a'; Put-Text $g 'REGULAR   DARK   DECAF' 'Overpass' (Box ($x + 280) ($y + 176) 208 18) '#f6e3bd'
Fill '#143f8c' $x ($y + 240) 256 240; Fill '#ffd21f' $x ($y + 240) 256 60; Put-Text $g 'LOTTERY' 'AlfaSlabOne' (Box ($x + 14) ($y + 250) 228 40) '#143f8c'; Put-Text $g '$218' 'Anton' (Box ($x + 20) ($y + 316) 216 84) '#ffffff'; Put-Text $g 'MILLION TONIGHT' 'BebasNeue' (Box ($x + 24) ($y + 420) 208 36) '#ffd21f'
Fill '#f2f1ec' ($x + 256) ($y + 240) 256 240; Put-Text $g 'WE CARD' 'Anton' (Box ($x + 280) ($y + 262) 208 80) '#c4201f'; Put-Text $g 'UNDER 40?  SHOW ID' 'BebasNeue' (Box ($x + 280) ($y + 366) 208 34) '#1c1a18'; Put-Text $g 'NO CHECKS   NO CREDIT' 'BebasNeue' (Box ($x + 280) ($y + 422) 208 30) '#1c1a18'
$b.Save("$out\T_Goods.png"); $g.Dispose(); $b.Dispose(); "labels drawn: $k products"
