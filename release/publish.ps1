param(
    [string]$Notes = "",
    [string]$Version = "",
    [switch]$NoNotes,
    [switch]$SkipBuild,
    [switch]$SkipUpload
)

# Konsolda Türkçe karakterlerin doğru görünmesi (UTF-8)
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$ErrorActionPreference = "Stop"

# ── Ayarlar ──────────────────────────────────────────────────────────────────
$ProjectRoot = Split-Path -Parent $PSScriptRoot          # release'in bir üstü = proje kökü
$R2Bucket    = "vuno-loop-videos"
$R2Prefix    = "vuno-translator"
$R2Base      = "https://pub-2579a8d7f18148d39d5d10db5046ddfe.r2.dev"
$IsccPaths   = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
)

function Step($msg) { Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Ok($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Fail($msg) { Write-Host "  [HATA] $msg" -ForegroundColor Red; exit 1 }

# ── 1) Sürüm belirle: otomatik artır (veya -Version ile sabitle) ─────────────
Step "1/5  Sürüm belirleniyor"
$versionPy = Join-Path $ProjectRoot "version.py"
if (-not (Test-Path $versionPy)) { Fail "version.py bulunamadı: $versionPy" }
$content = [System.IO.File]::ReadAllText($versionPy, [System.Text.Encoding]::UTF8)
$m = [regex]::Match($content, 'APP_VERSION\s*=\s*"([^"]+)"')
if (-not $m.Success) { Fail "version.py içinde APP_VERSION bulunamadı." }
$current = $m.Groups[1].Value

if ($Version) {
    $version = $Version
} else {
    $parts = @($current -split '\.')
    while ($parts.Count -lt 3) { $parts += '0' }
    $parts[2] = [string]([int]$parts[2] + 1)
    $version = ($parts[0..2] -join '.')
}

if ($version -ne $current) {
    $content = [regex]::Replace($content, 'APP_VERSION\s*=\s*"[^"]+"', "APP_VERSION = `"$version`"")
    [System.IO.File]::WriteAllText($versionPy, $content, (New-Object System.Text.UTF8Encoding($false)))
}
Ok "Sürüm: v$version  (önceki: v$current)"

# ── 1.5) Sürüm notları (opsiyonel, "yaz-gönder") ─────────────────────────────
if (-not $NoNotes -and -not $Notes) {
    Write-Host ""
    Write-Host "  Bu sürümdeki yenilikleri yazın (her satıra bir madde)." -ForegroundColor Cyan
    Write-Host "  Bitirmek icin BOS satir birakip Enter'a basin. (Atlamak icin direkt Enter)" -ForegroundColor DarkGray
    $lines = @()
    while ($true) {
        $l = Read-Host "  Yenilik"
        if ([string]::IsNullOrWhiteSpace($l)) { break }
        $lines += $l.Trim()
    }
    if ($lines.Count -gt 0) {
        $Notes = ($lines -join "`n")
        Ok "Notlar alındı ($($lines.Count) satır)"
    }
}

# ── 2) PyInstaller ile derle ─────────────────────────────────────────────────
if (-not $SkipBuild) {
    Step "2/5  Uygulama derleniyor (PyInstaller)"
    Push-Location $ProjectRoot
    try {
        # Temiz derleme (eski önbellek kalmasın)
        Remove-Item -Recurse -Force (Join-Path $ProjectRoot "build"), (Join-Path $ProjectRoot "dist") -ErrorAction SilentlyContinue
        # manga_ocr opsiyoneldir (runtime'da kurulur) ve torch/transformers/scipy gibi devasa
        # bağımlılıkları çeker -> installer'ı GB'lara şişirmemek için dışlıyoruz.
        $excludes = @(
            "manga_ocr", "torch", "torchvision", "torchaudio", "scipy", "sklearn",
            "transformers", "tensorboard", "matplotlib", "pandas", "IPython",
            "pytest", "numba", "llvmlite"
        )
        $iconPath = Join-Path $ProjectRoot "assets\app_icon_ceviri.ico"
        if (-not (Test-Path $iconPath)) { Fail "Uygulama simgesi bulunamadı: $iconPath" }
        # TTS ve dahili OCR veri dosyaları: kokoro_onnx + phonemizer + rapidocr_onnxruntime
        $collectAll = @("kokoro_onnx", "phonemizer", "language_tags", "csvw", "segments", "espeakng_loader", "customtkinter", "rapidocr_onnxruntime", "onnxruntime", "pyclipper", "shapely")
        $pyArgs = @("--noconfirm", "--clean", "--windowed", "--name", "VunoCeviri", "main.py")
        foreach ($c in $collectAll) { $pyArgs += @("--collect-all", $c) }
        $pngPath = Join-Path $ProjectRoot "assets\app_icon_ceviri.png"
        $pyArgs += @("--icon", $iconPath, "--add-data", "$iconPath;assets", "--add-data", "$pngPath;assets")
        foreach ($m in $excludes) { $pyArgs += @("--exclude-module", $m) }
        python -m PyInstaller @pyArgs
        if ($LASTEXITCODE -ne 0) { Fail "PyInstaller başarısız. (Kurulu mu? pip install pyinstaller)" }
    } finally { Pop-Location }
    Ok "dist\VunoCeviri hazır"
} else {
    Step "2/5  Derleme atlandı (-SkipBuild)"
}

# ── 3) Inno Setup ile kurulum dosyası ────────────────────────────────────────
Step "3/5  Kurulum dosyası oluşturuluyor (Inno Setup)"
$iscc = $IsccPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { Fail "Inno Setup 6 bulunamadı. https://jrsoftware.org/isdl.php adresinden kur." }
$issPath = Join-Path $PSScriptRoot "installer.iss"
$compiled = $false
for ($try = 1; $try -le 3; $try++) {
    & $iscc "/DMyAppVersion=$version" $issPath
    if ($LASTEXITCODE -eq 0) { $compiled = $true; break }
    Write-Host "  [UYARI] Inno derlemesi başarısız (deneme $try/3). 4 sn sonra tekrar denenecek..." -ForegroundColor Yellow
    Start-Sleep -Seconds 4
}
if (-not $compiled) { Fail "Inno Setup derlemesi başarısız. İpucu: release\Output klasörünü antivirüs istisnasına ekle." }

$setup = Join-Path $PSScriptRoot "Output\VunoCeviri-Setup-$version.exe"
if (-not (Test-Path $setup)) { Fail "Kurulum dosyası oluşmadı: $setup" }
Ok "Oluştu: $setup"

# ── 4) version.json (hash + boyut otomatik) ──────────────────────────────────
Step "4/5  version.json hazırlanıyor"
$hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
$size = (Get-Item $setup).Length
$manifest = [ordered]@{
    version   = $version
    url       = "$R2Base/$R2Prefix/VunoCeviri-Setup-$version.exe"
    sha256    = $hash
    size      = $size
    notes     = $Notes
    mandatory = $false
}
$manifestPath = Join-Path $PSScriptRoot "version.json"
$json = $manifest | ConvertTo-Json
[System.IO.File]::WriteAllText($manifestPath, $json, (New-Object System.Text.UTF8Encoding($false)))
Ok "SHA-256: $hash"
Ok "Boyut  : $([math]::Round($size / 1MB, 1)) MB"

# ── 5) R2'ye yükle ───────────────────────────────────────────────────────────
if (-not $SkipUpload) {
    Step "5/5  R2'ye yükleniyor"
    npx wrangler r2 object put "$R2Bucket/$R2Prefix/VunoCeviri-Setup-$version.exe" --file="$setup" --content-type="application/octet-stream" --remote
    if ($LASTEXITCODE -ne 0) { Fail "wrangler yüklemesi başarısız. 'npx wrangler whoami' ile girişi kontrol et." }
    npx wrangler r2 object put "$R2Bucket/$R2Prefix/VunoCeviri-Setup-latest.exe" --file="$setup" --content-type="application/octet-stream" --remote
    npx wrangler r2 object put "$R2Bucket/$R2Prefix/version.json" --file="$manifestPath" --content-type="application/json" --cache-control="no-cache" --remote
    if ($LASTEXITCODE -ne 0) { Fail "version.json yüklenemedi." }
    Ok "Yükleme tamam"

    # Yeni sürüm yüklendi -> önceki sürümlü dosyayı sil (R2'de tek sürüm kalsın)
    if ($current -and $current -ne $version) {
        npx wrangler r2 object delete "$R2Bucket/$R2Prefix/VunoCeviri-Setup-$current.exe" --remote *> $null
        Write-Host "  Önceki sürüm silindi: $current" -ForegroundColor DarkGray
    }
} else {
    Step "5/5  Yükleme atlandı (-SkipUpload)"
}

Write-Host "`n✅ Tamam kanka! Sürüm v$version yayında." -ForegroundColor Green
Write-Host "   Site linki: https://vunera.info/dl/vuno-ceviri-setup.exe`n" -ForegroundColor Green
