param([Parameter(Mandatory)][string]$Screenshot, [Parameter(Mandatory)][string]$Output)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$image = [System.Drawing.Bitmap]::FromFile((Resolve-Path -LiteralPath $Screenshot).Path)
$pack = @{}
function Export-SampleShape([string]$Name,[int[]]$Points) {
    $xs = for ($i=0;$i -lt $Points.Length;$i+=2) {$Points[$i]}
    $ys = for ($i=1;$i -lt $Points.Length;$i+=2) {$Points[$i]}
    $x = ($xs | Measure-Object -Minimum).Minimum
    $y = ($ys | Measure-Object -Minimum).Minimum
    $width = ($xs | Measure-Object -Maximum).Maximum - $x
    $height = ($ys | Measure-Object -Maximum).Maximum - $y
    $tile = [System.Drawing.Bitmap]::new([int]$width,[int]$height)
    $g = [System.Drawing.Graphics]::FromImage($tile)
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $buffer = [System.IO.MemoryStream]::new()
    try {
        $polygon = for ($i=0;$i -lt $xs.Length;$i++) {
            [Drawing.Point]::new([int]($xs[$i]-$x),[int]($ys[$i]-$y))
        }
        $path.AddPolygon([Drawing.Point[]]$polygon)
        $g.SetClip($path)
        $target = [Drawing.Rectangle]::new(0,0,[int]$width,[int]$height)
        $crop = [Drawing.Rectangle]::new([int](700+$x),[int](360+$y),[int]$width,[int]$height)
        $g.DrawImage($image,$target,$crop,[Drawing.GraphicsUnit]::Pixel)
        $tile.Save($buffer,[Drawing.Imaging.ImageFormat]::Png)
        $pack[$Name]=[Convert]::ToBase64String($buffer.ToArray())
    } finally {
        $g.Dispose()
        $path.Dispose()
        $buffer.Dispose()
        $tile.Dispose()
    }
}
# Read only the reference screenshot supplied with this project.
function Export-ReferenceIcon([string]$Name, [int]$X, [int]$Y, [int]$Size, [string]$Mode) {
    $icon = [Drawing.Bitmap]::new($Size,$Size)
    $stream = [IO.MemoryStream]::new()
    try {
        for ($j=0;$j -lt $Size;$j++) {
            for ($i=0;$i -lt $Size;$i++) {
                $pixel = $image.GetPixel(($X+$i),($Y+$j))
                if ($Mode -eq 'disc') {
                    $dx=$i+0.5-$Size/2
                    $dy=$j+0.5-$Size/2
                    if (($dx*$dx+$dy*$dy) -lt ($Size*$Size/4)) {$icon.SetPixel($i,$j,$pixel)}
                } else {
                    if ($Mode -eq 'pink' -and ($i -lt 5 -or $i -gt 24)) { continue }
                    $level = if ($Mode -eq 'pink') {($pixel.G-8)/96} else {($pixel.R-$pixel.G-8)/138}
                    $alpha = [int](255*[Math]::Min(1.0,[Math]::Max(0.0,$level)))
                    $icon.SetPixel($i,$j,[Drawing.Color]::FromArgb($alpha,255,244,206))
                }
            }
        }
        $icon.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
        $pack[$Name]=[Convert]::ToBase64String($stream.ToArray())
    } finally { $stream.Dispose(); $icon.Dispose() }
}
try {
    if ($image.Width -ne 2545 -or $image.Height -ne 1453) { throw 'Unexpected reference size' }
    Export-ReferenceIcon tech 6 21 40 disc
    Export-ReferenceIcon civic 60 21 40 disc
    Export-ReferenceIcon UNIT_BUILDER 989 619 26 red
    Export-ReferenceIcon UNIT_ARCHER 1096 679 29 red
    Export-ReferenceIcon UNIT_CROSSBOWMAN 1556 925 27 red
    Export-ReferenceIcon UNIT_POLISH_HUSSAR 2244 983 30 pink
    Export-ReferenceIcon UNIT_SPY 2048 1047 26 red
    Export-SampleShape center @(89,112,106,93,128,79,140,82,143,91,171,101,172,111,140,138,120,132,90,114)
    Export-SampleShape factory @(195,116,196,90,205,85,218,83,246,83,247,94,260,96,260,130,243,137,229,152,216,147,211,129,195,122)
    Export-SampleShape temple @(342,38,344,20,349,29,363,14,379,25,380,39,384,49,380,62,365,69,345,61)
    Export-SampleShape campus @(430,175,434,162,442,165,448,155,453,148,459,155,471,149,482,163,482,176,471,182,462,178,460,188,442,195,432,186)
    Export-SampleShape market @(657,356,666,350,668,338,679,335,704,344,704,369,690,380,678,379,674,370,659,368)
    Export-SampleShape brick @(479,116,479,96,483,96,483,81,488,81,488,94,497,98,498,87,502,87,503,100,512,103,513,93,516,93,517,106,525,111,524,129,507,139)
    Export-SampleShape theatre @(293,126,299,115,306,114,310,104,313,94,321,94,324,102,330,103,332,119,323,130,316,128,308,135)
    Export-SampleShape mine @(154,190,154,172,163,169,168,154,176,151,182,157,194,160,195,171,186,184,184,192,174,195)
    Export-SampleShape mill @(740,236,781,211,791,215,798,222,786,244,764,250,744,249)
    Export-SampleShape grove @(702,174,711,160,729,149,744,144,754,151,747,165,731,189,718,192,703,184)
    Export-SampleShape shrine @(245,170,270,148,290,146,304,165,302,177,270,195,246,184)
    $stream = [IO.File]::Open([IO.Path]::GetFullPath($Output),[IO.FileMode]::CreateNew)
    try {
        $bytes=[Text.Encoding]::UTF8.GetBytes(($pack | ConvertTo-Json -Compress))
        $stream.Write($bytes,0,$bytes.Length)
    } finally { $stream.Dispose() }
} finally { $image.Dispose() }
