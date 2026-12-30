# Fetches CC0 assets from Poly Haven and checks each file's size and MD5.
# Files that already exist and match are left alone.
param([string]$Kind, [string]$Names)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$ua = 'asset-client/1.0'
$root = 'D:\EscapeNewYork\SourceAssets'
$bad = 0

function Get-Checked($url, $md5, $size, $dest) {
    $u = [uri]$url
    if ($u.Scheme -ne 'https' -or $u.Host -notmatch '(^|\.)polyhaven\.(com|org)$') { throw "unexpected host: $($u.Host)" }
    $full = [IO.Path]::GetFullPath($dest)
    if (-not $full.StartsWith($root + '\')) { throw "path outside asset folder: $full" }
    if ([IO.Path]::GetExtension($full) -notin '.jpg', '.png', '.exr', '.fbx') { throw "unexpected file type: $full" }
    New-Item -ItemType Directory -Force (Split-Path $full) | Out-Null
    for ($i = 0; $i -lt 3; $i++) {
        if ((Test-Path $full) -and (Get-Item $full).Length -eq $size -and (Get-FileHash $full -Algorithm MD5).Hash -eq $md5) { return $true }
        try { Invoke-WebRequest -UseBasicParsing $url -UserAgent $ua -OutFile $full -TimeoutSec 90 } catch { Start-Sleep 2 }
    }
    return ((Test-Path $full) -and (Get-Item $full).Length -eq $size -and (Get-FileHash $full -Algorithm MD5).Hash -eq $md5)
}

foreach ($a in $Names -split ',') {
    $f = Invoke-RestMethod "https://api.polyhaven.com/files/$a" -UserAgent $ua -TimeoutSec 30
    $items = @()
    if ($Kind -eq 'texture') {
        foreach ($m in 'Diffuse', 'nor_dx', 'arm', 'Displacement') {
            $x = $f.$m.'2k'.jpg
            $items += [pscustomobject]@{ url = $x.url; md5 = $x.md5; size = $x.size; path = ($x.url -split '/')[-1] }
        }
    } else {
        $x = $f.fbx.'2k'.fbx
        $items += [pscustomobject]@{ url = $x.url; md5 = $x.md5; size = $x.size; path = ($x.url -split '/')[-1] }
        foreach ($p in $x.include.PSObject.Properties) {
            $items += [pscustomobject]@{ url = $p.Value.url; md5 = $p.Value.md5; size = $p.Value.size; path = $p.Name }
        }
    }
    $ok = 0
    foreach ($i in $items) {
        if (Get-Checked $i.url $i.md5 $i.size (Join-Path "$root\$a" ($i.path -replace '/', '\'))) { $ok++ } else { $bad++; "FAILED $a $($i.path)" }
    }
    "$a : $ok of $($items.Count) files verified"
}
"failures: $bad"
exit $bad
