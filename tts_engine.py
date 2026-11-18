import asyncio
import os
import re
import tempfile
import threading
import queue
import ctypes
import time
import base64
import hashlib
import shutil
import wave
import requests
import edge_tts

import urllib.request
import unicodedata

from paths import data_path

try:
    from gtts import gTTS
except Exception:
    gTTS = None

def _piper_voice_cls():
    from piper import PiperVoice
    return PiperVoice

def _kokoro_cls():
    # onnxruntime must load before WinRT OCR has a chance to clash, but only
    # when a local neural voice is actually used.
    import onnxruntime  # noqa: F401
    from kokoro_onnx import Kokoro
    return Kokoro

# Audio cache directory to eliminate duplicate synthesis & credit spend on dialog rewind / mouse rollback
AUDIO_CACHE_DIR = data_path("cache", "audio")
os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)

# Piper local models directory
PIPER_MODELS_DIR = data_path("models", "piper")
os.makedirs(PIPER_MODELS_DIR, exist_ok=True)

# Kokoro local models directory (on-demand download)
KOKORO_MODELS_DIR = data_path("models", "kokoro")
os.makedirs(KOKORO_MODELS_DIR, exist_ok=True)

# Voice Catalogs for Google Cloud TTS, ElevenLabs, and Edge-TTS
GOOGLE_FEMALE_VOICES = [
    ("👩 [Kadın] Chirp 3 HD - Aoede (Doğal & Akıcı)", "tr-TR-Chirp3-HD-Aoede"),
    ("👩 [Kadın] Chirp 3 HD - Kore (Canlı & Net)", "tr-TR-Chirp3-HD-Kore"),
    ("👩 [Kadın] Chirp 3 HD - Leda (Yumuşak & Sıcak)", "tr-TR-Chirp3-HD-Leda"),
    ("👩 [Kadın] Chirp 3 HD - Zephyr (Sakin & Dingin)", "tr-TR-Chirp3-HD-Zephyr"),
    ("👩 [Kadın] Wavenet-A (Kadın - Standart Doğal)", "tr-TR-Wavenet-A"),
    ("👩 [Kadın] Wavenet-C (Kadın - Canlı & Hızlı)", "tr-TR-Wavenet-C"),
    ("👩 [Kadın] Wavenet-D (Kadın - Tok & Belirgin)", "tr-TR-Wavenet-D"),
]

GOOGLE_MALE_VOICES = [
    ("👨 [Erkek] Chirp 3 HD - Fenrir (Karizmatik & Tok)", "tr-TR-Chirp3-HD-Fenrir"),
    ("👨 [Erkek] Chirp 3 HD - Puck (Genç & Dinamik)", "tr-TR-Chirp3-HD-Puck"),
    ("👨 [Erkek] Chirp 3 HD - Orus (Derin & Güçlü)", "tr-TR-Chirp3-HD-Orus"),
    ("👨 [Erkek] Wavenet-B (Erkek - Standart Tok)", "tr-TR-Wavenet-B"),
    ("👨 [Erkek] Wavenet-E (Erkek - Haberci & Net)", "tr-TR-Wavenet-E"),
]

ELEVEN_FEMALE_VOICES = [
    ("👩 [Kadın] Rachel (Sakin & Dengeli)", "21m00Tcm4TlvDq8ikWAM"),
    ("👩 [Kadın] Bella (Canlı & Genç)", "EXAVITQu4vr4xnSDxMaL"),
    ("👩 [Kadın] Elli (Duygusal & Sıcak)", "MF3mGyEYCl7XYWbV9V6O"),
    ("👩 [Kadın] Charlotte (Karakter & Sevimli)", "XB0fDUnXU5powFXDhCwa"),
    ("👩 [Kadın] Dorothy (Neşeli & Enerjik)", "ThT5KcBeYPX3keUQqHPh"),
    ("👩 [Kadın] Freya (Gizemli & Derin)", "jsCqWAovK2LkecY7zXl4"),
]

ELEVEN_MALE_VOICES = [
    ("👨 [Erkek] Adam (Derin & Karizmatik)", "pNInz6obpgDQGcFmaJgB"),
    ("👨 [Erkek] Antoni (Genç & Dinamik)", "ErXwobaYiN019PkySvjV"),
    ("👨 [Erkek] Josh (Samimi & Doğal)", "TxGEqnHWrfWFTfGW9XjX"),
    ("👨 [Erkek] Arnold (Tok & Güçlü)", "VR6AewLTigWG4xSOukaG"),
    ("👨 [Erkek] Sam (Dengeli & Anlatıcı)", "yoZ06aMxZJJ28mfd3POQ"),
    ("👨 [Erkek] George (Olgun & Bilge)", "JBFqnCBsd6RMkjVDRZzb"),
]

EDGE_FEMALE_VOICES = [
    ("👩 [Kadın] Emel (Microsoft Neural)", "tr-TR-EmelNeural"),
]

EDGE_MALE_VOICES = [
    ("👨 [Erkek] Ahmet (Microsoft Neural)", "tr-TR-AhmetNeural"),
]

PIPER_FEMALE_VOICES = [
    ("👩 [Kadın] Piper DFKI (Yerel - Canlı & Net)", "piper_dfki"),
]

PIPER_MALE_VOICES = [
    ("👨 [Erkek] Piper Fahrettin (Yerel - Tok & Karizmatik)", "piper_fahrettin"),
]

GTTS_FEMALE_VOICES = [
    ("👩 [Kadın] Google Standart (Web Bulut)", "gtts_female"),
]

GTTS_MALE_VOICES = [
    ("👨 [Erkek] Google Tok Erkek (Web Bulut)", "gtts_male"),
]

GTTS_VOICES = GTTS_FEMALE_VOICES + GTTS_MALE_VOICES

KOKORO_FEMALE_VOICES = [
    ("👩 [Kadın] Kokoro Bella (Amerikan - Canlı & Genç)", "af_bella"),
    ("👩 [Kadın] Kokoro Sarah (Amerikan - Net & Doğal)", "af_sarah"),
    ("👩 [Kadın] Kokoro Nicole (Amerikan - Fısıltılı & Yumuşak)", "af_nicole"),
    ("👩 [Kadın] Kokoro Sky (Amerikan - Neşeli & Taze)", "af_sky"),
    ("👩 [Kadın] Kokoro Emma (İngiliz - Zarif & Klasik)", "bf_emma"),
    ("👩 [Kadın] Kokoro Isabella (İngiliz - Karakter & Net)", "bf_isabella"),
]

KOKORO_MALE_VOICES = [
    ("👨 [Erkek] Kokoro Adam (Amerikan - Derin & Karizmatik)", "am_adam"),
    ("👨 [Erkek] Kokoro Michael (Amerikan - Sıcak & Anlatıcı)", "am_michael"),
    ("👨 [Erkek] Kokoro Fenrir (Amerikan - Güçlü & Tok)", "am_fenrir"),
    ("👨 [Erkek] Kokoro Liam (Amerikan - Genç & Dinamik)", "am_liam"),
    ("👨 [Erkek] Kokoro George (İngiliz - Karizmatik & Olgun)", "bm_george"),
    ("👨 [Erkek] Kokoro Lewis (İngiliz - Dinamik & Canlı)", "bm_lewis"),
]

KOKORO_VOICES = KOKORO_FEMALE_VOICES + KOKORO_MALE_VOICES

class TTSEngine:
    """
    Ultra-low latency, multi-provider neural voice TTS engine.
    Supports:
      1. Edge-TTS (Free - Microsoft Emel & Ahmet)
      2. Google Cloud TTS (Chirp 3 HD & Wavenet)
      3. ElevenLabs (Ultra-Realistic AI - Turbo v2.5 & Multilingual v2)
    Instantly interrupts old lines when a new subtitle appears on screen (Zero queuing / lag).
    """
    EDGE_VOICE_FEMALE = "tr-TR-EmelNeural"
    EDGE_VOICE_MALE = "tr-TR-AhmetNeural"

    GOOGLE_VOICE_FEMALE = "tr-TR-Chirp3-HD-Aoede"
    GOOGLE_VOICE_MALE = "tr-TR-Chirp3-HD-Fenrir"
    GOOGLE_WAVENET_FEMALE = "tr-TR-Wavenet-A"
    GOOGLE_WAVENET_MALE = "tr-TR-Wavenet-B"

    ELEVEN_VOICE_FEMALE = "21m00Tcm4TlvDq8ikWAM"  # Rachel
    ELEVEN_VOICE_MALE = "pNInz6obpgDQGcFmaJgB"    # Adam

    COMMON_MALE_NAMES = {
        "barney", "isaac", "john", "jack", "david", "mike", "mark", "alex",
        "sam", "tom", "chris", "steve", "brad", "bob", "jerome", "phil", "adam",
        "erik", "fenrir", "josh", "arnold", "george", "gareth", "gaz", "luke",
        "daniel", "michael", "james", "robert", "william", "richard", "joseph",
        "thomas", "charles", "anthony", "paul", "kevin", "brian", "jason", "eric",
        "justin", "ryan", "gary", "scott", "brandon", "ben", "lucas", "henry",
        "arthur", "vincent", "victor", "leo", "leon", "klaus", "marcus", "finn",
        "miles", "jasper", "dean", "zane", "derek", "grant", "troy", "clark",
        "hugh", "kurt", "brett", "lance", "wade", "reid", "ross", "dane", "drew",
        "quinn", "heath", "nash", "dax", "cruz", "jett", "knox", "liam", "noah",
        "oliver", "elias", "dante", "dylan", "cole", "blake", "chase", "tristan",
        "colin", "dominic", "carter", "wyatt", "owen", "ian", "connor", "travis",
        "mason", "hunter", "bobby", "johnny", "bradley", "martin", "tyler", "aaron",
        "peter", "kyle", "walter", "ethan", "erhan", "baran", "jeremy", "christian", "sean", "austin",
        "joe", "jordan", "billy", "albert", "bruce", "willie", "logan", "alan",
        "wayne", "roy", "ralph", "randy", "eugene", "russell", "louis", "philip",
        "mc", "player", "guy", "boy", "man", "brother", "father", "son", "uncle",
        "mr", "sir", "cop", "detective", "guard", "husband", "boyfriend", "boss"
    }

    COMMON_FEMALE_NAMES = {
        "mia", "susan", "elena", "sarah", "emma", "olivia", "eva", "sophia",
        "diana", "lena", "charlotte", "amelia", "isabella", "ava", "harper", "evelyn", "abigail",
        "emily", "ella", "elizabeth", "camila", "luna", "sofia", "avery", "mila",
        "aria", "scarlett", "penelope", "layla", "chloe", "victoria", "madison",
        "eleanor", "grace", "nora", "riley", "zoey", "hannah", "hazel", "lily",
        "ellie", "violet", "lillian", "zoe", "stella", "aurora", "natalie", "emilia",
        "everly", "leah", "aubrey", "willow", "addison", "lucy", "audrey", "bella",
        "claire", "skylar", "isla", "genesis", "naomi", "caroline", "eliana", "anna",
        "maya", "valentina", "ruby", "kennedy", "ivy", "ariana", "aimee", "alice",
        "cora", "madelyn", "allison", "hailey", "gabriella", "reagan", "adeline",
        "katherine", "isabelle", "mary", "clara", "hadley", "melanie", "mackenzie",
        "delilah", "faith", "rose", "rachel", "jessica", "ashley", "amanda", "brittany", "jo",
        "megan", "jennifer", "stephanie", "nicole", "amber", "danielle", "heather",
        "melissa", "lauren", "kayla", "tiffany", "girl", "woman", "sister", "mother",
        "daughter", "aunt", "mrs", "ms", "miss", "lady", "queen", "nurse", "wife", "girlfriend"
    }

    MALE_VOICE_IDENTIFIERS = {
        "ahmet", "fenrir", "puck", "orus", "wavenet-b", "wavenet-e",
        "pninz6obpgdqgcfmajgb", "erxwobayin019pkysvjv", "txgeqnhwrfwftfgw9xjx",
        "vr6aewltigwg4xsoukag", "yoz06amxzjj28mfd3poq", "jbfqncbsd6rmkjvdrzzb",
        "adam", "antoni", "josh", "arnold", "sam", "george",
        "fahrettin", "piper_fahrettin", "gtts_male",
        "am_", "bm_", "kokoro_am", "kokoro_bm"
    }

    def __init__(self, voice=EDGE_VOICE_FEMALE, enabled=True, character_mode=True, character_voices=None,
                 on_new_character=None, read_full_text=False, rate="+15%",
                 provider="edge_tts", google_key="", elevenlabs_key="",
                 google_female="tr-TR-Chirp3-HD-Aoede", google_male="tr-TR-Chirp3-HD-Fenrir",
                 eleven_female="21m00Tcm4TlvDq8ikWAM", eleven_male="pNInz6obpgDQGcFmaJgB",
                 eleven_model="eleven_turbo_v2_5", narrator_gender="male",
                 piper_female="piper_dfki", piper_male="piper_fahrettin",
                 kokoro_female="af_bella", kokoro_male="am_adam"):
        self.default_voice = voice
        self.enabled = enabled
        self.character_mode = character_mode
        self.character_voices = character_voices if character_voices is not None else {}
        self.on_new_character = on_new_character
        self.read_full_text = read_full_text
        self.narrator_gender = narrator_gender if narrator_gender else "male"

        # Provider & Keys
        self.provider = provider  # "edge_tts", "piper", "kokoro", "gtts", "google_chirp", "elevenlabs"
        self.google_key = google_key.strip() if google_key else ""
        self.elevenlabs_key = elevenlabs_key.strip() if elevenlabs_key else ""
        self.google_female = google_female if google_female else self.GOOGLE_VOICE_FEMALE
        self.google_male = google_male if google_male else self.GOOGLE_VOICE_MALE
        self.eleven_female = eleven_female if eleven_female else self.ELEVEN_VOICE_FEMALE
        self.eleven_male = eleven_male if eleven_male else self.ELEVEN_VOICE_MALE
        self.eleven_model = eleven_model if eleven_model else "eleven_turbo_v2_5"
        self.piper_female = piper_female if piper_female else "piper_dfki"
        self.piper_male = piper_male if piper_male else "piper_fahrettin"
        self.kokoro_female = kokoro_female if kokoro_female else "af_bella"
        self.kokoro_male = kokoro_male if kokoro_male else "am_adam"

        # Piper local model cache & synchronization lock
        self._piper_voices = {}
        self._piper_lock = threading.Lock()

        # Kokoro local model instance & synchronization lock
        self._kokoro = None
        self._kokoro_lock = threading.Lock()
        self._kokoro_downloading = False

        # Configurable speech rate (+0% normal, +15% default fluent, +25% fast)
        self.rate = rate if rate else "+15%"
        self.volume = "+0%"
        self.winmm = ctypes.windll.winmm
        self.speech_token = 0
        self.active_alias = None
        self.active_file = None
        self.open_aliases = set()
        self.old_files = []
        self._lock = threading.Lock()
        self.last_credit_cost = 0
        self.total_session_credits = 0
        # Google Chirp session counters
        self._google_synth_count = 0
        self._google_char_count = 0

        # Film & Movie Dubbing Sequential Speech Queue
        self.queue_mode = True  # Sequential playback without cutting off lines in films
        self._speech_queue = queue.Queue()
        self._queue_worker_thread = None
        self._queue_stop_event = threading.Event()
        self._ensure_queue_worker()

    def set_queue_mode(self, enabled: bool):
        """Enables or disables sequential queued playback (Film/Dubbing mode)."""
        self.queue_mode = bool(enabled)
        if self.queue_mode:
            self._ensure_queue_worker()
        else:
            self.stop()

    def get_queue_size(self):
        """Returns number of dialogue lines waiting in queue."""
        return self._speech_queue.qsize()

    def _ensure_queue_worker(self):
        with self._lock:
            if self._queue_worker_thread is None or not self._queue_worker_thread.is_alive():
                self._queue_stop_event.clear()
                self._queue_worker_thread = threading.Thread(target=self._queue_worker_loop, daemon=True)
                self._queue_worker_thread.start()

    def _queue_worker_loop(self):
        while not self._queue_stop_event.is_set():
            try:
                item = self._speech_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            if item is None:
                break

            text, on_speak_info, gender, custom_rate, item_token = item

            # If user called stop() after this was queued, discard!
            with self._lock:
                if item_token != self.speech_token or not self.enabled:
                    self._speech_queue.task_done()
                    continue

            try:
                self._speak_worker(
                    full_text=text,
                    my_token=item_token,
                    on_speak_info=on_speak_info,
                    gender=gender,
                    custom_rate=custom_rate,
                    wait_finish=True
                )
            except Exception as e:
                print(f"[Queue Worker Error]: {e}")
            finally:
                self._speech_queue.task_done()

    def set_narrator_gender(self, gender):
        self.narrator_gender = gender if gender in ("male", "female") else "male"

    def get_provider_title(self):
        if self.provider == "piper":
            return "Piper TTS (Yerel Offline)"
        elif self.provider == "kokoro":
            return "Kokoro TTS (Yerel Ultra AI Global)"
        elif self.provider == "gtts":
            return "Google Çeviri TTS (Web)"
        elif self.provider == "google_chirp":
            return "Google Chirp 3 HD"
        elif self.provider == "elevenlabs":
            if "flash" in self.eleven_model:
                mod = "Flash v2.5"
            else:
                mod = "Turbo v2.5"
            return f"ElevenLabs ({mod})"
        return "Edge-TTS"

    def get_voice_friendly_name(self, voice_id):
        if not voice_id:
            return "Bilinmeyen"
        if voice_id == "piper_fahrettin":
            return "Fahrettin (Yerel)"
        elif voice_id == "piper_dfki":
            return "DFKI (Yerel Kadın Filtreli)"
        elif voice_id in ("gtts_female", "gtts_tr"):
            return "Google Kadın"
        elif voice_id == "gtts_male":
            return "Google Erkek"
        for cat in (GOOGLE_FEMALE_VOICES, GOOGLE_MALE_VOICES, ELEVEN_FEMALE_VOICES, ELEVEN_MALE_VOICES, EDGE_FEMALE_VOICES, EDGE_MALE_VOICES, PIPER_FEMALE_VOICES, PIPER_MALE_VOICES, GTTS_VOICES, KOKORO_VOICES):
            for label, vid in cat:
                if vid == voice_id:
                    clean = label.replace("👩 [Kadın] ", "").replace("👨 [Erkek] ", "").replace("🌐 [Google Web] ", "").split("(")[0].replace("Chirp 3 HD - ", "").strip()
                    return clean
        if "Emel" in voice_id: return "Emel"
        if "Ahmet" in voice_id: return "Ahmet"
        return voice_id[:8]

    def check_elevenlabs_balance(self):
        """Attempts to fetch current subscription remaining credits if user_read permission is enabled on API key."""
        if not self.elevenlabs_key:
            return None
        try:
            url = "https://api.elevenlabs.io/v1/user/subscription"
            headers = {"xi-api-key": self.elevenlabs_key}
            r = requests.get(url, headers=headers, timeout=4)
            if r.status_code == 200:
                data = r.json()
                total = data.get("character_limit", 0)
                used = data.get("character_count", 0)
                return max(0, total - used), total
        except Exception:
            pass
        return None

    def set_provider(self, provider):
        self.provider = provider

    def set_google_key(self, key):
        self.google_key = key.strip() if key else ""

    def set_elevenlabs_key(self, key):
        self.elevenlabs_key = key.strip() if key else ""

    def set_elevenlabs_model(self, model_id):
        self.eleven_model = model_id if model_id else "eleven_turbo_v2_5"

    def set_piper_voices(self, female, male):
        self.piper_female = female
        self.piper_male = male

    def set_google_voices(self, female, male):
        self.google_female = female
        self.google_male = male

    def set_elevenlabs_voices(self, female, male):
        self.eleven_female = female
        self.eleven_male = male

    def set_kokoro_voices(self, female, male):
        self.kokoro_female = female
        self.kokoro_male = male

    def is_kokoro_installed(self):
        """Checks whether Kokoro-v1.0 model and voices.bin are downloaded and ready."""
        model_int8 = os.path.join(KOKORO_MODELS_DIR, "kokoro-v1.0.int8.onnx")
        model_full = os.path.join(KOKORO_MODELS_DIR, "kokoro-v1.0.onnx")
        voices_bin = os.path.join(KOKORO_MODELS_DIR, "voices-v1.0.bin")
        has_model = (os.path.exists(model_int8) and os.path.getsize(model_int8) > 10_000_000) or \
                    (os.path.exists(model_full) and os.path.getsize(model_full) > 50_000_000)
        has_voices = os.path.exists(voices_bin) and os.path.getsize(voices_bin) > 5_000_000
        return has_model and has_voices

    def _get_kokoro_paths(self):
        model_int8 = os.path.join(KOKORO_MODELS_DIR, "kokoro-v1.0.int8.onnx")
        model_full = os.path.join(KOKORO_MODELS_DIR, "kokoro-v1.0.onnx")
        voices_bin = os.path.join(KOKORO_MODELS_DIR, "voices-v1.0.bin")
        if os.path.exists(model_int8) and os.path.getsize(model_int8) > 10_000_000:
            return model_int8, voices_bin
        if os.path.exists(model_full) and os.path.getsize(model_full) > 50_000_000:
            return model_full, voices_bin
        return None, None

    def download_kokoro_model(self, progress_callback=None):
        """
        Downloads Kokoro-v1.0 ONNX model (int8 quantized ~88MB) and voices-v1.0.bin (~27MB).
        progress_callback: fn(percent: int, message: str)
        Returns: (bool success, str message)
        """
        if self._kokoro_downloading:
            return False, "İndirme işlemi zaten devam ediyor."
        self._kokoro_downloading = True
        try:
            os.makedirs(KOKORO_MODELS_DIR, exist_ok=True)
            files = [
                ("kokoro-v1.0.int8.onnx", "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx", "Kokoro Model (~88 MB)"),
                ("voices-v1.0.bin", "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin", "Kokoro Ses Kütüphanesi (~27 MB)")
            ]
            for idx, (filename, url, desc) in enumerate(files):
                target_path = os.path.join(KOKORO_MODELS_DIR, filename)
                start_p = 0 if idx == 0 else 75
                end_p = 75 if idx == 0 else 100
                tmp_path = target_path + ".tmp"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    total_len = int(resp.headers.get("content-length", 0))
                    downloaded = 0
                    with open(tmp_path, "wb") as f:
                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_len > 0 and progress_callback:
                                ratio = downloaded / total_len
                                pct = int(start_p + ratio * (end_p - start_p))
                                mb_cur = downloaded / (1024 * 1024)
                                mb_tot = total_len / (1024 * 1024)
                                progress_callback(pct, f"{desc}: {mb_cur:.1f}/{mb_tot:.1f} MB (%{pct})")
                if os.path.exists(target_path):
                    os.remove(target_path)
                os.rename(tmp_path, target_path)

            # Pre-initialize Kokoro in memory once downloaded
            try:
                self._init_kokoro()
            except Exception:
                pass

            if progress_callback:
                progress_callback(100, "Kokoro modeli başarıyla kuruldu!")
            return True, "Başarılı"
        except Exception as e:
            return False, str(e)
        finally:
            self._kokoro_downloading = False

    def set_rate(self, rate_str):
        self.rate = rate_str

    def get_rate_multiplier(self, override_rate=None):
        """Converts percentage string (e.g. '+15%', '+0%', '-10%') to numeric speed multiplier."""
        try:
            target = override_rate if override_rate is not None else self.rate
            clean = str(target).replace("%", "").strip()
            val = float(clean)
            return max(0.5, min(2.0, 1.0 + (val / 100.0)))
        except Exception:
            return 1.15

    def set_voice(self, voice_name):
        self.default_voice = voice_name

    def set_default_voice(self, voice_name):
        self.default_voice = voice_name

    def set_enabled(self, enabled):
        self.enabled = enabled
        if not enabled:
            self.stop()

    def set_character_mode(self, enabled):
        self.character_mode = bool(enabled)

    def set_read_full_text(self, enabled):
        self.read_full_text = enabled

    def set_character_voices(self, mapping):
        self.character_voices = mapping

    def assign_character_voice(self, character_name, voice):
        key = character_name.strip().lower()
        self.character_voices[key] = voice

    def _is_male_voice(self, voice_str):
        if not voice_str:
            return False
        v_low = voice_str.lower()
        return any(m in v_low for m in self.MALE_VOICE_IDENTIFIERS)

    def _stop_audio_devices(self):
        """Instantly terminates all playing audio in the process via Windows MCI."""
        # 1. Stop and close all specifically opened aliases
        for alias in list(self.open_aliases):
            try:
                self.winmm.mciSendStringW(f"stop {alias}", None, 0, None)
                self.winmm.mciSendStringW(f"close {alias}", None, 0, None)
            except Exception:
                pass
        self.open_aliases.clear()

        # 2. Stop and close active alias if any
        if self.active_alias:
            try:
                self.winmm.mciSendStringW(f"stop {self.active_alias}", None, 0, None)
                self.winmm.mciSendStringW(f"close {self.active_alias}", None, 0, None)
            except Exception:
                pass
            self.active_alias = None

        # 3. Global stop all and close all to ensure total process-wide audio kill
        try:
            self.winmm.mciSendStringW("stop all", None, 0, None)
            self.winmm.mciSendStringW("close all", None, 0, None)
        except Exception:
            pass

        # 4. Clean up old temporary files safely
        for path in list(self.old_files):
            try:
                if os.path.exists(path):
                    os.remove(path)
                self.old_files.remove(path)
            except Exception:
                pass

    def _prune_audio_cache(self, max_files=300):
        """Drop the oldest cached clips once the folder grows past max_files."""
        try:
            entries = []
            for name in os.listdir(AUDIO_CACHE_DIR):
                path = os.path.join(AUDIO_CACHE_DIR, name)
                if os.path.isfile(path):
                    entries.append((os.path.getmtime(path), path))
            extra = len(entries) - max_files
            if extra <= 0:
                return
            entries.sort()
            for _, path in entries[:extra]:
                try:
                    os.remove(path)
                except Exception:
                    pass
        except Exception:
            pass

    def stop(self):
        """Immediately halts active audio and cancels all pending/queued speech."""
        with self._lock:
            self.speech_token += 1  # Invalidate any in-flight background worker thread
            while not self._speech_queue.empty():
                try:
                    self._speech_queue.get_nowait()
                    self._speech_queue.task_done()
                except Exception:
                    break
            self._stop_audio_devices()

    def parse_speaker_and_text(self, text):
        """
        Extracts speaker name (including thoughts/parentheses) and dialogue.
        e.g. "Mia (düşüncesi): Hımm..." -> ("Mia (düşüncesi)", "Hımm...")
             "Phil: You're serious?" -> ("Phil", "You're serious?")
             "**Baran**: **(Ah... Boşalıyorum......)**" -> ("Baran", "**(Ah... Boşalıyorum......)**")
             "Gerçekten ciddi misin?" -> (None, "Gerçekten ciddi misin?")
        """
        if not text:
            return None, ""
        # If character mode is disabled (Movie/Dizi dubbing), never treat any colons or text as character nameplates!
        if not getattr(self, "character_mode", True):
            return None, text.strip()

        # Match speaker name, supporting optional markdown bold/italic asterisks.
        # Only treat colon (: or ：) as speaker nameplate separator so that movie dialogue dashes (- Tanrım. - Delireceğiz)
        # are never misidentified as character names!
        match = re.match(r"^\[?\*?([A-Za-zÇĞİÖŞÜçğıöşü0-9_\s\(\)\.]{2,30})\*?\]?\s*[:：]\s*(.*)$", text.strip(), re.DOTALL)
        if match:
            spk = match.group(1).strip(" *")
            dlg = match.group(2).strip()

            # Safeguards against OCR colons in natural dialogue:
            # 1. Real visual novel character names are short (1-3 words max, e.g. "Mia", "Barney", "Dedektif Ryan")
            spk_words = spk.split()
            if len(spk_words) > 3 or len(spk) > 22:
                return None, text.strip()

            # 2. Reject common conversational Turkish words, verbs, pronouns, question particles
            NON_SPEAKER_WORDS = {
                "mi", "mı", "mu", "mü", "önce", "sonra", "kartı", "kadar", "olan", "olanlar",
                "diye", "diyeceğim", "konuşayım", "var", "yok", "için", "gibi", "kaldı", "indir",
                "tamam", "güzel", "hadi", "evet", "hayır", "sen", "ben", "biz", "siz", "hepsi",
                "şöyle", "böyle", "nasıl", "neden", "çünkü", "ama", "fakat", "lakin", "bak", "bakın"
            }
            if any(w.lower() in NON_SPEAKER_WORDS for w in spk_words):
                return None, text.strip()

            # If dlg still starts with the same speaker name (e.g. "Diana: Oh, gerçekten mi?"):
            while dlg:
                m_sub = re.match(r"^\[?\*?" + re.escape(spk) + r"\*?\]?\s*[:：]\s*(.*)$", dlg, re.IGNORECASE | re.DOTALL)
                if m_sub:
                    dlg = m_sub.group(1).strip()
                else:
                    break
            # If dlg is empty or identical to spk (e.g. "Diana" speaking "Diana"):
            norm_spk = re.sub(r'[^a-zA-Z0-9]+', '', spk).lower()
            norm_dlg = re.sub(r'[^a-zA-Z0-9]+', '', dlg).lower()
            if not norm_dlg or norm_dlg == norm_spk:
                return spk, ""
            return spk, dlg
        return None, text.strip()

    @staticmethod
    def clean_text_for_speech(text):
        """
        Sanitizes text specifically for natural neural speech synthesis:
        1. Strips markdown asterisks (*, **, ***) so TTS never pronounces 'yıldız'.
        2. Converts consecutive dots (..., .....) and ellipses to natural pause commas (', ')
           so TTS never pronounces 'nokta' or creates robotic stutter.
        3. Strips unpronounceable formatting symbols (~, `, #, ^, <>, {}, [], (), quotes).
        4. Cleans trailing dots/commas from sentence endings so the voice stops smoothly.
        5. Preserves Turkish suffixes with apostrophes (e.g. Baran'ın, Ahmet'e).
        6. Converts multi-speaker movie dialogue dashes (- Line 1 - Line 2) into natural pause commas.
        """
        if not text:
            return ""

        # Normalize unicode ellipsis and dashes
        text = text.replace("…", "...").replace("—", ", ").replace("–", ", ").replace("―", ", ")

        # Strip bullet points and unicode decorations
        text = re.sub(r'[•▪▫◆◇●○]', ' ', text)

        # Convert movie dialogue dashes (- Sentence 1 - Sentence 2 or \n- Sentence 2) into natural breathing pause commas
        text = re.sub(r'(?:\r?\n|\s+)-\s+', ', ', text)
        text = re.sub(r'^\s*-\s*', '', text)

        # Fix intra-word hyphens from OCR e.g. and-lemoh -> and lemoh, the-home -> the home, for -me -> for me
        text = re.sub(r'(\b[a-zA-ZçğıöşüÇĞİÖŞÜ]+)-([a-zA-ZçğıöşüÇĞİÖŞÜ]+\b)', r'\1 \2', text)
        text = re.sub(r'\s*-\s*', ' ', text)

        # Remove markdown asterisks, tildes, backticks, hashtags, angle brackets, braces, brackets, parentheses
        text = re.sub(r'[*~`#^<>{}\[\]\(\)]+', ' ', text)

        # Quotes: remove single and double quotes not between letters (preserve Baran'ın)
        text = re.sub(r'(?<![a-zA-ZçğıöşüÇĞİÖŞÜ0-9])[\'\"]|[\'\"](?![a-zA-ZçğıöşüÇĞİÖŞÜ0-9])', ' ', text)

        # Replace 2 or more dots with a comma and space for natural breathing pause
        text = re.sub(r'\.{2,}', ', ', text)

        # If a single dot is attached directly between letters without space (e.g. haa.haa), replace with comma
        text = re.sub(r'\.(?=[a-zA-ZçğıöşüÇĞİÖŞÜ])', ', ', text)

        # Clean dashes, slashes, backslashes, underscores, equals
        text = re.sub(r'[\/\\\|\_\=\-]+', ' ', text)

        # Normalize multiple punctuation marks
        text = re.sub(r'!+', '!', text)
        text = re.sub(r'\?+', '?', text)
        text = re.sub(r',\s*,+', ', ', text)

        # Strip leading punctuation/symbols
        text = re.sub(r'^\s*[,;\:\.\!\?\-]+', '', text)

        # Strip trailing commas, periods, colons, dots from the end so TTS stops smoothly without saying 'nokta'
        text = re.sub(r'[,\.\:\;\-\s]+$', '', text)

        # Collapse whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def resolve_voice_for_speaker(self, speaker, override_gender=None):
        """
        Resolves appropriate voice based on speaker, dynamic gender context, and active TTS provider.
        Returns: (voice_id, role_label, voice_display_name)
        """
        # Active provider defaults
        if self.provider == "piper":
            def_female = self.piper_female or "piper_dfki"
            def_male = self.piper_male or "piper_fahrettin"
        elif self.provider == "gtts":
            def_female = "gtts_female"
            def_male = "gtts_male"
        elif self.provider == "kokoro":
            def_female = self.kokoro_female or "af_bella"
            def_male = self.kokoro_male or "am_adam"
        elif self.provider == "google_chirp":
            def_female = self.google_female or self.GOOGLE_VOICE_FEMALE
            def_male = self.google_male or self.GOOGLE_VOICE_MALE
        elif self.provider == "elevenlabs":
            def_female = self.eleven_female or self.ELEVEN_VOICE_FEMALE
            def_male = self.eleven_male or self.ELEVEN_VOICE_MALE
        else:
            def_female = self.EDGE_VOICE_FEMALE
            def_male = self.EDGE_VOICE_MALE

        # Narrator / unlabelled line check:
        is_narrator_male = (self.narrator_gender == "male") or self._is_male_voice(self.default_voice)

        # In Film & Dizi Mode (Single Dubber Voice) or when character mode is disabled:
        if not getattr(self, "character_mode", True):
            chosen = def_male if is_narrator_male else def_female
            role = "Dublaj (Erkek)" if is_narrator_male else "Dublaj (Kadın)"
            return chosen, role, self.get_voice_friendly_name(chosen)

        spk_lower = speaker.lower().strip() if speaker else ""

        def _register_if_new(voice_id):
            if speaker and self.character_mode and (spk_lower not in self.character_voices):
                self.character_voices[spk_lower] = voice_id
                if self.on_new_character:
                    self.on_new_character(spk_lower, voice_id)

        # 1. Check explicit character assignments from Dublaj Masası
        if speaker and self.character_mode:
            for char_name, voice_val in self.character_voices.items():
                if char_name in spk_lower or spk_lower == char_name:
                    # If voice is already compatible with current provider, use it directly!
                    if self.provider == "piper" and "piper_" in voice_val:
                        g_lbl = "Erkek" if self._is_male_voice(voice_val) else "Kadın"
                        return voice_val, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(voice_val)
                    elif self.provider == "gtts" and "gtts_" in voice_val:
                        if voice_val == "gtts_tr":
                            is_m = any(m in spk_lower.split() or m == spk_lower for m in self.COMMON_MALE_NAMES)
                            actual_v = "gtts_male" if is_m else "gtts_female"
                            g_lbl = "Erkek" if is_m else "Kadın"
                            return actual_v, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(actual_v)
                        g_lbl = "Erkek" if self._is_male_voice(voice_val) else "Kadın"
                        return voice_val, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(voice_val)
                    elif self.provider == "kokoro" and ("af_" in voice_val or "am_" in voice_val or "bf_" in voice_val or "bm_" in voice_val):
                        g_lbl = "Erkek" if self._is_male_voice(voice_val) else "Kadın"
                        return voice_val, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(voice_val)
                    elif self.provider == "google_chirp" and ("Chirp" in voice_val or "Wavenet" in voice_val):
                        g_lbl = "Erkek" if self._is_male_voice(voice_val) else "Kadın"
                        return voice_val, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(voice_val)
                    elif self.provider == "elevenlabs" and len(voice_val) > 15 and not voice_val.startswith("tr-TR-"):
                        g_lbl = "Erkek" if self._is_male_voice(voice_val) else "Kadın"
                        return voice_val, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(voice_val)
                    elif self.provider == "edge_tts" and voice_val.startswith("tr-TR-") and "Chirp" not in voice_val and "Wavenet" not in voice_val:
                        g_lbl = "Erkek" if self._is_male_voice(voice_val) else "Kadın"
                        return voice_val, f"{speaker} ({g_lbl})", self.get_voice_friendly_name(voice_val)

                    # Otherwise map to gender equivalent of current provider:
                    if self._is_male_voice(voice_val):
                        return def_male, f"{speaker} (Erkek)", self.get_voice_friendly_name(def_male)
                    else:
                        return def_female, f"{speaker} (Kadın)", self.get_voice_friendly_name(def_female)

            # Check known male names (e.g. Gareth, Gaz, Barney, etc.)
            spk_words = spk_lower.split()
            for male_name in self.COMMON_MALE_NAMES:
                if male_name in spk_words or male_name == spk_lower:
                    _register_if_new(def_male)
                    return def_male, f"{speaker} (Erkek)", self.get_voice_friendly_name(def_male)

            # Check known female names (e.g. Mia, Susan, etc.)
            for female_name in self.COMMON_FEMALE_NAMES:
                if female_name in spk_words or female_name == spk_lower:
                    _register_if_new(def_female)
                    return def_female, f"{speaker} (Kadın)", self.get_voice_friendly_name(def_female)

        # 2. Dynamic Gender Switch (from Gemini contextual analysis)
        if override_gender == "female":
            _register_if_new(def_female)
            role = f"{speaker} (Kadın)" if speaker else "Kadın Karakter / Anlatı"
            return def_female, role, self.get_voice_friendly_name(def_female)
        elif override_gender == "male":
            _register_if_new(def_male)
            role = f"{speaker} (Erkek)" if speaker else "Erkek Karakter / Anlatı"
            return def_male, role, self.get_voice_friendly_name(def_male)

        # 3. Default Narrator Fallback
        if speaker and self.character_mode:
            chosen = def_male if is_narrator_male else def_female
            gender_str = "Erkek" if is_narrator_male else "Kadın"
            _register_if_new(chosen)
            return chosen, f"{speaker} ({gender_str})", self.get_voice_friendly_name(chosen)

        if is_narrator_male:
            return def_male, "Anlatıcı / Ana Karakter (Erkek)", self.get_voice_friendly_name(def_male)
        else:
            return def_female, "Anlatıcı / Ana Karakter (Kadın)", self.get_voice_friendly_name(def_female)

    def resolve_speaker_gender(self, speaker, override_gender=None):
        """Returns 'female', 'male', or 'narrator' for the given line."""
        if override_gender in ("female", "male"):
            return override_gender
        if not speaker or not self.character_mode:
            return "narrator"
        _, role_desc, _ = self.resolve_voice_for_speaker(speaker, override_gender=override_gender)
        if "(Kadın)" in role_desc:
            return "female"
        elif "(Erkek)" in role_desc:
            return "male"
        return "narrator"

    @staticmethod
    def _ensure_piper_model(model_name):
        """Downloads Piper ONNX model & config if missing from disk."""
        os.makedirs(PIPER_MODELS_DIR, exist_ok=True)
        model_file = os.path.join(PIPER_MODELS_DIR, f"{model_name}.onnx")
        json_file = os.path.join(PIPER_MODELS_DIR, f"{model_name}.onnx.json")

        if os.path.exists(model_file) and os.path.exists(json_file) and os.path.getsize(model_file) > 1000:
            return

        urls = {
            "tr_TR-fahrettin-medium": {
                "onnx": "https://huggingface.co/csukuangfj/vits-piper-tr_TR-fahrettin-medium/resolve/main/tr_TR-fahrettin-medium.onnx",
                "json": "https://huggingface.co/csukuangfj/vits-piper-tr_TR-fahrettin-medium/resolve/main/tr_TR-fahrettin-medium.onnx.json"
            },
            "tr_TR-dfki-medium": {
                "onnx": "https://huggingface.co/rhasspy/piper-voices/resolve/main/tr/tr_TR/dfki/medium/tr_TR-dfki-medium.onnx",
                "json": "https://huggingface.co/rhasspy/piper-voices/resolve/main/tr/tr_TR/dfki/medium/tr_TR-dfki-medium.onnx.json"
            }
        }
        cfg = urls.get(model_name)
        if not cfg:
            raise ValueError(f"Bilinmeyen Piper modeli: {model_name}")

        for fpath, url in [(model_file, cfg["onnx"]), (json_file, cfg["json"])]:
            if not os.path.exists(fpath) or os.path.getsize(fpath) < 100:
                resp = requests.get(url, stream=True, allow_redirects=True, timeout=60)
                resp.raise_for_status()
                with open(fpath, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)

    def _synthesize_piper(self, text, voice_name, temp_file, custom_rate=None):
        """Synthesizes text using local offline Piper neural TTS engine (ONNX)."""
        try:
            PiperVoice = _piper_voice_cls()
        except Exception:
            raise RuntimeError("piper-tts kütüphanesi kurulu değil!")

        is_female = ("dfki" in str(voice_name).lower()) or (not self._is_male_voice(voice_name))
        model_name = "tr_TR-dfki-medium" if is_female else "tr_TR-fahrettin-medium"
        model_path = os.path.join(PIPER_MODELS_DIR, f"{model_name}.onnx")
        config_path = os.path.join(PIPER_MODELS_DIR, f"{model_name}.onnx.json")

        if not os.path.exists(model_path) or not os.path.exists(config_path):
            self._ensure_piper_model(model_name)

        with self._piper_lock:
            if model_name not in self._piper_voices:
                self._piper_voices[model_name] = PiperVoice.load(model_path, config_path=config_path)
            voice = self._piper_voices[model_name]

        rate_mult = self.get_rate_multiplier(override_rate=custom_rate)

        # For female character voices:
        # Since Piper's official Turkish dataset only contains male speakers (DFKI & Fahrettin),
        # we apply an acoustic pitch-shift to DFKI (+23% frequency shift with speed compensation)
        # to cleanly transform it into a natural, distinct feminine voice!
        if is_female:
            try:
                from piper import SynthesisConfig
                target_len = max(0.6, min(1.8, 1.23 / rate_mult))
                syn_cfg = SynthesisConfig(length_scale=target_len)
            except Exception:
                syn_cfg = None

            raw_temp = temp_file + ".raw.wav"
            with wave.open(raw_temp, "wb") as wav_file:
                if syn_cfg:
                    voice.synthesize_wav(text, wav_file, syn_config=syn_cfg)
                else:
                    voice.synthesize_wav(text, wav_file)

            # Rewrite sample rate in WAV header to shift pitch up into female register
            with wave.open(raw_temp, "rb") as r:
                params = list(r.getparams())
                frames = r.readframes(r.getnframes())

            params[2] = int(params[2] * 1.23)  # ~27,100 Hz: shifts pitch up into feminine voice register
            with wave.open(temp_file, "wb") as w:
                w.setparams(params)
                w.writeframes(frames)

            try:
                if os.path.exists(raw_temp):
                    os.remove(raw_temp)
            except Exception:
                pass
        else:
            try:
                from piper import SynthesisConfig
                target_len = max(0.5, min(1.6, 1.0 / rate_mult))
                syn_cfg = SynthesisConfig(length_scale=target_len)
            except Exception:
                syn_cfg = None

            with wave.open(temp_file, "wb") as wav_file:
                if syn_cfg:
                    voice.synthesize_wav(text, wav_file, syn_config=syn_cfg)
                else:
                    voice.synthesize_wav(text, wav_file)
        return True

    def _synthesize_gtts(self, text, voice_name, temp_file, custom_rate=None):
        """
        Synthesizes text using Google Translate web TTS (free, no API key).
        Supports:
          1. Dynamic speedup via ffmpeg atempo according to self.rate (+15%, +25%, +35% etc.).
          2. Gender distinction:
             - gtts_female: Original sweet Google web voice with speed optimization.
             - gtts_male: Resonant masculine pitch shift (~0.84x frequency) with speed optimization.
        """
        if gTTS is None:
            raise RuntimeError("gTTS kütüphanesi kurulu değil!")

        # 1. Download base audio from Google Translate
        raw_temp = temp_file + ".raw.mp3"
        tts = gTTS(text=text, lang="tr")
        tts.save(raw_temp)

        rate_mult = self.get_rate_multiplier(override_rate=custom_rate)
        is_male = ("male" in str(voice_name).lower()) or self._is_male_voice(voice_name)

        # 2. Use ffmpeg to accelerate speech and/or apply masculine pitch
        try:
            import subprocess
            if is_male:
                # Masculine pitch shift (~0.84) + speedup
                pitch_factor = 0.84
                target_tempo = max(0.5, min(2.0, rate_mult / pitch_factor))
                filter_chain = f"asetrate=24000*{pitch_factor},aresample=24000,atempo={target_tempo}"
            else:
                # Female / standard speedup
                target_tempo = max(0.5, min(2.0, rate_mult))
                filter_chain = f"atempo={target_tempo}"

            cmd = [
                "ffmpeg", "-y", "-i", raw_temp,
                "-filter:a", filter_chain,
                temp_file
            ]
            run_kwargs = {"capture_output": True, "timeout": 6}
            if os.name == "nt":
                run_kwargs["creationflags"] = 0x08000000
            res = subprocess.run(cmd, **run_kwargs)
            if res.returncode == 0 and os.path.exists(temp_file) and os.path.getsize(temp_file) > 100:
                try:
                    if os.path.exists(raw_temp):
                        os.remove(raw_temp)
                except Exception:
                    pass
                return True
        except Exception as fe:
            print(f"[gTTS Post-Process Error]: {fe}")

        # Fallback: if ffmpeg fails, copy raw_temp directly
        if os.path.exists(raw_temp):
            shutil.copyfile(raw_temp, temp_file)
            try:
                os.remove(raw_temp)
            except Exception:
                pass
        return True

    def _synthesize_edge(self, text, voice_name, temp_file, custom_rate=None):
        """Synthesizes text using Microsoft Edge-TTS (Free)."""
        rate_str = custom_rate if custom_rate is not None else self.rate
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            communicate = edge_tts.Communicate(
                text=text,
                voice=voice_name,
                rate=rate_str,
                volume=self.volume
            )
            loop.run_until_complete(communicate.save(temp_file))
            return True
        finally:
            loop.close()

    def _synthesize_google(self, text, voice_name, temp_file, custom_rate=None):
        """Synthesizes text using Google Cloud Text-to-Speech REST API (Chirp 3 HD & Wavenet)."""
        if not self.google_key:
            raise ValueError("Google Cloud TTS API anahtarı boş!")

        url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={self.google_key}"
        rate_float = self.get_rate_multiplier(override_rate=custom_rate)

        def do_request(voice):
            body = {
                "input": {"text": text},
                "voice": {
                    "languageCode": "tr-TR",
                    "name": voice
                },
                "audioConfig": {
                    "audioEncoding": "MP3",
                    "speakingRate": rate_float
                }
            }
            return requests.post(url, json=body, timeout=10)

        resp = do_request(voice_name)
        if resp.status_code != 200:
            print(f"[Google TTS Uyarı]: '{voice_name}' sesi başarısız ({resp.status_code}): {resp.text[:120]}. Wavenet deneniyor...")
            fb_voice = self.GOOGLE_WAVENET_MALE if self._is_male_voice(voice_name) else self.GOOGLE_WAVENET_FEMALE
            resp = do_request(fb_voice)

        if resp.status_code == 200:
            data = resp.json()
            if "audioContent" in data:
                audio_bytes = base64.b64decode(data["audioContent"])
                with open(temp_file, "wb") as f:
                    f.write(audio_bytes)
                # Track session usage
                self._google_synth_count += 1
                self._google_char_count += len(text)
                return True
        raise RuntimeError(f"Google Cloud TTS API Hatası ({resp.status_code}): {resp.text[:150]}")


    def _synthesize_elevenlabs(self, text, voice_id, temp_file, custom_rate=None):
        """Synthesizes text using ElevenLabs REST API (Turbo v2.5 with Multilingual v2 fallback)."""
        if not self.elevenlabs_key:
            raise ValueError("ElevenLabs API anahtarı boş!")

        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": self.elevenlabs_key
        }
        # ElevenLabs official speed setting strictly enforces: 0.70 <= speed <= 1.20
        rate_float = max(0.70, min(1.20, self.get_rate_multiplier(override_rate=custom_rate)))
        model = self.eleven_model if self.eleven_model else "eleven_turbo_v2_5"

        payload = {
            "text": text,
            "model_id": model,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
                "speed": rate_float
            }
        }

        resp = None
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=12)
        except Exception as e:
            print(f"[ElevenLabs Uyarı]: İstek hatası: {e}. Hız ayarsız tekrar deneniyor...")

        # If speed parameter failed (e.g. HTTP 400 invalid_voice_settings), immediately retry without speed
        # so ElevenLabs succeeds with Arnold rather than falling back to Edge-TTS Ahmet!
        if resp is None or resp.status_code != 200:
            payload_no_speed = {
                "text": text,
                "model_id": model,
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75
                }
            }
            try:
                resp = requests.post(url, headers=headers, json=payload_no_speed, timeout=12)
            except Exception:
                pass

        # If chosen fast model failed, fallback to multilingual v2
        if resp is not None and resp.status_code != 200 and model in ("eleven_turbo_v2_5", "eleven_flash_v2_5"):
            print(f"[ElevenLabs Uyarı]: {model} başarısız ({resp.status_code}). Multilingual v2 deneniyor...")
            payload["model_id"] = "eleven_multilingual_v2"
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=12)
            except Exception:
                pass

        if resp is None:
            raise RuntimeError("ElevenLabs API bağlantı hatası (yanıt alınamadı)")

        if resp.status_code == 200 and resp.content:
            cost = 0
            if "character-cost" in resp.headers:
                try:
                    cost = int(resp.headers.get("character-cost", 0))
                except Exception:
                    cost = max(1, len(text) // 2)
            else:
                cost = max(1, len(text) // 2)

            self.last_credit_cost = cost
            self.total_session_credits += cost

            with open(temp_file, "wb") as f:
                f.write(resp.content)
            return True
        else:
            raise RuntimeError(f"ElevenLabs API Hatası ({resp.status_code}): {resp.text[:150]}")

    def _init_kokoro(self):
        with self._kokoro_lock:
            if self._kokoro is not None:
                return self._kokoro
            try:
                Kokoro = _kokoro_cls()
            except Exception:
                raise RuntimeError("kokoro-onnx kütüphanesi kurulu değil!")
            model_path, voices_path = self._get_kokoro_paths()
            if not model_path or not voices_path or not os.path.exists(voices_path):
                raise RuntimeError("Kokoro model dosyaları henüz indirilmedi! Ayarlar menüsünden indirebilirsiniz.")
            self._kokoro = Kokoro(model_path, voices_path)
            return self._kokoro

    def _sanitize_for_kokoro(self, text):
        """Prepares and sanitizes text specifically for Kokoro's neural English phonemizer."""
        if not text:
            return ""
        # 1. Unicode decomposition to remove accents safely (â -> a, ä -> a, etc.)
        nfkd = unicodedata.normalize('NFKD', str(text))
        ascii_txt = ''.join(c for c in nfkd if not unicodedata.combining(c))

        # 2. Strip bullets, unicode dashes, brackets and symbols
        ascii_txt = re.sub(r'[•▪▫◆◇●○*~`#^<>{}\[\]\(\)\|\\\/_+=—–―]+', ' ', ascii_txt)

        # 3. Clean movie dialogue dashes and intra-word OCR hyphens
        ascii_txt = re.sub(r'(?:^|\s+)-\s+', ', ', ascii_txt)
        ascii_txt = re.sub(r'(\b[a-zA-Z]+)-([a-zA-Z]+\b)', r'\1 \2', ascii_txt)
        ascii_txt = re.sub(r'\s*-\s*', ' ', ascii_txt)

        # 4. Remove colon after conversational words e.g. 'Would you: this delicious' -> 'Would you, this delicious'
        ascii_txt = re.sub(r'\b(would you|here|try|made|come on|well|lemon|gary)\s*:\s*', r'\1, ', ascii_txt, flags=re.IGNORECASE)

        # 5. Remove OCR tokens that fuse numbers with letters e.g. '19GalY', 'm19galy'
        cleaned_tokens = []
        punct = '.,!?:;"\''
        for tok in ascii_txt.split():
            if re.search(r'[a-zA-Z]', tok) and re.search(r'\d', tok):
                continue
            # Filter isolated 1-char non-words (e.g. 'K.')
            t_core = tok.strip(punct)
            if len(t_core) == 1 and t_core.lower() not in ('a', 'i'):
                continue
            cleaned_tokens.append(tok)

        res = ' '.join(cleaned_tokens).strip()
        res = re.sub(r'\s*,\s*,+', ', ', res)
        res = re.sub(r'^\s*[,;\:\.\!\?\-]+', '', res)
        res = re.sub(r'[,;\:\.\-\s]+$', '', res)
        return res

    def _synthesize_kokoro(self, text, voice_name, temp_file, custom_rate=None):
        """
        Synthesizes text using Kokoro-ONNX (82M open-weights neural TTS).
        Speed strictly clamped to 0.90x - 1.15x to preserve crystal-clear neural pronunciation.
        """
        kokoro = self._init_kokoro()
        clean_voice = voice_name.replace("kokoro_", "")
        avail = kokoro.get_voices()
        if clean_voice not in avail:
            clean_voice = "af_bella" if ("f" in clean_voice or "kadın" in clean_voice) else "am_adam"
            if clean_voice not in avail and avail:
                clean_voice = avail[0]

        # Neural ONNX voice models distort above 1.15x; strictly clamp to safe natural speech range
        raw_rate = self.get_rate_multiplier(override_rate=custom_rate)
        rate_mult = max(0.90, min(1.15, raw_rate))

        # Sanitize text specifically for Kokoro's G2P engine
        synth_text = self._sanitize_for_kokoro(text)
        if not synth_text:
            synth_text = text.strip()

        samples, sample_rate = kokoro.create(synth_text, voice=clean_voice, speed=rate_mult)
        import numpy as np
        pcm = (samples * 32767).clip(-32768, 32767).astype(np.int16)
        with wave.open(temp_file, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm.tobytes())
        return True

    def speak_async(self, text, on_speak_info=None, gender=None, custom_rate=None, force_interrupt=False):
        if not self.enabled or not text or not text.strip():
            return

        # Film / Movie Dubbing Sequential Speech Queue Mode:
        if self.queue_mode and not force_interrupt:
            self._ensure_queue_worker()
            # Prevent excessive backlog (keep max 3 pending lines)
            while self._speech_queue.qsize() >= 3:
                try:
                    self._speech_queue.get_nowait()
                    self._speech_queue.task_done()
                except Exception:
                    break
            self._speech_queue.put((text, on_speak_info, gender, custom_rate, self.speech_token))
            return

        # Interactive / Game Mode: Interrupt immediately on new line
        with self._lock:
            self.speech_token += 1
            my_token = self.speech_token
            self._stop_audio_devices()

        threading.Thread(
            target=self._speak_worker,
            args=(text, my_token, on_speak_info, gender, custom_rate, False),
            daemon=True
        ).start()

    def _speak_worker(self, full_text, my_token, on_speak_info=None, gender=None, custom_rate=None, wait_finish=False):
        with self._lock:
            if my_token != self.speech_token:
                return

        effective_rate = custom_rate if custom_rate is not None else self.rate
        speaker, dialogue = self.parse_speaker_and_text(full_text)
        if speaker and not dialogue:
            # Standalone character nameplate without actual dialogue - never synthesize speech!
            return

        chosen_voice, role_desc, voice_name = self.resolve_voice_for_speaker(speaker, override_gender=gender)

        # What to speak:
        if self.read_full_text or not dialogue:
            raw_speech = full_text.replace(":", ",")
        else:
            raw_speech = dialogue

        speech_text = self.clean_text_for_speech(raw_speech)
        if not speech_text:
            return

        # Check disk cache for this exact voice + text + rate to completely avoid duplicate API calls & credit spend!
        # Preserve sentence-ending punctuation (? and !) so questions and exclamations keep distinct intonation.
        norm_speech = re.sub(r"[\s\.\,\:\;\-\_\'\"\`\~\[\]\(\)]+", "", speech_text).strip().lower()
        is_wav = self.provider in ("piper", "kokoro")
        ext = ".wav" if is_wav else ".mp3"
        cache_id = hashlib.md5(f"{self.provider}_{chosen_voice}_{effective_rate}_{norm_speech}".encode("utf-8")).hexdigest()
        cached_audio_path = os.path.join(AUDIO_CACHE_DIR, f"{cache_id}{ext}")

        is_cached = False
        cost = 0

        # Unique temporary file per request to permanently prevent Windows file lock collisions (Errno 13)
        temp_file = os.path.join(tempfile.gettempdir(), f"vuno_tts_{os.getpid()}_{my_token}_{time.time_ns()}{ext}")

        if os.path.exists(cached_audio_path) and os.path.getsize(cached_audio_path) > 0:
            # CACHE HIT! Zero network call, Zero latency, Zero credits!
            is_cached = True
            cost = 0
            try:
                shutil.copyfile(cached_audio_path, temp_file)
            except Exception as ce:
                print(f"[Audio Cache Copy Error]: {ce}")
        else:
            try:
                used_fallback = False
                fallback_edge_voice = None
                # Multi-provider generation with automated Edge-TTS fallback
                if self.provider == "piper":
                    try:
                        self._synthesize_piper(speech_text, chosen_voice, temp_file, custom_rate=effective_rate)
                    except Exception as pe:
                        print(f"[TTS Fallback]: Piper TTS hatası ({pe}). Edge-TTS'e geçiliyor...")
                        temp_file_mp3 = temp_file.rsplit(".", 1)[0] + ".mp3"
                        fallback_edge_voice = self.EDGE_VOICE_MALE if self._is_male_voice(chosen_voice) else self.EDGE_VOICE_FEMALE
                        self._synthesize_edge(speech_text, fallback_edge_voice, temp_file_mp3, custom_rate=effective_rate)
                        temp_file = temp_file_mp3
                        used_fallback = True
                elif self.provider == "kokoro":
                    try:
                        self._synthesize_kokoro(speech_text, chosen_voice, temp_file, custom_rate=effective_rate)
                    except Exception as ke:
                        print(f"[TTS Fallback]: Kokoro TTS hatası ({ke}). Edge-TTS'e geçiliyor...")
                        temp_file_mp3 = temp_file.rsplit(".", 1)[0] + ".mp3"
                        fallback_edge_voice = self.EDGE_VOICE_MALE if self._is_male_voice(chosen_voice) else self.EDGE_VOICE_FEMALE
                        self._synthesize_edge(speech_text, fallback_edge_voice, temp_file_mp3, custom_rate=effective_rate)
                        temp_file = temp_file_mp3
                        used_fallback = True
                elif self.provider == "gtts":
                    try:
                        self._synthesize_gtts(speech_text, chosen_voice, temp_file, custom_rate=effective_rate)
                    except Exception as ge:
                        print(f"[TTS Fallback]: gTTS hatası ({ge}). Edge-TTS'e geçiliyor...")
                        fallback_edge_voice = self.EDGE_VOICE_MALE if self._is_male_voice(chosen_voice) else self.EDGE_VOICE_FEMALE
                        self._synthesize_edge(speech_text, fallback_edge_voice, temp_file, custom_rate=effective_rate)
                        used_fallback = True
                elif self.provider == "google_chirp" and self.google_key:
                    try:
                        self._synthesize_google(speech_text, chosen_voice, temp_file, custom_rate=effective_rate)
                    except Exception as ge:
                        print(f"[TTS Fallback]: Google Chirp hatası ({ge}). Edge-TTS'e geçiliyor...")
                        fallback_edge_voice = self.EDGE_VOICE_MALE if self._is_male_voice(chosen_voice) else self.EDGE_VOICE_FEMALE
                        self._synthesize_edge(speech_text, fallback_edge_voice, temp_file, custom_rate=effective_rate)
                        used_fallback = True
                elif self.provider == "elevenlabs" and self.elevenlabs_key:
                    try:
                        self._synthesize_elevenlabs(speech_text, chosen_voice, temp_file, custom_rate=effective_rate)
                    except Exception as ee:
                        print(f"[TTS Fallback]: ElevenLabs hatası ({ee}). Edge-TTS'e geçiliyor...")
                        fallback_edge_voice = self.EDGE_VOICE_MALE if self._is_male_voice(chosen_voice) else self.EDGE_VOICE_FEMALE
                        self._synthesize_edge(speech_text, fallback_edge_voice, temp_file, custom_rate=effective_rate)
                        used_fallback = True
                else:
                    edge_voice = self.EDGE_VOICE_MALE if self._is_male_voice(chosen_voice) else self.EDGE_VOICE_FEMALE
                    self._synthesize_edge(speech_text, edge_voice, temp_file, custom_rate=effective_rate)

                if used_fallback and fallback_edge_voice:
                    # Cache fallback MP3 under edge_tts (.mp3) instead of overwriting the primary provider's .wav/.mp3 key
                    fb_cache_id = hashlib.md5(f"edge_tts_{fallback_edge_voice}_{effective_rate}_{norm_speech}".encode("utf-8")).hexdigest()
                    cached_audio_path = os.path.join(AUDIO_CACHE_DIR, f"{fb_cache_id}.mp3")

                # Save generated audio to cache for instant free replay on mouse wheel rollback
                if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
                    try:
                        shutil.copyfile(temp_file, cached_audio_path)
                        self._prune_audio_cache()
                    except Exception:
                        pass

                cost = getattr(self, "last_credit_cost", 0) if self.provider == "elevenlabs" else 0
            except Exception as e:
                print(f"[TTS Synthesize Error]: {e}")
                return

        # Notify UI about who is speaking and credits spent
        if on_speak_info:
            try:
                on_speak_info(self.get_provider_title(), role_desc, voice_name, speech_text, cost=cost, is_cached=is_cached, rate=effective_rate)
            except TypeError:
                try:
                    on_speak_info(self.get_provider_title(), role_desc, voice_name, speech_text, cost=cost, is_cached=is_cached)
                except TypeError:
                    try:
                        on_speak_info(self.get_provider_title(), role_desc, voice_name, speech_text, cost=cost)
                    except TypeError:
                        try:
                            on_speak_info(self.get_provider_title(), role_desc, voice_name, speech_text)
                        except Exception:
                            pass
            except Exception:
                pass

        try:
            with self._lock:
                # Check again after generation: if user stopped or newer line arrived, do NOT play!
                if my_token != self.speech_token:
                    try:
                        if os.path.exists(temp_file):
                            os.remove(temp_file)
                    except Exception:
                        pass
                    return

                if not os.path.exists(temp_file) or os.path.getsize(temp_file) == 0:
                    return

                alias = f"vuno_voice_{my_token}"
                self._stop_audio_devices()
                self.active_alias = alias
                self.active_file = temp_file
                self.open_aliases.add(alias)
                self.old_files.append(temp_file)

                safe_path = temp_file.replace("\\", "/")
                if temp_file.lower().endswith(".wav"):
                    self.winmm.mciSendStringW(f'open "{safe_path}" type waveaudio alias {alias}', None, 0, None)
                else:
                    self.winmm.mciSendStringW(f'open "{safe_path}" type mpegvideo alias {alias}', None, 0, None)
                self.winmm.mciSendStringW(f"play {alias}", None, 0, None)

            # Re-verify token right after play invocation
            with self._lock:
                if my_token != self.speech_token:
                    self.winmm.mciSendStringW(f"stop {alias}", None, 0, None)
                    self.winmm.mciSendStringW(f"close {alias}", None, 0, None)
                    return

            if wait_finish:
                poll_start = time.time()
                # Upper bound based on dialogue length
                max_wait = max(3.5, (len(speech_text) / 8.0) + 4.0)
                while time.time() - poll_start < max_wait:
                    with self._lock:
                        if my_token != self.speech_token or not self.enabled:
                            self.winmm.mciSendStringW(f"stop {alias}", None, 0, None)
                            self.winmm.mciSendStringW(f"close {alias}", None, 0, None)
                            break
                    buf = ctypes.create_unicode_buffer(64)
                    ret = self.winmm.mciSendStringW(f"status {alias} mode", buf, 64, None)
                    if ret != 0 or buf.value.strip().lower() != "playing":
                        break
                    time.sleep(0.04)

                try:
                    self.winmm.mciSendStringW(f"close {alias}", None, 0, None)
                except Exception:
                    pass
        except Exception as e:
            print(f"[TTS Playback Error]: {e}")

    def is_playing(self):
        """Returns True if Windows MCI is currently playing audio."""
        with self._lock:
            if not self.active_alias:
                return False
            try:
                buf = ctypes.create_unicode_buffer(64)
                ret = self.winmm.mciSendStringW(f"status {self.active_alias} mode", buf, 64, None)
                if ret == 0:
                    return buf.value.strip().lower() == "playing"
            except Exception:
                pass
            return False

    def speak(self, text, *args, **kwargs):
        """Convenience alias for speak_async."""
        return self.speak_async(text, *args, **kwargs)


