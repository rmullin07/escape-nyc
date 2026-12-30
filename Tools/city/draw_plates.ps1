# Draw street name plates and parking rules. Run after dress.py, which lists the street names in SourceAssets\Signs\streets.txt.
# Writes T_Streets.png (8 x 64 plates) and T_Plates.png (4 x 4 rules).
$r = Split-Path (Split-Path $PSScriptRoot); $out = "$r\SourceAssets\Signs"
Add-Type -AssemblyName System.Drawing
$fonts = New-Object Drawing.Text.PrivateFontCollection; $fonts.AddFontFile("$r\SourceAssets\fonts\Overpass.ttf"); $fam = $fonts.Families[0]
$cond = New-Object Drawing.Text.PrivateFontCollection; $cond.AddFontFile("$r\SourceAssets\fonts\BebasNeue-Regular.ttf"); $slim = $cond.Families[0]
function Write-Fit($g, $t, $f, $x, $y, $w, $h, $brush) {
    $p = New-Object Drawing.Drawing2D.GraphicsPath; $p.AddString($t, $f, 0, 100, (New-Object Drawing.PointF 0, 0), [Drawing.StringFormat]::GenericTypographic)
    $b = $p.GetBounds(); $s = [Math]::Min($w / $b.Width, $h / $b.Height); $m = New-Object Drawing.Drawing2D.Matrix
    $m.Translate($x + $w / 2, $y + $h / 2); $m.Scale($s, $s); $m.Translate(-$b.X - $b.Width / 2, -$b.Y - $b.Height / 2); $p.Transform($m); $g.FillPath($brush, $p); $p.Dispose()
}
$white = New-Object Drawing.SolidBrush ([Drawing.ColorTranslator]::FromHtml('#eceeea')); $green = New-Object Drawing.SolidBrush ([Drawing.ColorTranslator]::FromHtml('#0b5334'))
$red = New-Object Drawing.SolidBrush ([Drawing.ColorTranslator]::FromHtml('#b3161b')); $black = New-Object Drawing.SolidBrush ([Drawing.ColorTranslator]::FromHtml('#17181a'))
$b = New-Object Drawing.Bitmap 4096, 4096; $g = [Drawing.Graphics]::FromImage($b); $g.SmoothingMode = 'AntiAlias'; $g.Clear([Drawing.ColorTranslator]::FromHtml('#0b5334'))
$i = 0
foreach ($n in [IO.File]::ReadAllLines("$out\streets.txt")) {
    if ($i -ge 512) { break }
    $x, $y = (($i % 8) * 512), ([Math]::Floor($i / 8) * 64)           # a plate is 0.92 x 0.20 m, a cell 8:1, so letters are drawn wide and shown narrower
    $s = $g.Save(); $g.TranslateTransform($x, $y); $g.ScaleTransform(512 / 294, 1)
    Write-Fit $g $n $fam 16 13 262 38 $white
    $pen = New-Object Drawing.Pen $white, 2; $g.DrawRectangle($pen, 4, 4, 286, 56); $pen.Dispose(); $g.Restore($s); $i++
}
$b.Save("$out\T_Streets.png"); $g.Dispose(); $b.Dispose()
$rules = 'NO|PARKING|8-9:30 AM|TUES & FRI', 'NO|STANDING|ANYTIME|', 'NO|STANDING|7-10 AM|EXCEPT SUNDAY', 'NO|PARKING|11:30-1 PM|MON & THURS', 'ONE HOUR|PARKING|9AM-7PM|', 'NO|STOPPING|ANYTIME|', 'TRUCKS|LOADING|8AM-6PM|MON-FRI', 'NO|HONKING|$350|PENALTY',
    'BUS|LANE|7AM-7PM|', 'NO|PARKING|8-8:30 AM|DAILY', 'BIKE|LANE|NO CARS|', 'CURB|YOUR DOG||', 'NO|TURNS|4-7 PM|', 'TOW|AWAY|ZONE|', 'POST|NO BILLS||', 'SPEED|LIMIT|25|'
$b = New-Object Drawing.Bitmap 2048, 2048; $g = [Drawing.Graphics]::FromImage($b); $g.SmoothingMode = 'AntiAlias'; $g.Clear([Drawing.Color]::White)
for ($i = 0; $i -lt 16; $i++) {
    $x, $y = (($i % 4) * 512), ([Math]::Floor($i / 4) * 512); $q = $rules[$i] -split '\|'
    $ink = if ($i -in 4, 6, 10) { $green } elseif ($i -in 11, 14, 15, 12) { $black } else { $red }
    $s = $g.Save(); $g.TranslateTransform($x, $y); $g.ScaleTransform(1, 512 / 740); $g.FillRectangle($white, 0, 0, 512, 740)
    $pen = New-Object Drawing.Pen $ink, 9; $g.DrawRectangle($pen, 14, 14, 484, 712); $pen.Dispose()
    if ($q[2]) { $g.FillRectangle($ink, 14, 14, 484, 330); Write-Fit $g $q[0] $slim 60 45 392 110 $white; Write-Fit $g $q[1] $slim 50 185 412 130 $white
        Write-Fit $g $q[2] $slim 50 390 412 120 $ink; if ($q[3]) { Write-Fit $g $q[3] $slim 50 545 412 90 $ink } else { $g.FillRectangle($ink, 110, 590, 292, 16); $g.FillPolygon($ink, [Drawing.PointF[]]@((New-Object Drawing.PointF 110, 560), (New-Object Drawing.PointF 60, 598), (New-Object Drawing.PointF 110, 636))) }
    } else { Write-Fit $g $q[0] $slim 60 150 392 190 $ink; Write-Fit $g $q[1] $slim 50 400 412 170 $ink }
    $g.Restore($s)
}
$b.Save("$out\T_Plates.png"); $g.Dispose(); $b.Dispose(); 'plates drawn'
