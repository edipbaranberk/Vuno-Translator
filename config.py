import copy
import json
import os
import shutil

from paths import data_path

# Kullanıcı verisi artık kurulum klasöründe değil, kullanıcı profilinde tutulur.
CONFIG_FILE = data_path("config.json")
# Eski sürümler config.json'u kurulum klasörüne yazıyordu; varsa bir kez taşı.
_LEGACY_CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def _migrate_legacy_config():
    if os.path.exists(CONFIG_FILE) or not os.path.exists(_LEGACY_CONFIG_FILE):
        return
    try:
        shutil.copy2(_LEGACY_CONFIG_FILE, CONFIG_FILE)
    except Exception:
        pass


DEFAULT_CONFIG = {
    "theme": "dark",  # "dark" (Koyu Kurumsal Slate) veya "light" (Açık Kurumsal Modern)
    "accent_color": "emerald",  # "emerald", "blue", "indigo", "amber", "ruby", "graphite"
    "engine": "gemini_lite",  # "none", "gemini_lite", "groq", "deepl", "azure", "bing", "mymemory"
    "gemini_api_key": "",
    "gemini_models_cached": [],
    "groq_api_key": "",
    "groq_model": "openai/gpt-oss-120b",  # "openai/gpt-oss-120b", "openai/gpt-oss-20b"
    "groq_models_cached": [],
    "deepl_api_key": "",
    "azure_translator_key": "",
    "azure_translator_region": "global",
    "region": None,  # [x, y, width, height]
    "auto_translate": False,
    "auto_interval_ms": 350,
    "font_size": 18,
    "overlay_alpha": 0.95,
    "show_original": False,
    "source_lang": "en",  # "en", "zh-Hans", "zh-Hant", "ja", "ko", "ru", "de", "fr", "es", "ar", "tr"
    "target_lang": "tr",  # "tr", "en", "es", "de", "fr", "ru", "ja", "ko", "it", "pt", "ar"
    "adult_mode": True,  # 🔞 Sansürsüz 18+ Yetişkin Modu
    "subtitle_style": "cinema",  # "cinema" veya "card"
    "subtitle_color": "#FFE600",
    "subtitle_bg_shadow": False,  # Çok parlak sahneler için koyu gölge/karartma şeridi
    "subtitle_locked": False,  # 🔒 Altyazıyı kilitle (fare tıklamasını alta geçirir)
    "tts_enabled": True,  # 🔊 Edge-TTS / Piper / Kokoro / gTTS / Google / ElevenLabs Sesli Okuma
    "tts_provider": "edge_tts",  # "edge_tts", "piper", "kokoro", "gtts", "google_chirp", "elevenlabs"
    "piper_voice_female": "piper_dfki",
    "piper_voice_male": "piper_fahrettin",
    "kokoro_voice_female": "af_bella",
    "kokoro_voice_male": "am_adam",
    "google_tts_key": "",  # Google Cloud Text-to-Speech API Key (Chirp 3 HD & Wavenet)
    "google_voice_female": "tr-TR-Chirp3-HD-Aoede",
    "google_voice_male": "tr-TR-Chirp3-HD-Fenrir",
    "elevenlabs_key": "",  # ElevenLabs API Key (xi-api-key)
    "elevenlabs_model": "eleven_turbo_v2_5",  # "eleven_turbo_v2_5" (hızlı), "eleven_multilingual_v2"
    "elevenlabs_voice_female": "21m00Tcm4TlvDq8ikWAM",  # Rachel
    "elevenlabs_voice_male": "pNInz6obpgDQGcFmaJgB",    # Adam
    "narrator_gender": "male",  # "male" (Erkek) veya "female" (Kadın)
    "tts_voice": "tr-TR-AhmetNeural",  # Varsayılan ses
    "tts_rate": "+15%",  # Konuşma hızı (+0% normal, +15% akıcı, +25% hızlı)
    "adaptive_dubbing_speed": False,  # ⚡ Sahne/diyalog senkron temposuna göre hızı dinamik artır/azalt
    "dubbing_queue_mode": False,  # 🎬 Film & Dizi Modu: Kesintisiz Sıralı Dublaj (Önceki repliği yarıda kesmez, sırayla tamamlar)
    "always_on_top": True,  # 📌 Ana pencereyi diğer uygulamaların üstünde tut
    "tts_character_mode": False,  # 🎭 Karakter bazlı çoklu seslendirme (False = Film/Dizi tek sesli dublajı, True = Görsel roman/oyun modu)
    "dubbing_ocr_lang": "auto",  # 🌐 Dublaj Altyazı Dili: "auto" (Kokoro/İngilizce=en, Arnold/Türkçe=tr), "tr", "en"
    "character_voices": {
        "mia": "tr-TR-EmelNeural",
        "barney": "tr-TR-AhmetNeural",
        "isaac": "tr-TR-AhmetNeural"
    },
    "auto_clear_sec": 6,  # Yeni diyalog gelmezse altyazıyı silme süresi
    "sticky_window": True,  # 🧲 Oyun/Video penceresi hareket ettikçe otomatik takip et
    "dynamic_subtitle_color": True,  # 🎨 Karaktere/cinsiyete göre dinamik altyazı rengi
    "color_female": "#FF69B4",  # 👩 Kadın konuşurken eflatun/pembe ton
    "color_male": "#00E5FF",  # 👨 Erkek konuşurken neon camgöbeği/mavi ton
    "color_narrator": "#FFE600",  # 👤 Anlatıcı konuşurken klasik sinema altın sarısı
    "minimize_to_tray": False,  # 🔕 Pencere kapatılınca veya küçültülünce sistem tepsisine gizle
    "auto_game_profile": False,  # 🎮 Pencere değişince otomatik oyun profili oluşturma/değiştirme
    "active_profile": "A Ren'Py Game",  # 🎮 Aktif Oyun Dublaj Profili
    "game_profiles": {
        "A Ren'Py Game": {
            "title": "A Ren'Py Game",
            "region": [205, 916, 1291, 163],
            "character_voices": {
                "barney": "tr-TR-AhmetNeural",
                "isaac": "tr-TR-AhmetNeural",
                "mia": "tr-TR-EmelNeural",
                "susan": "EXAVITQu4vr4xnSDxMaL",
                "gareth": "JBFqnCBsd6RMkjVDRZzb",
                "garson": "tr-TR-AhmetNeural",
                "high": "tr-TR-AhmetNeural",
                "kiki": "tr-TR-Chirp3-HD-Orus",
                "adam": "tr-TR-Chirp3-HD-Orus",
                "jo": "tr-TR-Chirp3-HD-Orus",
                "ryan": "tr-TR-Chirp3-HD-Orus"
            }
        },
        "Genel Profil": {
            "title": "Genel Profil",
            "region": None,
            "character_voices": {
                "barney": "tr-TR-AhmetNeural",
                "isaac": "tr-TR-AhmetNeural",
                "mia": "tr-TR-EmelNeural"
            }
        }
    },
    "hotkey_select": "f8",
    "hotkey_lock_window": "f7",
    "hotkey_bubble": "f9",
    "hotkey_history": "f10",
    "glossary": {}
}

def load_config():
    _migrate_legacy_config()
    if not os.path.exists(CONFIG_FILE):
        default_cfg = copy.deepcopy(DEFAULT_CONFIG)
        save_config(default_cfg)
        return default_cfg
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
            merged = copy.deepcopy(DEFAULT_CONFIG)
            merged.update(cfg)
            # Remove discontinued engines
            if merged.get("engine") in ("gemini", "gemini_vision"):
                merged["engine"] = "gemini_lite"
            if "hotkey_translate" in merged:
                del merged["hotkey_translate"]
            if "hotkey" in merged:
                del merged["hotkey"]

            # Ensure game_profiles dict exists
            if "game_profiles" not in merged or not isinstance(merged["game_profiles"], dict):
                merged["game_profiles"] = {}

            # Purge any blacklisted windows (ShareX, browsers, tools) from game_profiles
            blacklisted_keywords = ["sharex", "snipping", "chrome", "brave", "firefox", "edge", "hentai", "film izle", "document -", "untitled docu"]
            keys_to_del = [k for k in merged["game_profiles"] if any(b in k.lower() for b in blacklisted_keywords)]
            for k in keys_to_del:
                del merged["game_profiles"][k]

            # Ensure active_profile exists and has valid structure
            act_prof = merged.get("active_profile", "A Ren'Py Game")
            if not act_prof or act_prof in keys_to_del or act_prof not in merged["game_profiles"]:
                if "A Ren'Py Game" in merged["game_profiles"]:
                    act_prof = "A Ren'Py Game"
                elif merged["game_profiles"]:
                    act_prof = list(merged["game_profiles"].keys())[0]
                else:
                    act_prof = "Genel Profil"
                merged["active_profile"] = act_prof

            if act_prof not in merged["game_profiles"]:
                existing_voices = merged.get("character_voices", {})
                merged["game_profiles"][act_prof] = {
                    "title": act_prof,
                    "region": merged.get("region"),
                    "character_voices": existing_voices.copy() if existing_voices else DEFAULT_CONFIG["character_voices"].copy()
                }

            # Sync active profile character_voices with root character_voices
            if act_prof in merged["game_profiles"]:
                prof_voices = merged["game_profiles"][act_prof].get("character_voices", {})
                merged["character_voices"] = prof_voices

            return merged
    except Exception as e:
        print(f"Error loading config: {e}")
        return copy.deepcopy(DEFAULT_CONFIG)

def save_config(cfg):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving config: {e}")
