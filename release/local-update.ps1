$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$ProjectRoot = Split-Path -Parent $PSScriptRoot

function Step($msg) { Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Ok($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Fail($msg) { Write-Host "  [HATA] $msg" -ForegroundColor Red; exit 1 }

Step "1/3  Calisan program kapatiliyor"
Get-Process -Name "VunoCeviri" -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 1
Ok "VunoCeviri kapatildi"

Step "2/3  Guncel kod derleniyor"
Push-Location $ProjectRoot
try {
    $iconPath = Join-Path $ProjectRoot "assets\app_icon_ceviri.ico"
    $pngPath = Join-Path $ProjectRoot "assets\app_icon_ceviri.png"
    if (-not (Test-Path $iconPath)) { Fail "Simge yok: $iconPath" }
    $collectAll = @("kokoro_onnx", "phonemizer", "language_tags", "csvw", "segments", "espeakng_loader", "customtkinter", "rapidocr_onnxruntime", "onnxruntime", "pyclipper", "shapely")
    $excludes = @(
        "manga_ocr", "torch", "torchvision", "torchaudio", "scipy", "sklearn",
        "transformers", "tensorboard", "matplotlib", "pandas", "IPython",
        "pytest", "numba", "llvmlite"
    )
    $pyArgs = @("--noconfirm", "--clean", "--windowed", "--name", "VunoCeviri", "main.py")
    foreach ($c in $collectAll) { $pyArgs += @("--collect-all", $c) }
    $pyArgs += @("--icon", $iconPath, "--add-data", "$iconPath;assets", "--add-data", "$pngPath;assets")
    foreach ($m in $excludes) { $pyArgs += @("--exclude-module", $m) }
    python -m PyInstaller @pyArgs
    if ($LASTEXITCODE -ne 0) { Fail "Derleme basarisiz." }
} finally {
    Pop-Location
}
$builtExe = Join-Path $ProjectRoot "dist\VunoCeviri\VunoCeviri.exe"
if (-not (Test-Path $builtExe)) { Fail "Derlenen program bulunamadi." }
Ok "dist\VunoCeviri hazir"

Step "3/3  Kurulu klasore yaziliyor"
$install = $null
foreach ($root in @((Join-Path $env:LOCALAPPDATA "Programs"), $env:ProgramFiles)) {
    if (-not (Test-Path $root)) { continue }
    $hit = Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like "Vuno *" -and (Test-Path (Join-Path $_.FullName "VunoCeviri.exe")) } |
        Select-Object -First 1
    if ($hit) { $install = $hit.FullName; break }
}
if (-not $install) {
    Write-Host "  Kurulum bulunamadi. Program dist klasorunde duruyor." -ForegroundColor Yellow
    Write-Host "  Acmak icin: Vuno Ceviri Baslat.bat" -ForegroundColor Yellow
    exit 0
}

Copy-Item $builtExe (Join-Path $install "VunoCeviri.exe") -Force
Copy-Item $iconPath (Join-Path $install "vuno_icon.ico") -Force
$srcInternal = Join-Path $ProjectRoot "dist\VunoCeviri\_internal"
$dstInternal = Join-Path $install "_internal"
& robocopy $srcInternal $dstInternal /MIR /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
if ($LASTEXITCODE -ge 8) { Fail "Kurulum klasoru guncellenemedi." }
Ok "Guncellendi: $install"
Write-Host "`nBitti. Masaustu kisayolu veya 'Vuno Ceviri Baslat.bat' bu surumu acar." -ForegroundColor Green
Write-Host "run.bat kaynak kodu acar; kurulu programi degil.`n" -ForegroundColor DarkGray
