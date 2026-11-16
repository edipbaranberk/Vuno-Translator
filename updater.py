"""Vuno Çeviri — hafif oto-güncelleme modülü.

Akış:
  1) R2 (dl.vunera.info) üzerindeki sabit "version.json" manifesti çekilir.
  2) Yerel APP_VERSION ile karşılaştırılır.
  3) Yeni sürüm varsa Inno Setup dosyası indirilir ve SHA-256 doğrulanır.
  4) Kurulum sessiz modda (/SILENT) başlatılır; uygulama kendini kapatır.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

from version import APP_VERSION

# R2 public bucket üzerindeki SABİT manifest adresi (uygulama hep buna bakar).
MANIFEST_URL = "https://pub-2579a8d7f18148d39d5d10db5046ddfe.r2.dev/vuno-translator/version.json"
# Yedek: Vercel'deki /dl/version.json (302 ile aynı dosyaya gider).
MANIFEST_FALLBACK_URL = "https://vunera.info/dl/version.json"

_USER_AGENT = "VunoCeviri-Updater"


class UpdateError(Exception):
    pass


def _version_tuple(version):
    parts = []
    for chunk in str(version).strip().lstrip("v").split("."):
        num = ""
        for ch in chunk:
            if ch.isdigit():
                num += ch
            else:
                break
        parts.append(int(num) if num else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(remote, local=APP_VERSION):
    return _version_tuple(remote) > _version_tuple(local)


def _read_json(url, timeout=6):
    req = urllib.request.Request(
        url, headers={"User-Agent": _USER_AGENT, "Cache-Control": "no-cache"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if getattr(resp, "status", 200) != 200:
            raise UpdateError(f"HTTP {resp.status}")
        return json.loads(resp.read().decode("utf-8"))


def fetch_manifest(timeout=6):
    last_err = None
    for url in (MANIFEST_URL, MANIFEST_FALLBACK_URL):
        try:
            data = _read_json(url, timeout=timeout)
            if isinstance(data, dict) and data.get("version"):
                return data
        except Exception as exc:  # noqa: BLE001 - yedek adrese geçmek için
            last_err = exc
    raise UpdateError(str(last_err) if last_err else "Güncelleme manifesti okunamadı")


def check_for_update(timeout=6):
    """Yeni sürüm varsa manifest sözlüğü döner; günceldeyse None."""
    manifest = fetch_manifest(timeout=timeout)
    if not is_newer(str(manifest.get("version", "")), APP_VERSION):
        return None
    return manifest


def _sha256(path):
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 256), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def download_installer(manifest, progress_cb=None):
    """Kurulum dosyasını %TEMP%'e indirir, doğrular ve yolunu döner."""
    url = manifest.get("url")
    if not url:
        raise UpdateError("Manifest içinde indirme adresi (url) yok")

    filename = os.path.basename(url.split("?")[0]) or "VunoCeviri-Setup.exe"
    dest = os.path.join(tempfile.gettempdir(), filename)

    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        total = int(resp.headers.get("Content-Length") or manifest.get("size") or 0)
        done = 0
        with open(dest, "wb") as f:
            while True:
                chunk = resp.read(1024 * 128)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress_cb:
                    progress_cb(done, total)

    expected = str(manifest.get("sha256", "")).strip().lower()
    if expected and _sha256(dest).lower() != expected:
        try:
            os.remove(dest)
        except OSError:
            pass
        raise UpdateError("İndirilen dosya bozuk (SHA-256 doğrulaması başarısız)")

    return dest


def run_installer(path):
    """Inno Setup kurulumunu sessiz modda başlatır. Çağıran taraf uygulamayı kapatmalı."""
    args = [
        path,
        "/SILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        "/CLOSEAPPLICATIONS",
        "/RESTARTAPPLICATIONS",
    ]
    subprocess.Popen(args, close_fds=sys.platform == "win32")
