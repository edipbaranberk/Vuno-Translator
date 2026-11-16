"""Vuno Çeviri — kullanıcı verisi yolları.

Tüm kullanıcı verileri (config, önbellek, modeller, loglar) kurulum klasörü
yerine kullanıcı profilinde tutulur:
    %LOCALAPPDATA%\\Vuno Çeviri

Böylece kurulum klasörü tertemiz kalır, kaldırma sorunsuz olur ve
güncellemelerde ayarlar/modeller korunur.
"""

import os
import threading

_LOG_LOCK = threading.Lock()


def user_data_dir():
    """Kullanıcı veri klasörünü döner ve gerekirse oluşturur."""
    base = (
        os.environ.get("LOCALAPPDATA")
        or os.environ.get("APPDATA")
        or os.path.expanduser("~")
    )
    path = os.path.join(base, "Vuno Çeviri")
    os.makedirs(path, exist_ok=True)
    return path


USER_DATA_DIR = user_data_dir()


def data_path(*parts):
    """Kullanıcı veri klasörü altında bir yol üretir (klasörü oluşturur)."""
    path = os.path.join(USER_DATA_DIR, *parts)
    parent = path if os.path.isdir(path) else os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    return path


def append_log(message, filename="debug.log", max_bytes=2 * 1024 * 1024):
    """Log mesajını kullanıcı veri klasöründeki dosyaya yazar; boyut sınırını aşarsa döndürür."""
    log_path = data_path(filename)
    line = message if message.endswith("\n") else f"{message}\n"
    try:
        with _LOG_LOCK:
            if os.path.exists(log_path) and os.path.getsize(log_path) >= max_bytes:
                old_path = f"{log_path}.old"
                try:
                    os.replace(log_path, old_path)
                except OSError:
                    pass
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line)
    except Exception:
        pass
