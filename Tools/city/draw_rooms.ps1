# Draw the boards inside the rooms people can walk into. All words are invented. Writes SourceAssets\Signs\T_Rooms.png (2 x 4 boards).
$head = Get-Content "$PSScriptRoot\draw_signs.ps1" -Raw
$PSRoot2 = $PSScriptRoot
Invoke-Expression ($head.Substring(0, $head.IndexOf('# name | small line')).Replace('$PSScriptRoot', '$PSRoot2'))
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::Black)
function Fill($c, $x, $y, $w, $h) { $q = New-Object Drawing.SolidBrush ([Draw]::C($c)); $g.FillRectangle($q, [single]$x, [single]$y, [single]$w, [single]$h); $q.Dispose() }
function Left-Text($t, $font, $x, $y, $w, $h, $col) { $p = [Draw]::Fit($t, $f[$font], (Box $x $y $w $h), $false); $m = New-Object Drawing.Drawing2D.Matrix; $m.Translate($x - $p.GetBounds().X, 0); $p.Transform($m); $q = New-Object Drawing.SolidBrush ([Draw]::C($col)); $g.FillPath($q, $p); $q.Dispose() }
function Board($i, $title, $font, $bg, $bar, $ink, $price, $rows) {
    $x, $y = (($i % 2) * 2048), ([Math]::Floor($i / 2) * 1024)
    Fill $bg $x $y 2048 1024; Fill $bar $x $y 2048 210; Put-Text $g $title $font (Box ($x + 200) ($y + 35) 1648 140) $bg
    $n = [Math]::Ceiling($rows.Count / 2)
    for ($k = 0; $k -lt $rows.Count; $k++) {
        $r = $rows[$k] -split '\|'; $cx = $x + 90 + 980 * [Math]::Floor($k / $n); $cy = $y + 262 + (720 / $n) * ($k % $n); $h = 400 / $n
        Left-Text $r[0] 'BebasNeue' $cx $cy 640 $h $ink; Left-Text $r[1] 'BebasNeue' ($cx + 715) $cy 190 $h $price
    }
}
Board 0 'SLICES  &  PIES' 'AlfaSlabOne' '#f6efdc' '#b3201c' '#1d1a17' '#b3201c' @('PLAIN SLICE|3.50', 'PEPPERONI|4.50', 'WHITE SLICE|4.75', 'SICILIAN|4.50', 'MUSHROOM|4.50', 'GRANDMA|4.75', 'PLAIN PIE|22.00', 'HALF AND HALF|26.00', 'THE WORKS|31.00', 'GARLIC KNOTS|4.00', 'CALZONE|9.50', 'SODA|2.25')
Board 1 'HEROS  &  PASTA' 'Lobster' '#143d2a' '#f2e7c6' '#f2e7c6' '#ffcf4a' @('MEATBALL HERO|11.00', 'CHICKEN PARM|12.50', 'EGGPLANT PARM|11.50', 'SAUSAGE PEPPERS|12.00', 'BAKED ZITI|11.00', 'SPAGHETTI|10.00', 'SIDE SALAD|6.50', 'CANNOLI|4.50')
foreach ($s in @(2, 'PRESCRIPTIONS', 'PICK UP    DROP OFF', '#1d6b3c'), @(3, 'COUGH & COLD', 'ALLERGY  PAIN RELIEF  FIRST AID', '#1d6b3c'), @(4, 'VITAMINS', 'SKIN  HAIR  DENTAL', '#1d6b3c')) {
    $x, $y = (($s[0] % 2) * 2048), ([Math]::Floor($s[0] / 2) * 1024); Fill '#f4f6f3' $x $y 2048 1024; Fill $s[3] $x ($y + 640) 2048 384
    Put-Text $g $s[1] 'FjallaOne' (Box ($x + 150) ($y + 150) 1748 340) $s[3]; Put-Text $g $s[2] 'Overpass' (Box ($x + 200) ($y + 750) 1648 160) '#f4f6f3'
}
Board 5 'HOT & COLD HEROS' 'Anton' '#141414' '#ffd21f' '#f5f2e8' '#ffd21f' @('BACON EGG CHEESE|5.50', 'SAUSAGE EGG|5.75', 'CHOPPED CHEESE|9.00', 'TURKEY CLUB|10.50', 'ITALIAN COMBO|11.00', 'TUNA MELT|9.75', 'ROAST BEEF|11.50', 'PASTRAMI RYE|12.00', 'GRILLED CHEESE|6.00', 'ROLL W BUTTER|2.00')
$x, $y = 0, 3072; Fill '#6b2a16' $x $y 2048 1024; Put-Text $g 'HOT COFFEE' 'AlfaSlabOne' (Box ($x + 160) ($y + 130) 1728 380) '#fbeed2'; Put-Text $g 'SMALL 1.75   LARGE 2.50' 'BebasNeue' (Box ($x + 260) ($y + 640) 1528 220) '#ffcf4a'
$x, $y = 2048, 3072; Fill '#e9e5d6' $x $y 2048 1024
Fill '#fbfaf4' ($x + 80) ($y + 90) 560 800; Put-Text $g 'NOTICE' 'Anton' (Box ($x + 120) ($y + 120) 480 130) '#a01717'; for ($k = 0; $k -lt 11; $k++) { Fill '#5b5b58' ($x + 130) ($y + 300 + 50 * $k) (300 + 37 * ($k * 7 % 5)) 13 }
Fill '#f3e27a' ($x + 740) ($y + 60) 540 420; Put-Text $g 'HEAT IS BACK ON' 'PermanentMarker' (Box ($x + 770) ($y + 110) 480 110) '#1d1d1d'; Put-Text $g 'SORRY - THE SUPER' 'PermanentMarker' (Box ($x + 780) ($y + 290) 460 80) '#1d1d1d'
Fill '#cfe3ea' ($x + 740) ($y + 540) 540 400; Put-Text $g 'PLEASE CLOSE' 'BebasNeue' (Box ($x + 780) ($y + 590) 460 120) '#19325a'; Put-Text $g 'THE FRONT DOOR' 'BebasNeue' (Box ($x + 780) ($y + 750) 460 120) '#19325a'
Fill '#fbfaf4' ($x + 1380) ($y + 120) 570 760; Put-Text $g 'LAUNDRY' 'FjallaOne' (Box ($x + 1430) ($y + 160) 470 120) '#1f5fa8'; Put-Text $g 'BASEMENT 8 - 10' 'Overpass' (Box ($x + 1430) ($y + 320) 470 70) '#333333'; for ($k = 0; $k -lt 7; $k++) { Fill '#8c8c88' ($x + 1430) ($y + 460 + 55 * $k) (260 + 31 * ($k * 3 % 7)) 12 }
$g.ResetClip(); [Draw]::Weather($b, 2048, 1024, .5); $b.Save("$out\T_Rooms.png"); $g.Dispose(); $b.Dispose(); 'boards drawn'
