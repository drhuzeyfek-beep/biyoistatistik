# cizim.ps1 - cizim.py'nin urettigi oge listesini (JSON, UTF-8) PNG ve istenirse TIFF dosyasina cizer.
# Yalnizca Windows'ta hazir gelen System.Drawing kullanilir; kurulum gerektirmez.
# Kullanim: powershell -NoProfile -ExecutionPolicy Bypass -File cizim.ps1 <oge.json>
# Birimler: JSON'daki tum koordinat ve kalinliklar punto (1/72 inc) cinsindendir; cozunurluk 'dpi' alanindan.
# Bu dosya bilerek yalnizca ASCII karakter icerir (PowerShell 5.1 BOM'suz dosyayi ANSI okur).
param([Parameter(Mandatory=$true)][string]$Yol)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$J = [System.IO.File]::ReadAllText($Yol, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$k = [double]$J.dpi / 72.0
$W = [int][Math]::Ceiling([double]$J.w * $k)
$H = [int][Math]::Ceiling([double]$J.h * $k)
$bmp = New-Object System.Drawing.Bitmap $W, $H
$bmp.SetResolution([single]$J.dpi, [single]$J.dpi)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$g.PageUnit = [System.Drawing.GraphicsUnit]::Pixel
$g.Clear([System.Drawing.Color]::White)
$g.ScaleTransform([single]$k, [single]$k)

function Renk([string]$s) { return [System.Drawing.ColorTranslator]::FromHtml($s) }
function Kalem($o) {
    $p = New-Object System.Drawing.Pen (Renk $o.r), ([single]$o.w)
    $p.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round
    $p.StartCap = [System.Drawing.Drawing2D.LineCap]::Flat
    $p.EndCap = [System.Drawing.Drawing2D.LineCap]::Flat
    if ($o.k -ne $null -and $o.k.Count -gt 0) {
        $d = New-Object 'single[]' $o.k.Count
        for ($i = 0; $i -lt $o.k.Count; $i++) { $d[$i] = [single]([double]$o.k[$i] / [Math]::Max([double]$o.w, 0.01)) }
        $p.DashPattern = $d
    }
    return $p
}

foreach ($o in $J.oge) {
    switch ($o.t) {
        'cizgi' {
            $n = $o.p.Count
            $pts = New-Object 'System.Drawing.PointF[]' $n
            for ($i = 0; $i -lt $n; $i++) { $pts[$i] = New-Object System.Drawing.PointF ([single]$o.p[$i][0]), ([single]$o.p[$i][1]) }
            $p = Kalem $o
            if ($n -eq 2) { $g.DrawLine($p, $pts[0], $pts[1]) } else { $g.DrawLines($p, $pts) }
            $p.Dispose()
        }
        'dikdortgen' {
            if ($o.d) { $b = New-Object System.Drawing.SolidBrush (Renk $o.d); $g.FillRectangle($b, [single]$o.x, [single]$o.y, [single]$o.gen, [single]$o.yuk); $b.Dispose() }
            if ($o.r) { $p = Kalem $o; $g.DrawRectangle($p, [single]$o.x, [single]$o.y, [single]$o.gen, [single]$o.yuk); $p.Dispose() }
        }
        'daire' {
            $x = [single]([double]$o.x - [double]$o.yc); $y = [single]([double]$o.y - [double]$o.yc); $c = [single](2 * [double]$o.yc)
            if ($o.d) { $b = New-Object System.Drawing.SolidBrush (Renk $o.d); $g.FillEllipse($b, $x, $y, $c, $c); $b.Dispose() }
            if ($o.r) { $p = Kalem $o; $g.DrawEllipse($p, $x, $y, $c, $c); $p.Dispose() }
        }
        'metin' {
            $stil = [System.Drawing.FontStyle]::Regular
            if ($o.k) { $stil = [System.Drawing.FontStyle]::Bold }
            $f = New-Object System.Drawing.Font $J.yazi, ([single]$o.b), $stil, ([System.Drawing.GraphicsUnit]::Pixel)
            $sf = New-Object System.Drawing.StringFormat ([System.Drawing.StringFormat]::GenericTypographic)
            $sf.FormatFlags = $sf.FormatFlags -bor [System.Drawing.StringFormatFlags]::NoClip -bor [System.Drawing.StringFormatFlags]::MeasureTrailingSpaces
            switch ($o.h) { 's' { $sf.Alignment = 'Near' } 'm' { $sf.Alignment = 'Center' } 'e' { $sf.Alignment = 'Far' } }
            switch ($o.v) { 't' { $sf.LineAlignment = 'Near' } 'm' { $sf.LineAlignment = 'Center' } 'b' { $sf.LineAlignment = 'Far' } }
            $b = New-Object System.Drawing.SolidBrush (Renk $o.r)
            $st = $g.Save()
            $g.TranslateTransform([single]$o.x, [single]$o.y)
            if ($o.a) { $g.RotateTransform([single]$o.a) }
            $g.DrawString([string]$o.s, $f, $b, [single]0, [single]0, $sf)
            $g.Restore($st)
            $b.Dispose(); $f.Dispose(); $sf.Dispose()
        }
    }
}
$g.Dispose()
$bmp.Save($J.png, [System.Drawing.Imaging.ImageFormat]::Png)
if ($J.tif) {
    $enc = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/tiff' }
    $ep = New-Object System.Drawing.Imaging.EncoderParameters 1
    $ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Compression), ([long][System.Drawing.Imaging.EncoderValue]::CompressionLZW)
    $bmp.Save($J.tif, $enc, $ep)
}
$bmp.Dispose()
Write-Output ('CIZILDI ' + $W + 'x' + $H)
