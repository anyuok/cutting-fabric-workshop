# Build resources/icon.ico (multi-size PNG-in-ICO) from resources/icon.png.
# Windows Explorer / taskbar / NSIS need .ico; electron-builder skips rcedit when
# signAndEditExecutable is false, so we generate ico for the afterPack hook.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$pngPath = Join-Path $root 'resources\icon.png'
$icoPath = Join-Path $root 'resources\icon.ico'
$sizes = @(16, 32, 48, 64, 128, 256)

if (-not (Test-Path $pngPath)) {
  throw "missing $pngPath"
}

$src = [System.Drawing.Image]::FromFile($pngPath)
$pngBlobs = New-Object System.Collections.Generic.List[byte[]]
try {
  foreach ($size in $sizes) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::Transparent)
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.DrawImage($src, 0, 0, $size, $size)
    $g.Dispose()
    $ms = New-Object System.IO.MemoryStream
    $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    $pngBlobs.Add($ms.ToArray())
    $ms.Dispose()
    $bmp.Dispose()
  }
}
finally {
  $src.Dispose()
}

# ICO with PNG-compressed images (Vista+)
$count = $pngBlobs.Count
$headerSize = 6
$entrySize = 16
$dataOffset = $headerSize + ($entrySize * $count)
$stream = New-Object System.IO.MemoryStream
$bw = New-Object System.IO.BinaryWriter $stream
$bw.Write([UInt16]0)      # reserved
$bw.Write([UInt16]1)      # type = icon
$bw.Write([UInt16]$count) # count

$offset = $dataOffset
for ($i = 0; $i -lt $count; $i++) {
  $size = $sizes[$i]
  $blob = $pngBlobs[$i]
  $bw.Write([Byte]($(if ($size -ge 256) { 0 } else { $size }))) # width
  $bw.Write([Byte]($(if ($size -ge 256) { 0 } else { $size }))) # height
  $bw.Write([Byte]0)  # color count
  $bw.Write([Byte]0)  # reserved
  $bw.Write([UInt16]1) # planes
  $bw.Write([UInt16]32) # bit count
  $bw.Write([UInt32]$blob.Length)
  $bw.Write([UInt32]$offset)
  $offset += $blob.Length
}

foreach ($blob in $pngBlobs) {
  $bw.Write($blob)
}
$bw.Flush()

[System.IO.File]::WriteAllBytes($icoPath, $stream.ToArray())
$bw.Dispose()
$stream.Dispose()
Write-Output "wrote $icoPath"
