# Draw the pictures for made-up shops: signs, posters, graffiti and window lettering. All names are invented.
# Writes SourceAssets\Signs\T_Signs.png (4 x 32 signs), T_Paper.png (8 x 4 posters and menus), T_Tags.png (4 x 8 graffiti, clear background).
# Fonts: SourceAssets\fonts (open licences, listed in CREDITS.md).
$r = Split-Path (Split-Path $PSScriptRoot)
$out = "$r\SourceAssets\Signs"; New-Item -ItemType Directory $out -Force | Out-Null
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing @'
using System; using System.Drawing; using System.Drawing.Drawing2D; using System.Drawing.Imaging; using System.Drawing.Text; using System.Collections.Generic;
public static class Draw {
  static Dictionary<string, PrivateFontCollection> fonts = new Dictionary<string, PrivateFontCollection>();
  public static FontFamily Font(string path) {
    if (!fonts.ContainsKey(path)) { var c = new PrivateFontCollection(); c.AddFontFile(path); fonts[path] = c; }
    return fonts[path].Families[0];
  }
  public static Color C(string h) { return ColorTranslator.FromHtml(h); }
  public static GraphicsPath Fit(string text, string font, RectangleF box, bool fill) {
    var p = new GraphicsPath(); var f = Font(font);
    int st = f.IsStyleAvailable(FontStyle.Regular) ? 0 : (int)FontStyle.Bold;
    p.AddString(text, f, st, 100, new PointF(0, 0), StringFormat.GenericTypographic);
    var b = p.GetBounds(); float sx = box.Width / b.Width, sy = box.Height / b.Height;
    if (!fill) { sx = sy = Math.Min(sx, sy); }
    var m = new Matrix();
    m.Translate(box.X + box.Width / 2, box.Y + box.Height / 2); m.Scale(sx, sy); m.Translate(-b.X - b.Width / 2, -b.Y - b.Height / 2);
    p.Transform(m); return p;
  }
  static float Noise(int x, int y, int s) { unchecked { uint n = (uint)x * 374761393u + (uint)y * 668265263u + (uint)s * 1274126177u; n = (n ^ (n >> 13)) * 1274126177u; return ((n ^ (n >> 16)) & 0xffffu) / 65535f; } }
  public static float Smooth(float x, float y, int s) {
    int i = (int)Math.Floor(x), j = (int)Math.Floor(y); float u = x - i, v = y - j; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v);
    return (Noise(i, j, s) * (1 - u) + Noise(i + 1, j, s) * u) * (1 - v) + (Noise(i, j + 1, s) * (1 - u) + Noise(i + 1, j + 1, s) * u) * v;
  }
  // Sun-bleached, dirty and rained on: darker streaks from the top edge, blotches, fine grain.
  public static void Weather(Bitmap b, int cw, int ch, float amount) {
    int W = b.Width, H = b.Height; var d = b.LockBits(new Rectangle(0, 0, W, H), ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
    var a = new byte[d.Stride * H]; System.Runtime.InteropServices.Marshal.Copy(d.Scan0, a, 0, a.Length);
    int stride = d.Stride; System.Threading.Tasks.Parallel.For(0, H, y => {
      for (int x = 0; x < W; x++) {
        int cell = (x / cw) * 97 + (y / ch) * 13; float v = (y % ch) / (float)ch; int o = y * stride + x * 4;
        float age = amount * (0.35f + Noise(cell, 1, 5));
        float blot = Smooth(x / 60f, y / 60f, 3) * .6f + Smooth(x / 17f, y / 17f, 4) * .4f;
        float run = Smooth(x / 5f, cell + v * 1.5f, 7) * (1 - v * .6f);
        float k = 1 - age * (.45f * Math.Max(0, blot - .35f) + .4f * Math.Max(0, run - .45f)) - .05f * amount * Noise(x, y, 9);
        float grey = (a[o] + a[o + 1] + a[o + 2]) / 3f, fade = age * .22f;
        for (int c = 0; c < 3; c++) a[o + c] = (byte)Math.Max(0, Math.Min(255, (a[o + c] * (1 - fade) + grey * fade) * k));
      }
    });
    System.Runtime.InteropServices.Marshal.Copy(a, 0, d.Scan0, a.Length); b.UnlockBits(d);
  }
}
'@
$f = @{}; Get-ChildItem "$r\SourceAssets\fonts" -Filter *.ttf | ForEach-Object { $f[$_.BaseName.Split('-')[0]] = $_.FullName }
function New-Canvas($w, $h, $bg) { $b = New-Object Drawing.Bitmap $w, $h, ([Drawing.Imaging.PixelFormat]::Format32bppArgb); $g = [Drawing.Graphics]::FromImage($b); $g.SmoothingMode = 'AntiAlias'; $g.Clear($bg); $b; $g }
function Box($x, $y, $w, $h) { New-Object Drawing.RectangleF $x, $y, $w, $h }
function Put-Text($g, $t, $font, $box, $col, $line = '', $lw = 0, [bool]$fill = $false) {
    $p = [Draw]::Fit($t, $f[$font], $box, $fill)
    if ($line) { $pen = New-Object Drawing.Pen ([Draw]::C($line)), $lw; $pen.LineJoin = 'Round'; $g.DrawPath($pen, $p); $pen.Dispose() }
    $b = New-Object Drawing.SolidBrush ([Draw]::C($col)); $g.FillPath($b, $p); $b.Dispose(); $p.Dispose()
}

# name | small line | font | background | letters | kind     The first 64 are short enough for narrow shops.
$signs = @'
RICO'S DELI|COLD BEER  SODA  SANDWICHES|Anton|#b3201c|#f7e9b0|deli
SUDS & CO|WASH  DRY  FOLD|Righteous|#1c4f8c|#ffffff|laundry
LUCKY 9 PIZZA|SLICES  PIES|Lobster|#f1ede1|#b8201f|pizza
THE LOW LAMP|BAR|AbrilFatface|#15130f|#d9b25c|bar
NAIL HAUS|MANICURE  PEDICURE|Pacifico|#e9c9cf|#5a1f34|nails
KASIM BARBER|WALK INS WELCOME|AlfaSlabOne|#1a1a1c|#ffffff|barber
MOTT HARDWARE|KEYS  PAINT  TOOLS|Anton|#f0c419|#1b1b1b|hardware
INKWELL TATTOO|CUSTOM WORK|Bungee|#111111|#c9372c|tattoo
SIDE B|RECORDS BOUGHT & SOLD|Monoton|#23180f|#f0a63a|records
SECOND SKIN|VINTAGE CLOTHES|Yellowtail|#2f4a3a|#f3e6c8|thrift
KUMA RAMEN|NOODLES  GYOZA|TitanOne|#9c1b14|#fff4dc|ramen
DOSE COFFEE|ESPRESSO  PASTRY|FjallaOne|#22302e|#f2ead8|cafe
ALMA BAKERY|BREAD  CAKES|Pacifico|#f4e7d0|#7b3f1d|bakery
CLOVER WINES|WINE & LIQUOR|OldStandard|#4a0f1c|#ecd9a0|liquor
PINE PHARMACY|PRESCRIPTIONS|FjallaOne|#f4f6f3|#1d6b3c|pharmacy
A1 LOCKSMITH|24 HOURS|Anton|#e8b90f|#8f1212|locksmith
DINO SHOE REPAIR|WHILE YOU WAIT|FjallaOne|#5b3a1e|#f4e3bd|shoes
CELL MEDIC|PHONE REPAIR|BebasNeue|#0f3d7a|#ffffff|phones
SMOKE ROOM|PAPERS  LIGHTERS|Bungee|#1f3d22|#e9e06a|smoke
FERN & FOLD|FLOWERS|Yellowtail|#dfe6d4|#2c5136|florist
TACO LUZ|TAQUERIA|TitanOne|#0f7a74|#ffe08a|taco
BAO BAR 88|DUMPLINGS|Righteous|#c22f1e|#ffe9c4|bao
MILO'S GYRO|HALAL  FALAFEL|Lobster|#1b63a5|#ffffff|gyro
BOOK CELLAR|USED BOOKS|OldStandard|#20382c|#e8d9ae|books
NOVA OPTICAL|EYE EXAMS|BebasNeue|#f3f3f0|#1a2c55|optical
RED HOOK FISH|FRESH DAILY|Anton|#e7edf0|#1c4b7a|fish
SAL'S MEATS|BUTCHER|AlfaSlabOne|#f5f0e6|#a01717|butcher
PAWN KING|GOLD  LOANS|Anton|#f3c51b|#121212|pawn
CHECKS CASHED|MONEY ORDERS|BebasNeue|#d8b70c|#8d0f0f|cash
WOK STAR|CHINESE FOOD TO GO|TitanOne|#d9281e|#ffe23c|wok
ZIGGY VINTAGE|DENIM  LEATHER|Righteous|#3a1f4d|#f5b64c|thrift
THE BELL JAR|COCKTAILS|AbrilFatface|#0f2a2c|#e3c27a|bar
ORCHARD DELI|OPEN 24 HOURS|FjallaOne|#177245|#fff6d6|deli
BUBBLE UP|LAUNDROMAT|Pacifico|#6fb7d6|#103456|laundry
NONNA PIA|TRATTORIA|Yellowtail|#7a1b1b|#f4e6c9|trattoria
CURRY LANE|INDIAN KITCHEN|Lobster|#c7641a|#fff0d0|curry
HI-LO DINER|BREAKFAST ALL DAY|Righteous|#c9d3d6|#a3161a|diner
DRAGON TEA|BUBBLE TEA|TitanOne|#f2c7d2|#3b2a4a|tea
KEY & BOLT|HARDWARE|AlfaSlabOne|#28415a|#f1e7cf|hardware
GLOSS|HAIR  COLOR|AbrilFatface|#f1ece7|#1a1a1a|hair
TINY TAILOR|ALTERATIONS|OldStandard|#ddd0b8|#3a2417|tailor
PAPER MOON|CARDS & GIFTS|Yellowtail|#22335a|#f7e7b8|gifts
SPIN CITY|BIKES  REPAIR|Bungee|#e35b1c|#111111|bikes
COPY CAT|PRINT  SHIP|TitanOne|#254f9e|#ffd34d|copies
SOL MARKET|FRUIT  VEGETABLES|Lobster|#2c7a34|#fff3c2|grocer
99 & UNDER|HOUSEWARES|Anton|#d81f26|#ffec3d|dollar
MOONRISE|PSYCHIC READINGS|AbrilFatface|#3b2064|#e9c9f0|psychic
OLD CROW TAP|DRAFT BEER|AlfaSlabOne|#241a12|#d8b27a|bar
PIEROGI HALL|EAST SIDE KITCHEN|FjallaOne|#b71f2a|#fbf6ea|pierogi
BLEECK & CO|FRAMES  ART|OldStandard|#efece4|#262626|frames
STEAM PRESS|DRY CLEANERS|BebasNeue|#eaf1f4|#19628f|cleaners
VEGAN VAULT|PLANT KITCHEN|Righteous|#dfe8c8|#27502c|vegan
TOP SLICE|BRICK OVEN|Anton|#0f5130|#fdf2d6|pizza
NORTH TATTOO|WALK INS|PermanentMarker|#ece8df|#111111|tattoo
GOOD EGG|BRUNCH|Pacifico|#f6d257|#4a2a12|cafe
ARCADE 13|GAMES|Monoton|#101024|#46e0d0|arcade
EL FARO|CAFE  CUBANO|Yellowtail|#f3e4c7|#a52a1b|cafe
FROSTY TOP|ICE CREAM|Lobster|#f7d8e2|#27628a|icecream
LION GYM|OPEN EARLY|Anton|#151515|#e9b013|gym
BLOCK VET|CATS & DOGS|FjallaOne|#e6eef0|#22606b|vet
GUITAR ATTIC|STRINGS  AMPS|PermanentMarker|#4b2315|#f2d9a2|music
SEW & SO|FABRIC|TitanOne|#8b2b58|#fbe5ee|fabric
RICE THEORY|SUSHI|FjallaOne|#17191c|#e8e2d2|sushi
BIG APPLE NEWS|LOTTO  CANDY|Anton|#1a55a0|#ffe04a|news
ST CLAIR GROCERY & DELI|HOT COFFEE  COLD CUTS  ATM INSIDE|Anton|#0f6a3a|#ffe45c|deli
TOMPKINS SQUARE HARDWARE|PLUMBING  ELECTRICAL  KEYS MADE|AlfaSlabOne|#f2efe4|#b01c1c|hardware
GOLDEN CRANE RESTAURANT|EAT IN  TAKE OUT  FREE DELIVERY|FjallaOne|#a51c14|#ffd95c|wok
EAST RIVER WINE & SPIRITS|LICENSED SINCE 1971|OldStandard|#22182b|#e0c887|liquor
CASA MARGARITA CANTINA|MEZCAL  TACOS  MUSIC|Lobster|#e07a1f|#fff3d8|taco
THE HOLLOW TREE PUB|KITCHEN OPEN LATE|AbrilFatface|#173524|#e2c274|bar
SPARKLE LAUNDRY CENTER|WASH AND FOLD  DROP OFF SERVICE|Righteous|#f4f8fa|#1f5fa8|laundry
NEW MOON BEAUTY SUPPLY|WIGS  HAIR  COSMETICS|BebasNeue|#b81e68|#ffffff|beauty
BROTHERS FRUIT MARKET|FRESH EVERY MORNING|Lobster|#246b2b|#fff1b5|grocer
SECOND AVENUE SMOKE & VAPE|GLASS  PAPERS  CIGARS|Bungee|#15151a|#7be06a|smoke
LITTLE ODESSA DUMPLINGS|BORSCHT  BLINTZES  SINCE 1954|FjallaOne|#f3ead6|#8a1d1d|pierogi
METRO DISCOUNT CENTER|TOYS  LUGGAGE  HOUSEHOLD|Anton|#e2261d|#fff34d|dollar
HAPPY TOOTH DENTAL|NEW PATIENTS WELCOME|Righteous|#eaf6f6|#1b7a86|dental
AVENUE FURNITURE CO|BEDS  TABLES  EASY TERMS|AlfaSlabOne|#2a2a2a|#f2c14b|furniture
PRIMO PIZZA & PASTA|SLICES TILL 4 AM|Lobster|#fbf5e6|#157044|pizza
BLUE DOOR BOOKS|NEW  USED  RARE|OldStandard|#1d3f66|#f4ead2|books
FIVE POINTS BARBER SHOP|HOT TOWEL SHAVE  FADES|BebasNeue|#f1f1ee|#b3221e|barber
JADE GARDEN NAILS & SPA|WAXING  FACIALS  MASSAGE|Pacifico|#cfe6d8|#1f5b45|nails
CITY LIGHTS ELECTRIC|LAMPS  BULBS  REPAIRS|Bungee|#f4c20d|#1c2c50|lamps
SUNRISE BAGELS|HAND ROLLED ALL DAY|TitanOne|#f3a93b|#5a240c|bagels
'@ -split "`r?`n" | Where-Object { $_ }
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::Black)
$rnd = New-Object Random 7
for ($i = 0; $i -lt 128; $i++) {
    # the last rows repeat earlier shops in other colours, so neighbours differ
    $p = $signs[$i % $signs.Count] -split '\|'; $bg, $fg = $p[3], $p[4]
    if ($i -ge $signs.Count) { $bg, $fg = $fg, $bg }
    $x, $y = (($i % 4) * 1024), ([Math]::Floor($i / 4) * 128)
    $br = New-Object Drawing.SolidBrush ([Draw]::C($bg)); $g.SetClip((Box $x $y 1024 128)); $g.FillRectangle($br, $x, $y, 1024, 128)
    $wide = if ($i -lt 64) { 500 } else { 900 }                      # 1024 pixels are 4.8 m
    $sub = $rnd.Next(4) -ne 0
    $line = if ($rnd.Next(4) -eq 0) { '#1a1a1a' } else { '' }
    Put-Text $g $p[0] $p[2] (Box ($x + 512 - $wide / 2) ($y + 14) $wide $(if ($sub) { 68 } else { 98 })) $fg $line 5
    if ($sub) { Put-Text $g $p[1] 'Overpass' (Box ($x + 512 - $wide * .42) ($y + 94) ($wide * .84) 18) $fg }
    $br.Dispose(); $g.ResetClip()
}
[Draw]::Weather($b, 1024, 128, .8); $b.Save("$out\T_Signs.png"); $g.Dispose(); $b.Dispose()
$signs | ForEach-Object { ($_ -split '\|')[5] } | Out-File "$out\kinds.txt" -Encoding ascii

# posters, menus and notices, 512 x 1024 each
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::White)
$inks = '#c8231c', '#15151a', '#1c4f9c', '#e8b21a', '#1f7a4a', '#d4632a', '#6a2a7a', '#0f7f86'
$acts = 'NIGHT BUS', 'THE FERRYMEN', 'DEAD LETTER', 'COLD HARBOR', 'RUST SAINTS', 'VELVET TOLL', 'NO EXIT', 'LOW TIDE', 'PIGEON WAR', 'GLASS TEETH', 'STATIC MILK', 'TUNNEL RATS'
$halls = 'THE CISTERN  FRI 9PM', 'BASEMENT 41  $10', 'ELDRIDGE ROOM  SAT', 'PIER 9  ALL AGES', 'THE BOILER  LATE'
for ($i = 0; $i -lt 32; $i++) {
    $x, $y = (($i % 8) * 512), ([Math]::Floor($i / 8) * 1024); $ink = $inks[$rnd.Next($inks.Count)]; $dark = $rnd.Next(3) -eq 0
    $paper = if ($dark) { $ink } else { ('#f0ebdd', '#f7f4ea', '#efe06a', '#f2c9d0', '#cfe3ea')[$rnd.Next(5)] }; if ($dark) { $ink = '#f4efe2' }
    $br = New-Object Drawing.SolidBrush ([Draw]::C($paper)); $ib = New-Object Drawing.SolidBrush ([Draw]::C($ink)); $g.SetClip((Box $x $y 512 1024)); $g.FillRectangle($br, $x, $y, 512, 1024)
    if ($i -lt 14) {                                                 # gig posters
        $s = $i % 4
        if ($s -eq 0) { for ($k = 0; $k -lt 9; $k++) { $g.FillEllipse($(if ($k % 2) { $br } else { $ib }), $x + 40 + 24 * $k, $y + 330 + 24 * $k, 432 - 48 * $k, 432 - 48 * $k) } }
        elseif ($s -eq 1) { for ($k = 0; $k -lt 12; $k++) { $g.FillRectangle($ib, $x + 40, $y + 340 + 34 * $k, 60 + $rnd.Next(370), 20) } }
        elseif ($s -eq 2) { for ($k = 0; $k -lt 70; $k++) { $q = 6 + $rnd.Next(60); $g.FillEllipse($ib, $x + 40 + $rnd.Next(400), $y + 330 + $rnd.Next(400), $q, $q) } }
        else { for ($k = 0; $k -lt 16; $k++) { $g.FillPolygon($ib, [Drawing.PointF[]]@((New-Object Drawing.PointF ($x + 256), ($y + 545)), (New-Object Drawing.PointF ($x + 256 + 230 * [Math]::Cos($k * .3927)), ($y + 545 + 230 * [Math]::Sin($k * .3927))), (New-Object Drawing.PointF ($x + 256 + 230 * [Math]::Cos($k * .3927 + .19)), ($y + 545 + 230 * [Math]::Sin($k * .3927 + .19))))) } }
        Put-Text $g $acts[$i % $acts.Count] ('Anton', 'Bungee', 'RubikWetPaint', 'AlfaSlabOne')[$rnd.Next(4)] (Box ($x + 36) ($y + 50) 440 220) $ink '' 0 $true
        Put-Text $g $halls[$i % $halls.Count] 'BebasNeue' (Box ($x + 50) ($y + 850) 412 90) $ink
    } elseif ($i -lt 22) {                                           # menus
        Put-Text $g ('MENU', 'LUNCH', 'TO GO', 'SPECIALS')[$i % 4] 'AbrilFatface' (Box ($x + 80) ($y + 40) 352 90) $ink
        $food = 'EGG & CHEESE', 'PLAIN SLICE', 'LENTIL SOUP', 'BEEF NOODLES', 'FRIED RICE', 'ICED COFFEE', 'LAMB GYRO', 'DUMPLINGS', 'TUNA MELT', 'BLACK TEA', 'BLT', 'MANGO SODA'
        for ($k = 0; $k -lt 18; $k++) { Put-Text $g $food[($k + $i * 5) % 12] 'Overpass' (Box ($x + 50) ($y + 175 + 44 * $k) 270 24) $ink; Put-Text $g ('{0}.{1}' -f (2 + $rnd.Next(14)), ('50', '75', '95', '25')[$rnd.Next(4)]) 'Overpass' (Box ($x + 390) ($y + 175 + 44 * $k) 74 24) $ink }
    } else {                                                         # notices
        $n = ('FOR|RENT', 'SALE', 'HELP|WANTED', 'LOST|CAT', 'ROOM|FOR RENT', 'NO|MENUS', 'WE ARE|OPEN', 'ATM|INSIDE', 'MOVING|SALE', 'CASH|ONLY')[$i - 22] -split '\|'
        for ($k = 0; $k -lt $n.Count; $k++) { Put-Text $g $n[$k] ('Anton', 'BebasNeue', 'AlfaSlabOne')[$i % 3] (Box ($x + 40) ($y + 90 + 330 * $k) 432 280) $ink '' 0 $true }
        for ($k = 0; $k -lt 5; $k++) { $g.FillRectangle($ib, $x + 60, $y + 790 + 34 * $k, 200 + $rnd.Next(190), 9) }
    }
    $br.Dispose(); $ib.Dispose(); $g.ResetClip()
}
[Draw]::Weather($b, 512, 1024, 1.0); $b.Save("$out\T_Paper.png"); $g.Dispose(); $b.Dispose()

# graffiti, 1024 x 512 each: quick marker tags, and a few filled two-colour throw-ups
$b, $g = New-Canvas 4096 4096 ([Drawing.Color]::Transparent)
$tags = 'ZEKO', 'NIX 7', 'ORBE', 'TWIG', 'KAZ', 'MUD', 'RELIC', 'SORE', 'DUSK', 'VEX', 'PLUM', 'OZE', 'HALT', 'BIRD', 'KRO', 'LUNE', 'FADE 2', 'GRIM', 'SOUP', 'TOAD', 'YES', 'NERVE', 'EKO', 'WISP', 'CRUMB', 'JINX', 'MOTH', 'OUT', 'RIOT 9', 'SALT', 'UMA', 'FREE'
for ($i = 0; $i -lt 32; $i++) {
    $x, $y = (($i % 4) * 1024), ([Math]::Floor($i / 4) * 512); $st = $g.Save()
    $g.SetClip((Box $x $y 1024 512)); $g.TranslateTransform($x + 512, $y + 256); $g.RotateTransform($rnd.Next(-9, 5)); $g.TranslateTransform(-$x - 512, -$y - 256)
    if ($i % 4 -eq 3) {
        $c = (@('#d8d8d6', '#141414'), @('#e06a9a', '#1b1330'), @('#7fc7e8', '#10204a'), @('#f2d23c', '#7a1414'))[$rnd.Next(4)]
        Put-Text $g $tags[$i] 'TitanOne' (Box ($x + 110) ($y + 100) 800 310) $c[1] $c[1] 44
        Put-Text $g $tags[$i] 'TitanOne' (Box ($x + 110) ($y + 100) 800 310) $c[0]
    } else {
        $c = ('#111111', '#111111', '#e9e9e6', '#b01f24', '#1c3f9a', '#3a7a3a', '#6d2a86')[$rnd.Next(7)]
        Put-Text $g $tags[$i] ('SedgwickAveDisplay', 'PermanentMarker', 'SedgwickAveDisplay')[$i % 3] (Box ($x + 150) ($y + 120) 700 270) $c $c 7
        $pen = New-Object Drawing.Pen ([Draw]::C($c)), 13; $pen.StartCap = 'Round'; $pen.EndCap = 'Round'
        $g.DrawBezier($pen, $x + 180, $y + 420, $x + 420, $y + 380 + $rnd.Next(60), $x + 640, $y + 460, $x + 860, $y + 390)
        for ($k = 0; $k -lt 3; $k++) { $q = $x + 220 + $rnd.Next(560); $pen.Width = 6; $g.DrawLine($pen, $q, $y + 400, $q, $y + 430 + $rnd.Next(60)) }
        $pen.Dispose()
    }
    $g.Restore($st)
}
$b.Save("$out\T_Tags.png"); $g.Dispose(); $b.Dispose()
"signs $($signs.Count) shops, 128 boards"; Get-ChildItem $out | ForEach-Object { "$($_.Name) {0:N1} MB" -f ($_.Length / 1MB) }
