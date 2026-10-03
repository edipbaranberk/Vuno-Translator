# Pre-load onnxruntime before any other Windows COM/WinRT modules to ensure clean C++ DLL init
try:
    import onnxruntime
except Exception:
    pass

import sys
import os
import time
import threading
import ctypes
import re
import collections
import tkinter as tk
from tkinter import ttk, messagebox

# DPI Awareness for crisp UI & pixel-perfect coordinates on Windows
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# Automatically hide black console/terminal window if launched via python or bat
if sys.platform == "win32":
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)  # 0 = SW_HIDE
    except Exception:
        pass

    user32 = ctypes.windll.user32
    GA_ROOT = 2

    class POINT(ctypes.Structure):
        _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]

    class RECT(ctypes.Structure):
        _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]

import keyboard
import pystray
from PIL import Image, ImageDraw
from config import load_config, save_config
from ocr_engine import OCREngine
from translator import TranslationManager, fetch_gemini_models, is_manga_ocr_available, is_manga_ocr_model_ready, install_manga_ocr, remove_manga_ocr_model
from selector import RegionSelector, WindowSelector
from overlay import SubtitleOverlay
from bubble_overlay import BubbleOverlay
from history_window import HistoryWindow
from tts_engine import (
    TTSEngine,
    GOOGLE_FEMALE_VOICES, GOOGLE_MALE_VOICES,
    ELEVEN_FEMALE_VOICES, ELEVEN_MALE_VOICES,
    PIPER_FEMALE_VOICES, PIPER_MALE_VOICES,
    GTTS_VOICES,
    KOKORO_FEMALE_VOICES, KOKORO_MALE_VOICES
)
from character_modal import CharacterVoiceModal

APP_BASE_THEMES = {
    "dark": {
        "name": "Koyu Tema (Kurumsal Slate & Gece)",
        "bg_win": "#0f1117",
        "bg_card": "#161b22",
        "bg_card_sub": "#21262d",
        "bg_input": "#0d1117",
        "border": "#30363d",
        "text_primary": "#f0f6fc",
        "text_secondary": "#8b949e",
        "text_muted": "#6e7681",
        "tab_active_bg": "#21262d",
        "tab_inactive_bg": "#161b22",
        "tab_inactive_fg": "#8b949e",
        "success": "#10b981",
        "warning": "#f59e0b",
        "danger": "#ef4444",
        "btn_sec_bg": "#21262d",
        "btn_sec_fg": "#c9d1d9",
    },
    "light": {
        "name": "Açık Tema (Kurumsal Modern & Ferah)",
        "bg_win": "#f6f8fa",
        "bg_card": "#ffffff",
        "bg_card_sub": "#f0f2f5",
        "bg_input": "#ffffff",
        "border": "#d0d7de",
        "text_primary": "#1f2328",
        "text_secondary": "#57606a",
        "text_muted": "#8c959f",
        "tab_active_bg": "#ffffff",
        "tab_inactive_bg": "#eaeef2",
        "tab_inactive_fg": "#57606a",
        "success": "#16a34a",
        "warning": "#d97706",
        "danger": "#dc2626",
        "btn_sec_bg": "#f0f2f5",
        "btn_sec_fg": "#1f2328",
    }
}

ACCENT_PALETTES = {
    "emerald": {
        "title": "🟢 Koyu Zümrüt Yeşili (Önerilen)",
        "dark": {"accent": "#10b981", "accent_hover": "#059669", "accent_fg": "#ffffff", "tab_active_fg": "#34d399", "badge_bg": "#064e3b", "badge_fg": "#a7f3d0"},
        "light": {"accent": "#059669", "accent_hover": "#047857", "accent_fg": "#ffffff", "tab_active_fg": "#059669", "badge_bg": "#ecfdf5", "badge_fg": "#065f46"}
    },
    "blue": {
        "title": "🔵 Kraliyet Mavisi",
        "dark": {"accent": "#3b82f6", "accent_hover": "#2563eb", "accent_fg": "#ffffff", "tab_active_fg": "#60a5fa", "badge_bg": "#1e3a8a", "badge_fg": "#bfdbfe"},
        "light": {"accent": "#0969da", "accent_hover": "#0550ae", "accent_fg": "#ffffff", "tab_active_fg": "#0969da", "badge_bg": "#eff6ff", "badge_fg": "#1e40af"}
    },
    "indigo": {
        "title": "🟣 Modern İndigo",
        "dark": {"accent": "#818cf8", "accent_hover": "#6366f1", "accent_fg": "#ffffff", "tab_active_fg": "#a5b4fc", "badge_bg": "#312e81", "badge_fg": "#c7d2fe"},
        "light": {"accent": "#4f46e5", "accent_hover": "#4338ca", "accent_fg": "#ffffff", "tab_active_fg": "#4f46e5", "badge_bg": "#eef2ff", "badge_fg": "#3730a3"}
    },
    "amber": {
        "title": "🟠 Sıcak Kehribar",
        "dark": {"accent": "#f59e0b", "accent_hover": "#d97706", "accent_fg": "#0f172a", "tab_active_fg": "#fbbf24", "badge_bg": "#78350f", "badge_fg": "#fde68a"},
        "light": {"accent": "#d97706", "accent_hover": "#b45309", "accent_fg": "#ffffff", "tab_active_fg": "#d97706", "badge_bg": "#fffbeb", "badge_fg": "#92400e"}
    },
    "ruby": {
        "title": "🔴 Yakut Kırmızısı",
        "dark": {"accent": "#f43f5e", "accent_hover": "#e11d48", "accent_fg": "#ffffff", "tab_active_fg": "#fb7185", "badge_bg": "#881337", "badge_fg": "#fecdd3"},
        "light": {"accent": "#dc2626", "accent_hover": "#b91c1c", "accent_fg": "#ffffff", "tab_active_fg": "#dc2626", "badge_bg": "#fee2e2", "badge_fg": "#991b1b"}
    },
    "graphite": {
        "title": "⚪ Modern Grafit",
        "dark": {"accent": "#94a3b8", "accent_hover": "#64748b", "accent_fg": "#0f172a", "tab_active_fg": "#cbd5e1", "badge_bg": "#334155", "badge_fg": "#cbd5e1"},
        "light": {"accent": "#475569", "accent_hover": "#334155", "accent_fg": "#ffffff", "tab_active_fg": "#475569", "badge_bg": "#f1f5f9", "badge_fg": "#1e293b"}
    }
}

def get_theme_dict(theme_name="dark", accent_key="emerald"):
    theme_name = theme_name if theme_name in APP_BASE_THEMES else "dark"
    accent_key = accent_key if accent_key in ACCENT_PALETTES else "emerald"
    base = APP_BASE_THEMES[theme_name].copy()
    acc = ACCENT_PALETTES[accent_key][theme_name]
    base.update(acc)
    base["accent_key"] = accent_key
    base["theme_name"] = theme_name
    return base

# Backward-compatibility alias
APP_THEMES = {
    "dark": get_theme_dict("dark", "emerald"),
    "light": get_theme_dict("light", "emerald")
}

class VunoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Vuno Çeviri - Görsel Alan & Canlı Ekran Çevirmeni")
        self.root.geometry("640x580")
        self.root.configure(bg="#0f111a")
        self.root.minsize(600, 520)
        self.root.attributes("-topmost", True)

        # Config & Engines
        self.config = load_config()
        self.ocr_engine = OCREngine()
        self.translator = TranslationManager(
            api_key=self.config.get("gemini_api_key", ""),
            default_engine=self.config.get("engine", "gemini_lite"),
            adult_mode=self.config.get("adult_mode", True),
            target_lang=self.config.get("target_lang", "tr"),
            groq_api_key=self.config.get("groq_api_key", ""),
            groq_model=self.config.get("groq_model", "llama-3.3-70b-versatile"),
            deepl_api_key=self.config.get("deepl_api_key", ""),
            azure_translator_key=self.config.get("azure_translator_key", ""),
            azure_translator_region=self.config.get("azure_translator_region", "global"),
            gemini_model=self.config.get("gemini_model", "gemini-3.1-flash-lite")
        )

        # TTS Engine with Multi-Provider Support (Edge-TTS / Piper Yerel / gTTS / Google Chirp / ElevenLabs)
        self.tts = TTSEngine(
            voice=self.config.get("tts_voice", "tr-TR-EmelNeural"),
            enabled=self.config.get("tts_enabled", True),
            character_mode=self.config.get("tts_character_mode", True),
            character_voices=self.config.get("character_voices", {}),
            on_new_character=self.on_character_discovered,
            rate=self.config.get("tts_rate", "+15%"),
            provider=self.config.get("tts_provider", "edge_tts"),
            google_key=self.config.get("google_tts_key", ""),
            elevenlabs_key=self.config.get("elevenlabs_key", ""),
            google_female=self.config.get("google_voice_female", "tr-TR-Chirp3-HD-Aoede"),
            google_male=self.config.get("google_voice_male", "tr-TR-Chirp3-HD-Fenrir"),
            eleven_female=self.config.get("elevenlabs_voice_female", "21m00Tcm4TlvDq8ikWAM"),
            eleven_male=self.config.get("elevenlabs_voice_male", "pNInz6obpgDQGcFmaJgB"),
            eleven_model=self.config.get("elevenlabs_model", "eleven_turbo_v2_5"),
            narrator_gender=self.config.get("narrator_gender", "male"),
            piper_female=self.config.get("piper_voice_female", "piper_dfki"),
            piper_male=self.config.get("piper_voice_male", "piper_fahrettin"),
            kokoro_female=self.config.get("kokoro_voice_female", "af_bella"),
            kokoro_male=self.config.get("kokoro_voice_male", "am_adam")
        )

        # Sub-windows
        self.history_window = HistoryWindow(self.root)
        self.char_modal = CharacterVoiceModal(self.root, self.config, self.tts, on_update_callback=self.on_char_map_updated)

        # Subtitle Overlay
        self.overlay = SubtitleOverlay(
            self.root,
            style=self.config.get("subtitle_style", "cinema"),
            font_size=self.config.get("font_size", 18),
            text_color=self.config.get("subtitle_color", "#FFE600"),
            on_font_change=self.adjust_font_size,
            bg_shadow=self.config.get("subtitle_bg_shadow", False)
        )
        self.overlay.set_alpha(self.config.get("overlay_alpha", 0.95))

        # Bubble (visual) translation overlay
        self.bubble_overlay = BubbleOverlay(self.root)
        self.is_bubble_mode = False          # True when visual bubble translate is active
        self.bubble_translate_thread = None  # Background thread for Gemini Vision calls

        # Selectors
        self.selector = RegionSelector(self.root, self.on_region_selected)
        self.window_selector = WindowSelector(self.root, self.on_window_clicked)

        # Sticky Window Tracking State
        self.locked_hwnd = None
        self.locked_title = ""
        self.last_win_rect = (0, 0, 0, 0)
        self.rel_x = 0
        self.rel_y = 0
        self.rel_w = 0
        self.rel_h = 0
        self.rel_ratio_x = 0.0
        self.rel_ratio_y = 0.0
        self.rel_ratio_w = 1.0
        self.rel_ratio_h = 1.0

        # State
        self.is_auto_running = False
        self.auto_thread = None
        self.stop_event = threading.Event()
        self.is_translating = False
        self.last_seen_text = ""
        self.last_text_seen_time = time.time()
        self.recent_spoken_history = []  # De-duplication history: [(text, timestamp)]
        self.recent_spoken_tr_history = []  # Multi-entry audio deduplication: [(clean_body, clean_full, timestamp)]
        self._last_spoken_tr = ""
        self._last_spoken_time = 0

        # Adaptive dubbing speed & scene tempo tracking
        self.subtitle_intervals = collections.deque(maxlen=6)
        self._last_subtitle_arrival = 0
        self._last_speech_duration_est = 0

        self.setup_ui()
        self.apply_theme()
        self.setup_hotkeys()
        self.update_dubbing_info_bar()

        # Start sticky window tracking loop (every 250ms)
        self.root.after(250, self._sticky_poll_tick)

        # System Tray setup & window close handler
        self.tray_icon = None
        self.setup_system_tray()
        self.root.protocol("WM_DELETE_WINDOW", self.on_window_close)

        # Polling tick counter
        self._poll_tick_count = 0

        # Auto-detect running game and load its profile on startup (after 1s)
        self.root.after(1000, self.auto_scan_and_load_game_profile)

        # If previous region exists, update status
        reg = self.config.get("region")
        if reg:
            self.lbl_region_info.config(text=f"📍 [{reg[0]}, {reg[1]}] | {reg[2]}x{reg[3]}px", fg=self.get_theme_dict()["accent"])
            self.overlay.place_near_region(*reg)

    def get_theme_dict(self, theme_name=None, accent_name=None):
        theme_name = theme_name or self.config.get("theme", "dark")
        accent_name = accent_name or self.config.get("accent_color", "emerald")
        return get_theme_dict(theme_name, accent_name)

    def setup_ui(self):
        t = self.get_theme_dict()

        # Header / Title Bar
        self.header = tk.Frame(self.root, bg=t["bg_card"], height=50, bd=1, relief=tk.SOLID)
        self.header.pack(fill=tk.X, side=tk.TOP)

        self.title_lbl = tk.Label(
            self.header, text="✦ VUNO ÇEVİRİ",
            font=("Segoe UI", 13, "bold"), fg=t["accent"], bg=t["bg_card"]
        )
        self.title_lbl.pack(side=tk.LEFT, padx=14, pady=10)

        self.sub_lbl = tk.Label(
            self.header, text="Görsel Alan & Canlı Ekran Çevirmeni",
            font=("Segoe UI", 9), fg=t["text_secondary"], bg=t["bg_card"]
        )
        self.sub_lbl.pack(side=tk.LEFT, pady=10)

        # 18+ Adult mode indicator on top header
        self.adult_var = tk.BooleanVar(value=self.config.get("adult_mode", True))
        self.chk_adult = tk.Checkbutton(
            self.header, text="🔞 Sansürsüz (18+)", variable=self.adult_var,
            bg=t["bg_card"], fg=t["danger"], selectcolor=t["bg_input"],
            activebackground=t["bg_card"], activeforeground=t["danger"],
            font=("Segoe UI", 9, "bold"), cursor="hand2",
            command=self.toggle_adult_mode
        )
        self.chk_adult.pack(side=tk.RIGHT, padx=14)

        self.btn_tray = tk.Button(
            self.header, text="🔕 Tepsiye Gizle",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 8, "bold"), bd=0, padx=8, pady=3,
            cursor="hand2", command=self.hide_to_tray
        )
        self.btn_tray.pack(side=tk.RIGHT, padx=(0, 6))

        # Main Card Container
        self.main_card = tk.Frame(self.root, bg=t["bg_win"])
        self.main_card.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

        # 1. Modern Unified Action Card
        self.action_card = tk.Frame(self.main_card, bg=t["bg_card"], bd=1, relief=tk.SOLID)
        self.action_card.pack(fill=tk.X, pady=(0, 6), padx=1)
        self.reg_frame = self.action_card
        self.action_frame = self.action_card

        # Row 1: Primary Actions (Çeviri, Dublaj, Bölge Seçimi, Takip, Oyun Profili)
        self.act_row1 = tk.Frame(self.action_card, bg=t["bg_card"])
        self.act_row1.pack(fill=tk.X, padx=10, pady=(8, 4))
        self.reg_inner = self.act_row1

        self.btn_auto = tk.Button(
            self.act_row1, text="▶ Canlı Çeviriyi Başlat (F8)",
            bg=t["accent"], fg=t["accent_fg"], activebackground=t["accent_hover"],
            font=("Segoe UI", 9, "bold"), bd=0, padx=12, pady=5,
            cursor="hand2", command=self.toggle_auto_translate
        )
        self.btn_auto.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_dubbing_live = tk.Button(
            self.act_row1, text="🎙️ Sadece Dublaj",
            bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"],
            font=("Segoe UI", 9, "bold"), bd=0, padx=10, pady=5,
            cursor="hand2", command=self.toggle_live_dubbing
        )
        self.btn_dubbing_live.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_select = tk.Button(
            self.act_row1, text="🎯 Bölge Seç (F8)",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 9), bd=0, padx=8, pady=5,
            cursor="hand2", command=self.trigger_select_region
        )
        self.btn_select.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_lock_win = tk.Button(
            self.act_row1, text="🧲 Kilitle (F7)",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 9), bd=0, padx=8, pady=5,
            cursor="hand2", command=self.trigger_select_window
        )
        self.btn_lock_win.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_unlock_win = tk.Button(
            self.act_row1, text="🔓",
            bg=t["danger"], fg="#FFFFFF", activebackground="#dc2626",
            font=("Segoe UI", 8, "bold"), bd=0, padx=5, pady=2,
            cursor="hand2", command=self.unlock_window
        )

        self.sticky_var = tk.BooleanVar(value=self.config.get("sticky_window", True))
        self.chk_sticky = tk.Checkbutton(
            self.act_row1, text="Takip Et", variable=self.sticky_var,
            bg=t["bg_card"], fg=t["text_secondary"], selectcolor=t["bg_input"],
            activebackground=t["bg_card"], activeforeground=t["accent"],
            font=("Segoe UI", 8), cursor="hand2",
            command=self.toggle_sticky_mode
        )
        self.chk_sticky.pack(side=tk.LEFT, padx=(2, 6))

        # Active Game Profile Badge on far right
        cur_prof = self.config.get("active_profile", "A Ren'Py Game")
        disp_prof = (cur_prof[:14] + "..") if len(cur_prof) > 14 else cur_prof
        self.btn_profile_badge = tk.Button(
            self.act_row1, text=f"🎮 {disp_prof}",
            bg=t["badge_bg"], fg=t["badge_fg"], activebackground=t["border"],
            font=("Segoe UI", 8, "bold"), bd=1, relief=tk.SOLID, padx=8, pady=3,
            cursor="hand2", command=self.open_dubbing_modal
        )
        self.btn_profile_badge.pack(side=tk.RIGHT)

        # Row 2: Secondary Quick Tools (TTS, Narrator, Language, History, Cast, Font)
        self.act_row2 = tk.Frame(self.action_card, bg=t["bg_card"])
        self.act_row2.pack(fill=tk.X, padx=10, pady=(2, 8))
        self.act_inner = self.act_row2

        # Left controls
        self.tts_var = tk.BooleanVar(value=self.config.get("tts_enabled", True))
        self.chk_tts = tk.Checkbutton(
            self.act_row2, text="🔊 Dublaj", variable=self.tts_var,
            bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"],
            activebackground=t["bg_card"], activeforeground=t["accent"],
            font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self.toggle_tts
        )
        self.chk_tts.pack(side=tk.LEFT, padx=(0, 4))

        self.lbl_narrator = tk.Label(
            self.act_row2, text="👤", bg=t["bg_card"], fg=t["text_secondary"],
            font=("Segoe UI", 8)
        )
        self.lbl_narrator.pack(side=tk.LEFT, padx=(2, 2))

        cur_v_name = "Erkek" if self.config.get("narrator_gender", "male") == "male" else "Kadın"
        self.quick_voice_var = tk.StringVar(value=cur_v_name)
        self.cb_quick_voice = ttk.Combobox(
            self.act_row2, textvariable=self.quick_voice_var,
            values=["Erkek", "Kadın"], state="readonly", width=5
        )
        self.cb_quick_voice.pack(side=tk.LEFT, padx=(0, 6))
        self.cb_quick_voice.bind("<<ComboboxSelected>>", self.on_quick_voice_change)

        self.lbl_lang = tk.Label(
            self.act_row2, text="🌍", bg=t["bg_card"], fg=t["text_secondary"],
            font=("Segoe UI", 8)
        )
        self.lbl_lang.pack(side=tk.LEFT, padx=(2, 2))

        from translator import SUPPORTED_LANGUAGES
        self.lang_display_map = {name: code for code, (name, _) in SUPPORTED_LANGUAGES.items()}
        self.inv_lang_display_map = {code: name for code, (name, _) in SUPPORTED_LANGUAGES.items()}
        cur_lang_code = self.config.get("target_lang", "tr")
        self.target_lang_var = tk.StringVar(value=self.inv_lang_display_map.get(cur_lang_code, "Türkçe"))

        self.cb_target_lang = ttk.Combobox(
            self.act_row2, textvariable=self.target_lang_var,
            values=[name for code, (name, _) in SUPPORTED_LANGUAGES.items()],
            state="readonly", width=7
        )
        self.cb_target_lang.pack(side=tk.LEFT, padx=(0, 8))
        self.cb_target_lang.bind("<<ComboboxSelected>>", self.on_target_lang_change)

        # Right tools
        self.font_frame = tk.Frame(self.act_row2, bg=t["bg_card"])
        self.font_frame.pack(side=tk.RIGHT, padx=(4, 0))

        self.btn_font_dec = tk.Button(
            self.font_frame, text="-",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 8, "bold"), bd=0, padx=5, pady=1,
            cursor="hand2", command=lambda: self.adjust_font_size(-2)
        )
        self.btn_font_dec.pack(side=tk.LEFT)

        cur_font = self.config.get("font_size", 18)
        self.lbl_font_size = tk.Label(
            self.font_frame, text=f"{cur_font}px",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 8, "bold"), width=4
        )
        self.lbl_font_size.pack(side=tk.LEFT, padx=1)

        self.btn_font_inc = tk.Button(
            self.font_frame, text="+",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 8, "bold"), bd=0, padx=5, pady=1,
            cursor="hand2", command=lambda: self.adjust_font_size(2)
        )
        self.btn_font_inc.pack(side=tk.LEFT)

        self.btn_toggle_overlay = tk.Button(
            self.act_row2, text="💬 Altyazı",
            bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"],
            font=("Segoe UI", 8, "bold"), bd=0, padx=6, pady=2,
            cursor="hand2", command=self.toggle_overlay
        )
        self.btn_toggle_overlay.pack(side=tk.RIGHT, padx=(0, 6))

        self.btn_bubble = tk.Button(
            self.act_row2, text="🖼 Sayfa (F9)",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 8), bd=0, padx=6, pady=2,
            cursor="hand2", command=self.trigger_bubble_translate
        )
        self.btn_bubble.pack(side=tk.RIGHT, padx=(0, 4))

        self.btn_clear_bubble = tk.Button(
            self.act_row2, text="🧹",
            bg=t["btn_sec_bg"], fg=t["text_secondary"], activebackground=t["border"],
            font=("Segoe UI", 8), bd=0, padx=4, pady=2,
            cursor="hand2", command=self.clear_bubble_overlay
        )

        self.btn_history = tk.Button(
            self.act_row2, text="📜 Geçmiş (F10)",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"],
            font=("Segoe UI", 8), bd=0, padx=6, pady=2,
            cursor="hand2", command=self.open_history
        )
        self.btn_history.pack(side=tk.RIGHT, padx=(0, 4))

        self.btn_cast = tk.Button(
            self.act_row2, text="🎭 Dublaj Masası",
            bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"],
            font=("Segoe UI", 8, "bold"), bd=0, padx=6, pady=2,
            cursor="hand2", command=self.open_dubbing_modal
        )
        self.btn_cast.pack(side=tk.RIGHT, padx=(0, 4))

        # 2. Compact Status & Region Strip
        self.dub_info_frame = tk.Frame(self.main_card, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        self.dub_info_frame.pack(fill=tk.X, pady=(0, 6), ipady=3)

        self.lbl_region_info = tk.Label(
            self.dub_info_frame, text="📍 Bölge henüz seçilmedi",
            bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 8)
        )
        self.lbl_region_info.pack(side=tk.LEFT, padx=10)

        self.lbl_dub_info = tk.Label(
            self.dub_info_frame, text="",
            bg=t["bg_card_sub"], fg=t["accent"], font=("Segoe UI", 8),
            anchor=tk.E
        )
        self.lbl_dub_info.pack(side=tk.RIGHT, padx=10)

        # 3. Modern Dialogue Feed
        self.log_frame = tk.Frame(self.main_card, bg=t["bg_card"], bd=1, relief=tk.SOLID)
        self.log_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        self.log_title = tk.Frame(self.log_frame, bg=t["bg_card_sub"])
        self.log_title.pack(fill=tk.X)

        self.lbl_log_header = tk.Label(
            self.log_title, text="💬 Canlı Diyalog Akışı",
            bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 8, "bold")
        )
        self.lbl_log_header.pack(side=tk.LEFT, padx=10, pady=4)

        self.btn_clear_hist = tk.Button(
            self.log_title, text="🧹 Geçmişi Sil",
            bg=t["bg_card_sub"], fg=t["text_muted"], activebackground=t["border"],
            bd=0, font=("Segoe UI", 8), cursor="hand2", padx=6, pady=2,
            command=self.clear_history
        )
        self.btn_clear_hist.pack(side=tk.RIGHT, padx=6)

        self.btn_clear_log = tk.Button(
            self.log_title, text="🗑️ Ekranı Temizle",
            bg=t["bg_card_sub"], fg=t["text_muted"], activebackground=t["border"],
            bd=0, font=("Segoe UI", 8), cursor="hand2", padx=6, pady=2,
            command=self.clear_log_and_overlay
        )
        self.btn_clear_log.pack(side=tk.RIGHT, padx=2)

        self.txt_log = tk.Text(
            self.log_frame, bg=t["bg_input"], fg=t["text_primary"],
            insertbackground=t["text_primary"],
            font=("Segoe UI", 9), wrap=tk.WORD, bd=0,
            padx=12, pady=8, height=5
        )
        self.txt_log.pack(fill=tk.BOTH, expand=True)
        self._setup_log_tags(t)
        self.txt_log.insert(tk.END, "Hazır. 'Bölge Seç (F8)' ile oyundaki konuşma alanını çerçeveleyin.\n", "meta")
        self.txt_log.config(state=tk.DISABLED)

        # 4. Settings & Motor Bar
        self.settings_frame = tk.Frame(self.main_card, bg=t["bg_win"])
        self.settings_frame.pack(fill=tk.X)

        self.lbl_engine = tk.Label(
            self.settings_frame, text="Motor:",
            bg=t["bg_win"], fg=t["text_secondary"], font=("Segoe UI", 9)
        )
        self.lbl_engine.pack(side=tk.LEFT)

        engines = [
            ("🚫 Çeviri Yok (Doğrudan Oku / Sadece Dublaj)", "none"),
            ("🤖 Gemini 3.1 Flash-Lite (Google AI)", "gemini_lite"),
            ("⚡ Groq Cloud LPU (Ultra Hızlı AI)", "groq"),
            ("🎯 DeepL (Edebi & Kusursuz Dil)", "deepl"),
            ("🌐 Microsoft Bing (Ücretsiz & Anahtarsız)", "bing"),
            ("🏢 Microsoft Azure (2M Ücretsiz)", "azure"),
            ("📦 MyMemory (Ücretsiz Web Yedeği)", "mymemory")
        ]
        self.engine_display_to_code = {name: val for name, val in engines}
        self.engine_code_to_display = {val: name for name, val in engines}

        cur_engine = self.config.get("engine", "gemini_lite")
        if cur_engine not in self.engine_code_to_display:
            cur_engine = "gemini_lite"
            self.config["engine"] = cur_engine
            save_config(self.config)

        cur_disp = self.engine_code_to_display.get(cur_engine, engines[0][0])
        self.engine_var = tk.StringVar(value=cur_disp)
        self.cb_engine = ttk.Combobox(
            self.settings_frame, textvariable=self.engine_var,
            values=[name for name, val in engines],
            state="readonly", width=31
        )
        self.cb_engine.set(cur_disp)
        self.cb_engine.pack(side=tk.LEFT, padx=6)
        self.cb_engine.bind("<<ComboboxSelected>>", self.on_engine_change)

        self.btn_settings = tk.Button(
            self.settings_frame, text="⚙ Ayarlar & Tasarım",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], bd=0, padx=8, pady=4,
            cursor="hand2", font=("Segoe UI", 8, "bold"),
            command=self.open_settings_modal
        )
        self.btn_settings.pack(side=tk.RIGHT)

        self.btn_credits = tk.Button(
            self.settings_frame, text="💳 Kredi Raporu",
            bg=t["btn_sec_bg"], fg=t["accent"], bd=0, padx=8, pady=4,
            cursor="hand2", font=("Segoe UI", 8, "bold"),
            command=self.open_credit_report
        )
        self.btn_credits.pack(side=tk.RIGHT, padx=(0, 4))

        # Status Bar
        self.status_bar = tk.Label(
            self.root, text="● Hazır | F8: Bölge Seç | F9: Sayfayı Çevir | F10: Konuşma Geçmişi",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8),
            anchor=tk.W, padx=12, pady=4
        )
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _setup_log_tags(self, t=None):
        if not hasattr(self, "txt_log") or not self.txt_log.winfo_exists():
            return
        t = t or self.get_theme_dict()
        self.txt_log.tag_configure("spk_female", foreground="#ff69b4", font=("Segoe UI", 9, "bold"))
        self.txt_log.tag_configure("spk_male", foreground="#38bdf8", font=("Segoe UI", 9, "bold"))
        self.txt_log.tag_configure("spk_narrator", foreground="#fbbf24", font=("Segoe UI", 9, "bold"))
        self.txt_log.tag_configure("spk_default", foreground=t.get("accent", "#10b981"), font=("Segoe UI", 9, "bold"))
        self.txt_log.tag_configure("meta", foreground=t.get("text_muted", "#6e7681"), font=("Segoe UI", 8))
        self.txt_log.tag_configure("orig_text", foreground=t.get("text_secondary", "#8b949e"), font=("Segoe UI", 8, "italic"))
        self.txt_log.tag_configure("trans_text", foreground=t.get("text_primary", "#f0f6fc"), font=("Segoe UI", 10, "bold"))
        self.txt_log.tag_configure("system_msg", foreground=t.get("text_secondary", "#8b949e"), font=("Segoe UI", 8))
        self.txt_log.tag_configure("card_space", spacing3=6)

    def add_dialogue_entry(self, speaker, orig, translated, engine="Gemini", gender="narrator", is_dub=False):
        if not hasattr(self, "txt_log") or not self.txt_log.winfo_exists():
            return
        self.txt_log.config(state=tk.NORMAL)

        # 1. Header: Speaker Name + Gender Icon + Engine Tag
        gender_emoji = "👩" if gender == "female" else ("👨" if gender == "male" else "👤")
        tag_name = f"spk_{gender}" if gender in ("female", "male", "narrator") else "spk_default"

        if speaker:
            self.txt_log.insert(tk.END, f"{speaker} {gender_emoji} ", tag_name)
        else:
            self.txt_log.insert(tk.END, f"Diyalog {gender_emoji} ", tag_name)

        engine_label = f"• {engine}\n" if engine else "\n"
        self.txt_log.insert(tk.END, engine_label, "meta")

        # 2. Original line
        if orig and orig.strip() and not is_dub:
            clean_orig = orig.strip()
            self.txt_log.insert(tk.END, f"\"{clean_orig}\"\n", "orig_text")

        # 3. Translated line
        clean_trans = translated.strip()
        self.txt_log.insert(tk.END, f"\"{clean_trans}\"\n\n", ("trans_text", "card_space"))

        self.txt_log.see(tk.END)
        self.txt_log.config(state=tk.DISABLED)

    def log(self, text):
        if not hasattr(self, "txt_log") or not self.txt_log.winfo_exists():
            return
        self.txt_log.config(state=tk.NORMAL)
        clean_txt = str(text).strip()
        if not clean_txt or clean_txt == "---" or clean_txt.startswith("---"):
            self.txt_log.config(state=tk.DISABLED)
            return

        # Automatically reformat old EN:... TR:... lines into clean cards
        if "EN:" in clean_txt and any(k in clean_txt for k in ("TR [", "TR:", "[Dublaj]")):
            lines = [l.strip() for l in clean_txt.splitlines() if l.strip() and l.strip() != "---"]
            orig_line = ""
            trans_line = ""
            eng = "Çeviri"
            for line in lines:
                if line.startswith("EN:"):
                    orig_line = line[3:].strip()
                elif "TR [" in line:
                    parts = line.split("]:", 1)
                    if len(parts) == 2:
                        eng = parts[0].split("[")[-1].strip()
                        trans_line = parts[1].strip()
                    else:
                        trans_line = line
                elif line.startswith("TR:"):
                    trans_line = line[3:].strip()
                else:
                    trans_line = line

            self.txt_log.config(state=tk.DISABLED)
            self.add_dialogue_entry(None, orig_line, trans_line, engine=eng)
            return

        self.txt_log.insert(tk.END, f"• {clean_txt}\n", "system_msg")
        self.txt_log.see(tk.END)
        self.txt_log.config(state=tk.DISABLED)

    def set_status(self, text, color="#8892b0"):
        self.status_bar.config(text=text, fg=color)

    def toggle_adult_mode(self):
        val = self.adult_var.get()
        self.config["adult_mode"] = val
        save_config(self.config)
        self.translator.set_adult_mode(val)
        status_msg = "Açık (Sansürsüz Çeviri)" if val else "Kapalı (Standart Çeviri)"
        self.log(f"🔞 18+ Yetişkin Modu: {status_msg}")

    def toggle_tts(self):
        val = self.tts_var.get()
        self.config["tts_enabled"] = val
        save_config(self.config)
        self.tts.set_enabled(val)
        status_msg = "Açık" if val else "Kapalı"
        self.log(f"🔊 Sesli Okuma (Dublaj): {status_msg}")
        self.update_dubbing_info_bar()

    def on_quick_voice_change(self, event=None):
        choice = self.quick_voice_var.get()
        gender = "male" if choice == "Erkek" else "female"
        self.config["narrator_gender"] = gender
        self.tts.set_narrator_gender(gender)

        prov = self.config.get("tts_provider", "edge_tts")
        if gender == "male":
            if prov == "piper":
                voice_id = self.config.get("piper_voice_male", "piper_fahrettin")
            elif prov == "kokoro":
                voice_id = self.config.get("kokoro_voice_male", "am_adam")
            elif prov == "gtts":
                voice_id = "gtts_male"
            elif prov == "google_chirp":
                voice_id = self.config.get("google_voice_male", "tr-TR-Chirp3-HD-Fenrir")
            elif prov == "elevenlabs":
                voice_id = self.config.get("elevenlabs_voice_male", "pNInz6obpgDQGcFmaJgB")
            else:
                voice_id = "tr-TR-AhmetNeural"
        else:
            if prov == "piper":
                voice_id = self.config.get("piper_voice_female", "piper_dfki")
            elif prov == "kokoro":
                voice_id = self.config.get("kokoro_voice_female", "af_bella")
            elif prov == "gtts":
                voice_id = "gtts_female"
            elif prov == "google_chirp":
                voice_id = self.config.get("google_voice_female", "tr-TR-Chirp3-HD-Aoede")
            elif prov == "elevenlabs":
                voice_id = self.config.get("elevenlabs_voice_female", "21m00Tcm4TlvDq8ikWAM")
            else:
                voice_id = "tr-TR-EmelNeural"

        self.config["tts_voice"] = voice_id
        save_config(self.config)
        self.tts.set_default_voice(voice_id)
        friendly = self.tts.get_voice_friendly_name(voice_id)
        self.update_dubbing_info_bar()
        self.log(f"👤 Anlatıcı / Ana Karakter (MC) sesi: {choice} ({friendly})")

    def update_dubbing_info_bar(self):
        if not hasattr(self, "lbl_dub_info"):
            return
        prov = self.config.get("tts_provider", "edge_tts")
        is_tts_on = self.config.get("tts_enabled", True)
        t = self.get_theme_dict()
        if not is_tts_on:
            self.lbl_dub_info.config(
                text="🔇 Dublaj kapalı (Sadece görsel altyazı aktif)",
                fg=t["text_secondary"]
            )
            return

        narr_gender = self.config.get("narrator_gender", "male")
        narr_label = "Erkek" if narr_gender == "male" else "Kadın"
        is_single_voice = getattr(self, "is_dubbing_only_mode", False) or not self.config.get("tts_character_mode", False)

        if prov == "elevenlabs":
            cur_m = self.config.get("elevenlabs_model", "eleven_turbo_v2_5")
            mod = "Flash v2.5" if "flash" in cur_m else "Turbo v2.5"
            f_v = self.tts.get_voice_friendly_name(self.config.get("elevenlabs_voice_female", "21m00Tcm4TlvDq8ikWAM"))
            m_v = self.tts.get_voice_friendly_name(self.config.get("elevenlabs_voice_male", "ErXwobaYiN019PkySvjV"))
            n_v = m_v if narr_gender == "male" else f_v
            
            # Credit tracking
            last_cost = getattr(self.tts, "last_credit_cost", 0)
            total_cost = getattr(self.tts, "total_session_credits", 0)
            if total_cost > 0:
                cost_info = f" | 💳 Son: -{last_cost} (Toplam: -{total_cost} Kredi)"
            else:
                cost_info = " | 💳 0.5x Kredi"

            if is_single_voice:
                txt = f"⚡ Aktif: ElevenLabs ({mod}){cost_info} | 🎙️ Dublajcı: {n_v} ({narr_label})"
            else:
                txt = f"⚡ Aktif: ElevenLabs ({mod}){cost_info} | 👤 MC: {narr_label} ({n_v}) | 👩: {f_v} | 👨: {m_v}"
        elif prov == "google_chirp":
            f_v = self.tts.get_voice_friendly_name(self.config.get("google_voice_female", "tr-TR-Chirp3-HD-Aoede"))
            m_v = self.tts.get_voice_friendly_name(self.config.get("google_voice_male", "tr-TR-Chirp3-HD-Fenrir"))
            n_v = m_v if narr_gender == "male" else f_v
            if is_single_voice:
                txt = f"⚡ Aktif: Google Chirp 3 HD | 🎙️ Dublajcı: {n_v} ({narr_label})"
            else:
                txt = f"⚡ Aktif: Google Chirp 3 HD | 👤 Anlatıcı/MC: {narr_label} ({n_v}) | 👩 Kadın: {f_v} | 👨 Erkek: {m_v}"
        elif prov == "piper":
            f_v = "DFKI (Yerel)"
            m_v = "Fahrettin (Yerel)"
            n_v = m_v if narr_gender == "male" else f_v
            if is_single_voice:
                txt = f"⚡ Aktif: Piper TTS (100% Yerel) | 🎙️ Dublajcı: {n_v} ({narr_label})"
            else:
                txt = f"⚡ Aktif: Piper TTS (100% Yerel Offline) | 👤 Anlatıcı/MC: {narr_label} ({n_v}) | 👩: {f_v} | 👨: {m_v}"
        elif prov == "kokoro":
            if self.tts.is_kokoro_installed():
                f_v = self.tts.get_voice_friendly_name(self.config.get("kokoro_voice_female", "af_bella"))
                m_v = self.tts.get_voice_friendly_name(self.config.get("kokoro_voice_male", "am_adam"))
                n_v = m_v if narr_gender == "male" else f_v
                if is_single_voice:
                    txt = f"⚡ Aktif: Kokoro TTS (Yerel) | 🎙️ Dublajcı: {n_v} ({narr_label})"
                else:
                    txt = f"⚡ Aktif: Kokoro TTS (Yerel Ultra AI Global) | 👤 MC: {narr_label} ({n_v}) | 👩: {f_v} | 👨: {m_v}"
            else:
                txt = "⚡ Aktif: Kokoro TTS (Yerel Global) | ⚠️ Model Henüz İndirilmedi (Ayarlar'dan kurun)"
        elif prov == "gtts":
            f_v = "Google Kadın"
            m_v = "Google Erkek"
            n_v = m_v if narr_gender == "male" else f_v
            if is_single_voice:
                txt = f"⚡ Aktif: Google Çeviri Web TTS | 🎙️ Dublajcı: {n_v} ({narr_label})"
            else:
                txt = f"⚡ Aktif: Google Çeviri Web TTS | 👤 Anlatıcı/MC: {narr_label} ({n_v}) | 👩: {f_v} | 👨: {m_v}"
        else:
            f_v = "Emel"
            m_v = "Ahmet"
            n_v = m_v if narr_gender == "male" else f_v
            if is_single_voice:
                txt = f"⚡ Aktif: Edge-TTS (Ücretsiz) | 🎙️ Dublajcı: {n_v} ({narr_label})"
            else:
                txt = f"⚡ Aktif: Edge-TTS (Ücretsiz) | 👤 Anlatıcı/MC: {narr_label} ({n_v}) | 👩 Kadın: {f_v} | 👨 Erkek: {m_v}"

        self.lbl_dub_info.config(text=txt, fg=t["accent"])

    def open_dubbing_modal(self):
        self.char_modal.show()

    def on_character_discovered(self, name, voice):
        clean_name = name.lower().strip()
        self.config["character_voices"][clean_name] = voice
        act_prof = self.config.get("active_profile", "Genel Profil")
        if "game_profiles" not in self.config:
            self.config["game_profiles"] = {}
        if act_prof not in self.config["game_profiles"]:
            self.config["game_profiles"][act_prof] = {"title": act_prof, "character_voices": {}}
        self.config["game_profiles"][act_prof]["character_voices"][clean_name] = voice
        save_config(self.config)
        self.log(f"🎭 Yeni Karakter Keşfedildi ({act_prof}): {name} -> {voice.split('-')[-1]}")

    def on_char_map_updated(self):
        cur_prof = self.config.get("active_profile", "A Ren'Py Game")
        disp_prof = (cur_prof[:14] + "..") if len(cur_prof) > 14 else cur_prof
        if hasattr(self, "btn_profile_badge"):
            self.btn_profile_badge.config(text=f"🎮 {disp_prof}")
        self.log(f"🎭 Dublaj Masası güncellendi. Aktif Oyun: '{cur_prof}'")

    def adjust_font_size(self, delta):
        cur = self.config.get("font_size", 18)
        new_size = max(12, min(36, cur + delta))
        if new_size != cur:
            self.config["font_size"] = new_size
            save_config(self.config)
            self.overlay.set_font_size(new_size)
            self.lbl_font_size.config(text=f"{new_size}px")
            self.set_status(f"● Altyazı boyutu: {new_size}px", "#00E5FF")

    def clear_log_and_overlay(self):
        self.txt_log.config(state=tk.NORMAL)
        self.txt_log.delete("1.0", tk.END)
        self.txt_log.insert(tk.END, "● Ekran ve diyalog kutusu temizlendi.\n")
        self.txt_log.config(state=tk.DISABLED)
        self.overlay.clear()
        if getattr(self, "bubble_overlay", None):
            self.bubble_overlay.clear()
        self.last_seen_text = ""
        self.recent_spoken_history.clear()
        self._last_spoken_tr = ""
        self._last_spoken_time = 0
        self.set_status("● Ekrandaki altyazı ve diyalog kutusu temizlendi", "#00E5FF")

    def clear_history(self):
        if messagebox.askyesno("Geçmişi Temizle", "Tüm konuşma geçmişini silmek istediğinize emin misiniz?"):
            self.history_window.clear()
            self.set_status("● Konuşma geçmişi temizlendi", "#8892b0")

    def setup_hotkeys(self):
        def on_f7():
            self.root.after(0, self.trigger_select_window)

        def on_f8():
            self.root.after(0, self.trigger_select_region)

        def on_f9():
            self.root.after(0, self.trigger_bubble_translate)

        def on_f10():
            self.root.after(0, self.open_history)

        try:
            keyboard.add_hotkey("f7", on_f7)
            keyboard.add_hotkey("f8", on_f8)
            keyboard.add_hotkey("f9", on_f9)
            keyboard.add_hotkey("f10", on_f10)
            keyboard.add_hotkey("shift+f9", lambda: self.root.after(0, self.clear_bubble_overlay))
        except Exception as e:
            print(f"Hotkey binding exception: {e}")

    def open_history(self):
        self.history_window.show()

    def _detect_window_at(self, screen_x, screen_y):
        """Finds the top-level window at given screen coordinates via Windows API."""
        if sys.platform != "win32":
            return None, "", (0, 0, 0, 0)
        try:
            pt = POINT(int(screen_x), int(screen_y))
            hwnd = user32.WindowFromPoint(pt)
            if not hwnd:
                return None, "", (0, 0, 0, 0)
            root_hwnd = user32.GetAncestor(hwnd, GA_ROOT) or hwnd

            # Don't lock onto Vuno itself, the overlay or desktop
            my_hwnd = user32.GetAncestor(self.root.winfo_id(), GA_ROOT) or self.root.winfo_id()
            overlay_hwnd = user32.GetAncestor(self.overlay.window.winfo_id(), GA_ROOT) or self.overlay.window.winfo_id()
            if root_hwnd in (my_hwnd, overlay_hwnd, user32.GetDesktopWindow()):
                return None, "", (0, 0, 0, 0)

            length = user32.GetWindowTextLengthW(root_hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(root_hwnd, buf, length + 1)
            title = buf.value.strip()

            r = RECT()
            user32.GetWindowRect(root_hwnd, ctypes.byref(r))
            win_rect = (r.left, r.top, r.right - r.left, r.bottom - r.top)
            return root_hwnd, title, win_rect
        except Exception as e:
            print(f"[Window Detect Error]: {e}")
            return None, "", (0, 0, 0, 0)

    def trigger_select_region(self):
        self.overlay.hide()
        self.selector.start()

    def trigger_select_window(self):
        self.overlay.hide()
        self.window_selector.start()

    def on_window_clicked(self, screen_x, screen_y):
        hwnd, title, (wx, wy, ww, wh) = self._detect_window_at(screen_x, screen_y)
        if hwnd and ww > 100 and wh > 100 and title:
            # Check if an existing region is already inside this window
            cur_reg = self.config.get("region")
            if cur_reg and (wx <= cur_reg[0] <= wx + ww) and (wy <= cur_reg[1] <= wy + wh):
                custom_reg = cur_reg
            else:
                # Default subtitle zone: Bottom 20% of the game window
                def_x = int(wx + ww * 0.1)
                def_y = int(wy + wh * 0.78)
                def_w = int(ww * 0.8)
                def_h = int(wh * 0.18)
                custom_reg = [def_x, def_y, def_w, def_h]

            self.lock_to_window(hwnd, title, (wx, wy, ww, wh), custom_region=custom_reg)
        else:
            self.set_status("● Geçerli bir oyun/uygulama penceresi seçilemedi", "#ff5555")
            if self.is_auto_running:
                self.overlay.show()

    def is_ignored_window(self, title):
        if not title:
            return True
        t_low = title.lower().strip()
        ignored_keywords = [
            "sharex", "snipping", "ekran alıntısı", "ekran yakalama", "snip",
            "chrome", "brave", "firefox", "edge", "msedge", "opera", "vivaldi", "browser",
            "task manager", "görev yöneticisi", "file explorer", "dosya gezgini",
            "explorer", "ayarlar", "settings", "program manager", "vunomi", "vuno",
            "visual studio", "code", "obs", "lightshot", "greenshot", "bandicam", "nvidia",
            "film izle", "hentai", "document -"
        ]
        return any(k in t_low for k in ignored_keywords)

    def get_clean_game_title(self, title, hwnd=None):
        if not title or self.is_ignored_window(title):
            return None
        clean = title.strip()
        for sfx in [" - Unreal Engine", " - Unity", " (64-bit)", " (32-bit)", " - Direct3D", " - Vulkan"]:
            if clean.endswith(sfx):
                clean = clean[:-len(sfx)].strip()
        if len(clean) > 35:
            clean = clean[:35].strip()
        return clean or None

    def switch_game_profile(self, game_name, auto_apply_region=False):
        if not game_name or self.is_ignored_window(game_name):
            return
        if "game_profiles" not in self.config:
            self.config["game_profiles"] = {}

        is_new = game_name not in self.config["game_profiles"]
        if is_new:
            self.config["game_profiles"][game_name] = {
                "title": game_name,
                "region": self.config.get("region"),
                "character_voices": {}
            }
            self.log(f"🎮 Yeni Oyun Profili Oluşturuldu: '{game_name}'")

        self.config["active_profile"] = game_name
        prof_data = self.config["game_profiles"][game_name]
        prof_voices = prof_data.get("character_voices", {}).copy()
        self.config["character_voices"] = prof_voices
        self.tts.set_character_voices(prof_voices)

        if auto_apply_region:
            saved_reg = prof_data.get("region")
            if saved_reg and len(saved_reg) == 4:
                self.config["region"] = saved_reg
                self.overlay.place_near_region(*saved_reg)
                self.lbl_region_info.config(text=f"📍 [{saved_reg[0]}, {saved_reg[1]}] | {saved_reg[2]}x{saved_reg[3]}px", fg="#00E5FF")

        if hasattr(self, "btn_profile_badge"):
            disp = (game_name[:14] + "..") if len(game_name) > 14 else game_name
            self.btn_profile_badge.config(text=f"🎮 {disp}")

        save_config(self.config)
        self.log(f"🎮 Oyun Dublaj Profili Devrede: '{game_name}' ({len(prof_voices)} kayıtlı karakter)")
        self.set_status(f"● Oyun Profili: {game_name}", "#00E5FF")

    def auto_scan_and_load_game_profile(self):
        """Scans visible desktop windows to automatically detect running games and load their profile."""
        if not self.config.get("auto_game_profile", False):
            return
        if getattr(self, "locked_hwnd", None) and user32.IsWindow(self.locked_hwnd):
            return

        known_profiles = self.config.get("game_profiles", {})
        if not known_profiles:
            return

        found_match = [None, None, None]  # hwnd, title, game_key

        def enum_proc(hwnd, lparam):
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 2:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            win_title = buf.value.strip()

            if self.is_ignored_window(win_title):
                return True

            my_hwnd = getattr(self.root, "winfo_id", lambda: 0)()
            if my_hwnd and (hwnd == my_hwnd or user32.GetAncestor(hwnd, GA_ROOT) == my_hwnd):
                return True

            for p_name, p_data in known_profiles.items():
                if p_name == "Genel Profil" or self.is_ignored_window(p_name):
                    continue
                p_title = p_data.get("title", p_name)
                if p_title.lower() == win_title.lower() or (len(p_title) >= 4 and p_title.lower() in win_title.lower()):
                    r = RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(r))
                    ww, wh = r.right - r.left, r.bottom - r.top
                    if ww > 200 and wh > 200:
                        found_match[0] = hwnd
                        found_match[1] = win_title
                        found_match[2] = p_name
                        return False
            return True

        try:
            EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            user32.EnumWindows(EnumWindowsProc(enum_proc), 0)
        except Exception:
            pass

        hwnd, win_title, matched_game = found_match
        if hwnd and matched_game:
            r = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            win_rect = (r.left, r.top, r.right - r.left, r.bottom - r.top)
            self.switch_game_profile(matched_game, auto_apply_region=True)
            if self.sticky_var.get():
                prof_reg = self.config["game_profiles"][matched_game].get("region")
                self.lock_to_window(hwnd, win_title, win_rect, custom_region=prof_reg)
                self.log(f"🎯 Oyun Otomatik Algılandı: '{win_title}' -> Dublaj masası ve bölge otomatik yüklendi!")

    def lock_to_window(self, hwnd, title, win_rect, custom_region=None):
        wx, wy, ww, wh = win_rect
        if custom_region:
            x, y, w, h = custom_region
        else:
            cur = self.config.get("region", [wx, wy, ww, wh])
            x, y, w, h = cur

        self.locked_hwnd = hwnd
        self.locked_title = title
        self.last_win_rect = win_rect

        # Automatic Game Profile Switch (only if enabled and not blacklisted)
        if self.config.get("auto_game_profile", False):
            game_name = self.get_clean_game_title(title, hwnd)
            if game_name and game_name not in ("Genel Profil", None) and game_name != self.config.get("active_profile"):
                self.switch_game_profile(game_name)

            if game_name and game_name in self.config.get("game_profiles", {}):
                self.config["game_profiles"][game_name]["region"] = [x, y, w, h]
                self.config["game_profiles"][game_name]["title"] = title

        # Calculate relative coordinates & scaling ratios
        self.rel_x = x - wx
        self.rel_y = y - wy
        self.rel_w = w
        self.rel_h = h
        self.rel_ratio_x = self.rel_x / max(1, ww)
        self.rel_ratio_y = self.rel_y / max(1, wh)
        self.rel_ratio_w = self.rel_w / max(1, ww)
        self.rel_ratio_h = self.rel_h / max(1, wh)

        self.config["region"] = [x, y, w, h]
        save_config(self.config)

        short_title = (title[:18] + "..") if len(title) > 18 else title
        self.lbl_region_info.config(text=f"🧲 Kilit: [{short_title}] | {w}x{h}px", fg="#00E5FF")
        self.btn_unlock_win.pack(side=tk.LEFT, padx=(4, 0))

        self.overlay.place_near_region(x, y, w, h)
        self.last_seen_text = ""
        self.log(f"🧲 Oyun penceresine kilitlendi: '{title}' (Bölge: [{x}, {y}] {w}x{h}px)")
        self.set_status(f"● Pencereye kilitlendi: {short_title}", "#00E5FF")
        if self.is_auto_running:
            self.overlay.show()

    def unlock_window(self):
        self.locked_hwnd = None
        self.locked_title = ""
        self.last_win_rect = (0, 0, 0, 0)
        self.btn_unlock_win.pack_forget()
        if getattr(self, "bubble_overlay", None):
            self.bubble_overlay.clear()
        reg = self.config.get("region")
        if reg:
            self.lbl_region_info.config(text=f"📍 [{reg[0]}, {reg[1]}] | {reg[2]}x{reg[3]}px", fg="#00E5FF")
        else:
            self.lbl_region_info.config(text="Bölge henüz seçilmedi", fg="#8892b0")
        self.set_status("● Pencere kilidi kaldırıldı (Serbest koordinat)", "#8892b0")

    def toggle_sticky_mode(self):
        enabled = self.sticky_var.get()
        self.config["sticky_window"] = enabled
        save_config(self.config)
        if not enabled:
            self.unlock_window()
        else:
            # If region exists, try to lock to whatever window is there
            reg = self.config.get("region")
            if reg:
                hwnd, title, win_rect = self._detect_window_at(reg[0] + reg[2]//2, reg[1] + reg[3]//2)
                if hwnd:
                    self.lock_to_window(hwnd, title, win_rect, custom_region=reg)

    def _check_and_update_sticky_window(self):
        """Checks if the locked game window moved/resized, and shifts the capture region & overlay accordingly."""
        if not self.sticky_var.get() or not self.locked_hwnd:
            return

        if not user32.IsWindow(self.locked_hwnd):
            # Window was closed
            self.unlock_window()
            if getattr(self, "bubble_overlay", None):
                self.bubble_overlay.clear()
            return

        # Check if window is minimized
        top_hwnd = user32.GetAncestor(self.locked_hwnd, GA_ROOT) or self.locked_hwnd
        if user32.IsIconic(top_hwnd):
            if getattr(self.overlay, "is_visible", False):
                self.overlay.hide()
            if getattr(self, "bubble_overlay", None) and self.bubble_overlay._is_visible:
                self.bubble_overlay.clear()
            return
        else:
            if not getattr(self.overlay, "is_visible", False) and self.is_auto_running:
                self.overlay.show()

        # Check foreground window: if user switched away to another application (e.g. Sticky Notes), hide bubbles
        fg_hwnd = user32.GetForegroundWindow()
        if fg_hwnd:
            fg_top = user32.GetAncestor(fg_hwnd, GA_ROOT) or fg_hwnd
            my_hwnd = getattr(self.root, "winfo_id", lambda: 0)()
            my_top = user32.GetAncestor(my_hwnd, GA_ROOT) or my_hwnd
            if fg_top not in (top_hwnd, my_top):
                # Another app is active: hide bubble overlay temporarily so it doesn't float over other windows
                if getattr(self, "bubble_overlay", None) and self.bubble_overlay._is_visible:
                    self.bubble_overlay.window.withdraw()
                    self._bubble_overlay_suspended = True
            else:
                # Target window or Vuno is active: restore bubbles if they were suspended
                if getattr(self, "_bubble_overlay_suspended", False) and getattr(self, "bubble_overlay", None):
                    if self.bubble_overlay._is_visible:
                        self.bubble_overlay.window.deiconify()
                        self.bubble_overlay._ensure_topmost_and_clickthrough()
                    self._bubble_overlay_suspended = False

        r = RECT()
        user32.GetWindowRect(self.locked_hwnd, ctypes.byref(r))
        cur_wx = r.left
        cur_wy = r.top
        cur_ww = r.right - r.left
        cur_wh = r.bottom - r.top

        if cur_ww < 50 or cur_wh < 50:
            return

        last_wx, last_wy, last_ww, last_wh = getattr(self, "last_win_rect", (0, 0, 0, 0))
        # Check if moved or resized (threshold 2 pixels to avoid micro-jitter)
        if (abs(cur_wx - last_wx) > 2) or (abs(cur_wy - last_wy) > 2) or (abs(cur_ww - last_ww) > 4) or (abs(cur_wh - last_wh) > 4):
            self.last_win_rect = (cur_wx, cur_wy, cur_ww, cur_wh)

            if abs(cur_ww - last_ww) <= 4 and abs(cur_wh - last_wh) <= 4:
                # Simple drag / position shift: keep exact offset & size
                new_x = cur_wx + self.rel_x
                new_y = cur_wy + self.rel_y
                new_w = self.rel_w
                new_h = self.rel_h
            else:
                # Window was resized or maximized: adapt proportionally!
                new_x = int(cur_wx + self.rel_ratio_x * cur_ww)
                new_y = int(cur_wy + self.rel_ratio_y * cur_wh)
                new_w = max(30, int(self.rel_ratio_w * cur_ww))
                new_h = max(20, int(self.rel_ratio_h * cur_wh))

            # Update region in memory and config
            self.config["region"] = [new_x, new_y, new_w, new_h]
            save_config(self.config)

            # Shift subtitle overlay smoothly to follow the window!
            self.overlay.place_near_region(new_x, new_y, new_w, new_h)

            short_title = (self.locked_title[:18] + "..") if len(self.locked_title) > 18 else self.locked_title
            self.lbl_region_info.config(text=f"🧲 Kilit: [{short_title}] | {new_w}x{new_h}px", fg="#00E5FF")

    def _sticky_poll_tick(self):
        try:
            self._poll_tick_count = getattr(self, "_poll_tick_count", 0) + 1
            if self.sticky_var.get() and getattr(self, "locked_hwnd", None):
                self._check_and_update_sticky_window()
            elif self.sticky_var.get() and not getattr(self, "locked_hwnd", None):
                if self._poll_tick_count % 12 == 0:
                    self.auto_scan_and_load_game_profile()
        except Exception:
            pass
        self.root.after(250, self._sticky_poll_tick)

    def on_region_selected(self, x, y, w, h):
        self.config["region"] = [x, y, w, h]

        # Update region in active game profile as well
        act_prof = self.config.get("active_profile", "Genel Profil")
        if "game_profiles" in self.config and act_prof in self.config["game_profiles"]:
            self.config["game_profiles"][act_prof]["region"] = [x, y, w, h]

        save_config(self.config)

        if self.sticky_var.get():
            hwnd, title, win_rect = self._detect_window_at(x + w // 2, y + h // 2)
            if hwnd and win_rect[2] > 100 and win_rect[3] > 100 and title and not self.is_ignored_window(title):
                self.lock_to_window(hwnd, title, win_rect, custom_region=[x, y, w, h])
            else:
                self.unlock_window()
                self.lbl_region_info.config(text=f"📍 [{x}, {y}] | {w}x{h}px", fg="#00E5FF")
        else:
            self.unlock_window()
            self.lbl_region_info.config(text=f"📍 [{x}, {y}] | {w}x{h}px", fg="#00E5FF")

        self.overlay.place_near_region(x, y, w, h)
        self.last_seen_text = ""
        self.recent_spoken_history.clear()
        self._last_spoken_tr = ""
        self.log(f"🎯 Yeni bölge seçildi: [{x}, {y}, {w}, {h}]")
        self.set_status("● Bölge seçildi, çeviriye hazır", "#00E5FF")
        if self.is_auto_running:
            self.overlay.show()

    def toggle_overlay(self):
        if self.overlay.window.winfo_viewable():
            self.overlay.hide()
            self.btn_toggle_overlay.config(text="💬 Altyazı: Kapalı", fg="#8892b0", bg="#1f2333")
            self.set_status("● Altyazı penceresi gizlendi", "#8892b0")
        else:
            self.overlay.show()
            self.overlay.update_text("✦ Vuno Canlı Altyazı Ekranı Devrede", "✦ Vuno Subtitle Window Active")
            self.btn_toggle_overlay.config(text="💬 Altyazı: Açık", fg="#00E5FF", bg="#233554")
            self.set_status("● Altyazı penceresi gösteriliyor (Önizleme devrede)", "#00E5FF")

    def _create_tray_image(self):
        """Generates a crisp 64x64 RGBA system tray icon with glowing cyan star/V glyph."""
        img = Image.new('RGBA', (64, 64), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Background dark circular badge
        draw.ellipse([4, 4, 60, 60], fill=(22, 25, 38, 255), outline=(0, 229, 255, 255), width=3)
        # Glowing cyan 'V' letter
        draw.line([(18, 20), (32, 46)], fill=(0, 229, 255, 255), width=5)
        draw.line([(32, 46), (46, 20)], fill=(0, 229, 255, 255), width=5)
        return img

    def setup_system_tray(self):
        """Initializes Windows System Tray icon with interactive controls."""
        try:
            tray_img = self._create_tray_image()
            menu = pystray.Menu(
                pystray.MenuItem("✦ Vuno Çeviri'yi Göster", self.show_from_tray, default=True),
                pystray.MenuItem("▶ Canlı Çeviri (Başlat / Durdur)", lambda i, it: self.root.after(0, self.toggle_auto_translate)),
                pystray.MenuItem("💬 Altyazıyı Aç / Gizle", lambda i, it: self.root.after(0, self.toggle_overlay)),
                pystray.MenuItem("📜 Konuşma Geçmişi (F10)", lambda i, it: self.root.after(0, self.open_history)),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("❌ Tamamen Kapat (Çıkış)", self.quit_app)
            )
            self.tray_icon = pystray.Icon("vuno_ceviri", tray_img, "Vuno Çeviri - Canlı Ekran Çevirmeni", menu)
            self.tray_icon.run_detached()
        except Exception as e:
            print(f"[System Tray Error]: {e}")
            self.tray_icon = None

    def hide_to_tray(self):
        """Hides the main window from taskbar into the system tray."""
        self.root.withdraw()
        self.set_status("● Vuno Çeviri sistem tepsisine (saat yanına) gizlendi", "#8892b0")

    def show_from_tray(self, icon=None, item=None):
        """Restores the main window from system tray."""
        self.root.after(0, self._restore_main_window)

    def _restore_main_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def on_window_close(self):
        """Handles click on the window [X] close button - completely closes the application."""
        self.quit_app()

    def quit_app(self, icon=None, item=None):
        """Cleanly terminates the application, background tasks, and tray icon."""
        try:
            self.stop_auto_translate()
        except Exception:
            pass
        if getattr(self, "tray_icon", None):
            try:
                self.tray_icon.stop()
            except Exception:
                pass
        try:
            self.overlay.window.destroy()
        except Exception:
            pass
        try:
            self.bubble_overlay.destroy()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass
        # Ensure python process exits immediately so no zombie tasks linger in Task Manager
        os._exit(0)

    def on_target_lang_change(self, event=None):
        chosen_display = self.target_lang_var.get()
        code = self.lang_display_map.get(chosen_display, "tr")
        self.config["target_lang"] = code
        save_config(self.config)
        self.translator.set_target_lang(code)
        self.log(f"🌍 Hedef çeviri dili değiştirildi: {chosen_display} ({code.upper()})")
        self.set_status(f"● Hedef dil: {chosen_display}", "#00E5FF")
        self.last_seen_text = ""

    def on_engine_change(self, event=None):
        selected_text = self.cb_engine.get()
        engine_map = getattr(self, "engine_display_to_code", {})
        val = engine_map.get(selected_text)
        if not val:
            if "Çeviri Yok" in selected_text or "Doğrudan" in selected_text:
                val = "none"
            elif "Groq" in selected_text:
                val = "groq"
            elif "DeepL" in selected_text:
                val = "deepl"
            elif "Bing" in selected_text:
                val = "bing"
            elif "Azure" in selected_text:
                val = "azure"
            elif "MyMemory" in selected_text:
                val = "mymemory"
            else:
                val = "gemini_lite"

        self.config["engine"] = val
        save_config(self.config)
        self.translator.set_engine(val)
        self.last_seen_text = ""
        if val == "none":
            self.log("⚙ Çalışma modu: Çeviri Kapalı (Orijinal Altyazı / Metin Doğrudan Seslendirilecek)")
            self.set_status("● Dublaj: Çevirisiz Doğrudan Okuma Modu", "#10b981")
        else:
            self.log(f"⚙ Çeviri motoru değiştirildi: {selected_text}")
            short_title = selected_text.split("(")[0].strip()
            self.set_status(f"● Aktif Motor: {short_title}", "#2563eb")

    @staticmethod
    def _clean_for_comparison(t):
        if not t:
            return ""
        import unicodedata
        import re
        nfkd = unicodedata.normalize('NFKD', str(t))
        ascii_text = ''.join(c for c in nfkd if not unicodedata.combining(c))
        return re.sub(r'[^a-zA-Z0-9]+', '', ascii_text).lower()

    @classmethod
    def _is_same_text(cls, t1, t2):
        """Check if two texts are essentially identical, ignoring minor OCR noise or punctuation flicker."""
        if not t1 and not t2:
            return True
        if not t1 or not t2:
            return False
        if t1 == t2:
            return True

        c1 = cls._clean_for_comparison(t1)
        c2 = cls._clean_for_comparison(t2)

        if not c1 and not c2:
            return True
        if not c1 or not c2:
            return False
        if c1 == c2:
            return True

        l1, l2 = len(c1), len(c2)
        min_l, max_l = min(l1, l2), max(l1, l2)

        # If length difference is more than 3 chars (or > 12% of length), they are likely different/expanded lines
        if (max_l - min_l) > 3 and (min_l / max_l < 0.88):
            return False

        if max_l >= 4:
            import difflib
            ratio = difflib.SequenceMatcher(None, c1, c2).ratio()
            threshold = 0.82 if max_l >= 12 else 0.86
            if ratio >= threshold:
                return True

        return False

    @classmethod
    def _is_same_dialogue(cls, t1, t2):
        """Compare dialogue texts, checking both full line and body without speaker prefix."""
        if not t1 and not t2:
            return True
        if not t1 or not t2:
            return False
        if cls._is_same_text(t1, t2):
            return True

        # Extract body if speaker is present e.g. "Diana: Oh, really?"
        b1 = t1.split(":", 1)[1] if ":" in t1 else t1
        b2 = t2.split(":", 1)[1] if ":" in t2 else t2
        return cls._is_same_text(b1, b2)

    def calculate_adaptive_speech_rate(self, text, now):
        """
        Dynamically analyzes subtitle arrival cadence and spoken text volume,
        computing an adaptive speech rate multiplier (+0% to +60%) to prevent
        speech lag, catch up with fast video dialogues, and prevent cutoffs.
        """
        base_rate_str = self.config.get("tts_rate", "+15%")
        if not self.config.get("adaptive_dubbing_speed", True):
            return base_rate_str

        try:
            base_rate_val = float(str(base_rate_str).replace("%", "").strip())
        except Exception:
            base_rate_val = 15.0
        base_mult = max(0.8, min(1.8, 1.0 + (base_rate_val / 100.0)))

        clean = re.sub(r'[\s\.\,\:\;\-\_\'\"\`\~\!\?\[\]\(\)]+', ' ', text).strip()
        char_len = len(clean)
        if char_len <= 3:
            return base_rate_str

        # 1. Track dialogue intervals
        delta = None
        if self._last_subtitle_arrival > 0:
            raw_delta = now - self._last_subtitle_arrival
            if 0.3 <= raw_delta <= 12.0:
                delta = raw_delta
                self.subtitle_intervals.append(delta)
        self._last_subtitle_arrival = now

        # 2. Estimate available time window
        if self.subtitle_intervals:
            recent_list = list(self.subtitle_intervals)
            if len(recent_list) == 1:
                est_interval = recent_list[0]
            else:
                w1 = recent_list[-1]
                w2 = recent_list[-2]
                w_rest = sum(recent_list[:-2]) / max(1, len(recent_list) - 2) if len(recent_list) > 2 else w2
                est_interval = (w1 * 0.5) + (w2 * 0.3) + (w_rest * 0.2)
        else:
            est_interval = 3.2

        # 3. Expected duration at base rate (Turkish natural speech is ~12.5 chars/sec)
        chars_per_sec_base = 12.5 * base_mult
        expected_dur_base = char_len / chars_per_sec_base

        # 4. Check backlog / overlap
        backlog_boost = 0.0
        if getattr(self.tts, "queue_mode", False):
            q_size = self.tts.get_queue_size()
            is_playing = self.tts.is_playing()
            if q_size >= 1 or is_playing:
                backlog_boost = max(backlog_boost, min(0.35, 0.15 + (q_size * 0.10)))
        elif self._last_speech_duration_est > 0 and delta is not None:
            remaining_old_audio = self._last_speech_duration_est - delta
            if remaining_old_audio > 0.2:
                backlog_boost = min(0.20, (remaining_old_audio / 2.0) * 0.15)

        # 5. Required speed multiplier
        target_dur = max(1.1, est_interval * 0.90)
        required_mult = (expected_dur_base / target_dur) * base_mult + backlog_boost

        # 6. Safe natural bounds (ElevenLabs enforces max 1.20x; Kokoro neural ONNX model max 1.15x; others up to 1.60x)
        prov = getattr(self.tts, "provider", "")
        if prov == "elevenlabs":
            max_allowed = 1.20
        elif prov == "kokoro":
            max_allowed = 1.15
            base_mult = min(1.10, base_mult)
        else:
            max_allowed = 1.60

        if est_interval >= 8.0:
            min_allowed = max(1.0, base_mult - 0.10)
        else:
            min_allowed = base_mult

        final_mult = max(min_allowed, min(max_allowed, required_mult))

        # Store estimated duration for next line
        actual_chars_per_sec = 12.5 * final_mult
        self._last_speech_duration_est = char_len / actual_chars_per_sec

        pct_val = int(round((final_mult - 1.0) * 100.0))
        sign = "+" if pct_val >= 0 else ""
        return f"{sign}{pct_val}%"

    def _apply_translation_result(self, orig, translated):
        if not self.is_auto_running:
            return

        try:
            # 1. Detect and strip [K], [E], [N] gender tag from Gemini
            detected_gender = None
            if translated.startswith("[K]"):
                detected_gender = "female"
                translated = translated[3:].strip()
            elif translated.startswith("[E]"):
                detected_gender = "male"
                translated = translated[3:].strip()
            elif translated.startswith("[N]"):
                detected_gender = "narrator"
                translated = translated[3:].strip()

            # Clean markdown asterisks (*, **) from overlay subtitle text e.g. "**(Ah... Boşalıyorum......)**" -> "(Ah... Boşalıyorum......)"
            translated = re.sub(r'\*+', '', translated).strip()
            # Normalize excessive consecutive dots (4+) to 3 dots for clear visual subtitle typography
            translated = re.sub(r'\.{4,}', '...', translated)
            # Strip trailing timecode or stray player numeric noise from translated text (e.g. "Bilmiyorum, ne kadar sürecek? 20.249." -> "Bilmiyorum, ne kadar sürecek?")
            translated = re.sub(r'\s*\b\d{1,2}[\:\.]\d{2,3}(?:\s*[\/\\\|1lI]\s*\d{1,2}[\:\.]\d{2}(?:[\:\.]\d{2})?)?.*$', '', translated).strip()
            translated = re.sub(r'\s*\b\d{2,}\.\d+.*$', '', translated).strip()
            # Filter and clean video player UI noise (e.g. Türkçe Dublaj, Türkçe Altyazılı, timecodes)
            if self.ocr_engine.is_player_control_line(translated) or self.ocr_engine.is_player_control_line(orig):
                return
            translated = self.ocr_engine.clean_video_player_ui_noise(translated)
            orig = self.ocr_engine.clean_video_player_ui_noise(orig)
            if not translated or not orig or self.ocr_engine.is_player_control_line(translated):
                return

            now = time.time()
            self.last_text_seen_time = now

            # Extract speaker & dialogue body
            spk_tr, dlg_tr = self.tts.parse_speaker_and_text(translated)
            spk_orig, dlg_orig = self.tts.parse_speaker_and_text(orig)
            spk = spk_tr or spk_orig
            speech_body = dlg_tr or (translated if not spk else "")

            # If dialogue body is empty or just the speaker nameplate repeated (e.g. "Diana: Diana" or "Diana"), suppress!
            clean_spk = self._clean_for_comparison(spk) if spk else ""
            clean_body = self._clean_for_comparison(speech_body)
            if not clean_body or (clean_spk and clean_body == clean_spk):
                return

            final_gender = self.tts.resolve_speaker_gender(spk, override_gender=detected_gender)

            if self.config.get("dynamic_subtitle_color", True):
                if final_gender == "female":
                    sub_color = self.config.get("color_female", "#FF69B4")
                elif final_gender == "male":
                    sub_color = self.config.get("color_male", "#00E5FF")
                else:
                    sub_color = self.config.get("color_narrator", "#FFE600")

            is_dub = getattr(self, "is_dubbing_only_mode", False) or self.config.get("engine") == "none"

            # Update overlay - ONLY when NOT in dubbing-only mode
            # In Dubbing Mode (reading Turkish subtitles on video/game), do not obstruct screen with duplicate yellow text!
            if is_dub:
                self.overlay.clear()
                self.overlay.hide()
            else:
                self.overlay.update_text(
                    translated_text=translated,
                    original_text=orig,
                    show_original=self.config.get("show_original", False),
                    color=sub_color
                )

            # Multi-entry sliding window audio deduplication (7.0 seconds window)
            clean_full = self._clean_for_comparison(translated)
            if not hasattr(self, "recent_spoken_tr_history"):
                self.recent_spoken_tr_history = []

            self.recent_spoken_tr_history = [
                (cb, cf, ts) for cb, cf, ts in self.recent_spoken_tr_history
                if now - ts < 10.0
            ]

            is_audio_dup = any(
                (now - ts < 7.0) and (
                    clean_body == cb
                    or clean_full == cf
                    or self._is_same_text(clean_body, cb)
                    or self._is_same_text(clean_full, cf)
                )
                for cb, cf, ts in self.recent_spoken_tr_history
            )

            if is_audio_dup:
                return

            self.recent_spoken_tr_history.append((clean_body, clean_full, now))
            self._last_spoken_tr = translated
            self._last_spoken_time = now

            # Record into history backlog
            self.history_window.add_entry(original=orig, translated=translated)

            # Display translated line in GUI log & update status bar
            if is_dub:
                if not self.config.get("tts_enabled", True):
                    self.add_dialogue_entry(speaker=spk, orig=orig, translated=translated, engine="Dublaj", gender=final_gender, is_dub=True)
                t = self.get_theme_dict()
                self.set_status("● Seslendirildi (Doğrudan Dublaj)", t["accent"])
            else:
                target_lbl = self.config.get("target_lang", "tr").upper()
                engine_code = self.config.get("engine", "gemini_lite")
                engine_name_map = {
                    "gemini_lite": "Gemini",
                    "gemini": "Gemini",
                    "groq": "Groq",
                    "deepl": "DeepL",
                    "bing": "Bing",
                    "azure": "Azure",
                    "mymemory": "MyMemory"
                }
                engine_tag = engine_name_map.get(engine_code, engine_code)

                fallback_note = getattr(self.translator, "last_fallback_note", "")
                if fallback_note:
                    self.add_dialogue_entry(speaker=spk, orig=orig, translated=translated, engine=f"{engine_tag} ➔ MyMemory", gender=final_gender)
                    self.set_status(f"ℹ️ {fallback_note}", "#ffb86c")
                    self.translator.last_fallback_note = ""
                elif "⚠️" in translated:
                    self.add_dialogue_entry(speaker=spk, orig=orig, translated=translated, engine=f"⚠️ {engine_tag}", gender=final_gender)
                    self.set_status(f"⚠️ {engine_tag} Hatası! Otomatik MyMemory yedeğiyle çevrildi.", "#ffb86c")
                else:
                    self.add_dialogue_entry(speaker=spk, orig=orig, translated=translated, engine=engine_tag, gender=final_gender)
                    t = self.get_theme_dict()
                    self.set_status(f"● Çevrildi ({engine_tag})", t["accent"])

            # Calculate dynamic adaptive speech rate for scene dubbing synchronization
            adapted_rate = self.calculate_adaptive_speech_rate(speech_body or translated, now)

            # Speak via Character-aware Neural TTS with Dynamic Gender Switch!
            if (self.is_auto_running or self.is_translating) and self.config.get("tts_enabled", True):
                def on_speak(prov_title, role_desc, voice_name, speech_text, cost=0, is_cached=False, rate=None):
                    if is_cached:
                        cost_str = " (⚡ Önbellek - 0 Kredi)"
                    elif cost and "ElevenLabs" in prov_title:
                        cost_str = f" (💳 -{cost} Kredi)"
                    else:
                        cost_str = ""

                    eff_rate = rate or adapted_rate
                    if self.config.get("adaptive_dubbing_speed", True) and eff_rate:
                        rate_badge = f" [⚡ Hız: {eff_rate}]"
                    else:
                        rate_badge = ""

                    if is_dub or not self.config.get("tts_character_mode", False):
                        log_msg = f"🎙️ [Dublaj | {voice_name}]{rate_badge}{cost_str}: {speech_text}"
                    else:
                        log_msg = f"🎙️ [{prov_title} | {role_desc} ➔ {voice_name}]{rate_badge}{cost_str}: {speech_text}"

                    self.root.after(0, lambda: self.log(log_msg))
                    if "ElevenLabs" in prov_title:
                        self.root.after(0, self.update_dubbing_info_bar)

                self.tts.speak_async(translated, on_speak_info=on_speak, gender=final_gender, custom_rate=adapted_rate)

        except Exception as e:
            try:
                with open("debug.log", "a", encoding="utf-8") as f:
                    f.write(f"[_apply_translation_result error]: {e}\n")
            except Exception:
                pass

    def toggle_auto_translate(self):
        if self.is_auto_running and not getattr(self, "is_dubbing_only_mode", False):
            self.stop_auto_translate()
        else:
            self.start_auto_translate(dubbing_only=False)

    def toggle_live_dubbing(self):
        if self.is_auto_running and getattr(self, "is_dubbing_only_mode", False):
            self.stop_auto_translate()
        else:
            self.start_auto_translate(dubbing_only=True)

    def start_auto_translate(self, dubbing_only=False):
        region = self.config.get("region")
        if not region:
            messagebox.showwarning("Bölge Seçilmedi", "Lütfen önce 'Bölgeyi Kareye Al (F8)' butonuyla diyalog alanını seçin.")
            return

        self.is_auto_running = True
        self.stop_event.clear()
        self.last_seen_text = ""
        self.recent_spoken_history.clear()
        self._last_spoken_tr = ""
        self.is_dubbing_only_mode = dubbing_only
        t = self.get_theme_dict()

        # Determine whether to use Sequential Film Queue mode or Interactive Game mode
        is_queue = dubbing_only or self.config.get("dubbing_queue_mode", True)
        self.tts.set_queue_mode(is_queue)

        if dubbing_only:
            # Sadece Dublaj Modu (Zaten Türkçe olan dizi/film/oyunlar için)
            # Film & Dizi dublajında tek sesli dublaj modunu etkinleştir (karakter ayrıştırmayı kapat)
            self.tts.set_character_mode(False)

            if self.config.get("engine") != "none":
                self.prev_engine = self.config.get("engine", "gemini_lite")
                self.config["engine"] = "none"
                if hasattr(self, "cb_engine") and hasattr(self, "engine_code_to_display"):
                    disp = self.engine_code_to_display.get("none", "🚫 Çeviri Yok (Doğrudan Oku / Sadece Dublaj)")
                    self.cb_engine.set(disp)
                    self.engine_var.set(disp)
                save_config(self.config)

            # Ensure TTS is enabled
            self.tts_var.set(True)
            self.config["tts_enabled"] = True
            self.tts.set_enabled(True)

            # Ekranda altyazı gösterme (zaten filmde Türkçe altyazı var, ekranı kapatmasın)
            self.overlay.clear()
            self.overlay.hide()

            self.btn_dubbing_live.config(text="⏹️ Dublajı Durdur", bg=t["danger"], fg="#ffffff")
            self.btn_auto.config(state="disabled")
            self.set_status("● Doğrudan Dublaj devrede (Türkçe altyazı dinleniyor...)", t["accent"])
            self.log("🎙️ Doğrudan Dublaj Başlatıldı (Film/Dizi Tek Sesli Dublajcı, Çeviri kapalı, Kesintisiz Sıralı Kuyruk devrede).")
        else:
            # Normal Canlı Çeviri Modu (Yabancı dilden Türkçe'ye)
            # Görsel roman / oyun modunda kullanıcının karakter ayrıştırma tercihini uygula
            self.tts.set_character_mode(self.config.get("tts_character_mode", False))

            if self.config.get("engine") == "none":
                restore = getattr(self, "prev_engine", "gemini_lite")
                if restore == "none":
                    restore = "gemini_lite"
                self.config["engine"] = restore
                if hasattr(self, "cb_engine") and hasattr(self, "engine_code_to_display"):
                    disp = self.engine_code_to_display.get(restore, restore)
                    self.cb_engine.set(disp)
                    self.engine_var.set(disp)
                save_config(self.config)

            self.btn_auto.config(text="⏹️ Çeviriyi Durdur", bg=t["danger"], fg="#ffffff")
            self.btn_dubbing_live.config(state="disabled")
            self.set_status("● Canlı çeviri devrede (Diyalog bekleniyor...)", t["accent"])
            self.overlay.show()
            self.log("⚡ Canlı Çeviri Başlatıldı.")

        self.update_dubbing_info_bar()

        self.last_text_seen_time = time.time()
        self.auto_thread = threading.Thread(target=self._auto_translate_loop, daemon=True)
        self.auto_thread.start()

    def stop_auto_translate(self):
        self.is_auto_running = False
        self.stop_event.set()
        self.last_seen_text = ""
        t = self.get_theme_dict()
        self.btn_auto.config(text="▶ Canlı Çeviriyi Başlat (F8)", bg=t["accent"], fg=t["accent_fg"], state="normal")
        self.btn_dubbing_live.config(text="🎙️ Sadece Dublaj", bg=t["btn_sec_bg"], fg=t["accent"], state="normal")
        self.set_status("● İşlem durduruldu", t["text_secondary"])

        # Stop speech immediately
        self.tts.stop()

        # Hide overlay cleanly
        self.overlay.clear()
        self.overlay.hide()
        self.is_dubbing_only_mode = False
        self.root.update_idletasks()

    def _auto_translate_loop(self):
        interval = max(0.25, self.config.get("auto_interval_ms", 350) / 1000.0)
        auto_clear_sec = self.config.get("auto_clear_sec", 6)

        while not self.stop_event.is_set() and self.is_auto_running:
            try:
                region = self.config.get("region")
                if not region:
                    time.sleep(interval)
                    continue

                # Occlusion check: if a window is locked and another window has moved in front of
                # the capture region, skip this frame completely (no translation, no audio).
                if getattr(self, "locked_hwnd", None) and user32.IsWindow(self.locked_hwnd):
                    hwnd_at_region = user32.WindowFromPoint(POINT(region[0] + region[2] // 2, region[1] + region[3] // 2))
                    if hwnd_at_region:
                        root_hwnd = user32.GetAncestor(hwnd_at_region, GA_ROOT) or hwnd_at_region
                        locked_root = user32.GetAncestor(self.locked_hwnd, GA_ROOT) or self.locked_hwnd
                        if root_hwnd != locked_root:
                            time.sleep(interval)
                            continue

                img = self.ocr_engine.capture_region(region)
                if img is None:
                    time.sleep(interval)
                    continue

                is_dub = getattr(self, "is_dubbing_only_mode", False) or self.config.get("engine") == "none"
                if is_dub:
                    # Dublaj Modu: Altyazı dilini otomatik veya kullanıcı seçimine göre belirle
                    dub_opt = self.config.get("dubbing_ocr_lang", "auto")
                    prov = self.config.get("tts_provider", "edge_tts")
                    if dub_opt == "en" or prov == "kokoro":
                        ocr_lang = "en"
                    elif dub_opt == "tr":
                        ocr_lang = "tr"
                    else:
                        # Kokoro saf İngilizce TTS motorudur; diğerleri (Arnold, Ahmet) film dublajında Türkçe altyazı okur
                        ocr_lang = "en" if prov == "kokoro" else "tr"
                else:
                    ocr_lang = "en"
                text = self.ocr_engine.extract_text(img, lang=ocr_lang, is_dubbing=is_dub)
                try:
                    with open("debug.log", "a", encoding="utf-8") as f:
                        f.write(f"[OCR Scanned ({ocr_lang})]: '{text}' (last='{self.last_seen_text}')\n")
                except Exception:
                    pass

                if text:
                    # Video player noise filter (Türkçe Dublaj, Türkçe Altyazılı, Orijinal (Altyazısız), timecodes, etc.)
                    if self.ocr_engine.is_player_control_line(text):
                        time.sleep(interval)
                        continue
                    cleaned_text = self.ocr_engine.clean_dialogue_text(text, lang=ocr_lang)
                    if not cleaned_text or self.ocr_engine.is_player_control_line(cleaned_text):
                        time.sleep(interval)
                        continue
                    text = cleaned_text

                    # 1. Video subtitle fade-in / stabilization debounce:
                    # Subtitles in YouTube and video streams fade in over ~150ms. Scanning during fade-in
                    # captures incomplete translucent letters (e.g. 'thafsqititor', 'fuony').
                    # If this is the start of a new dialogue or a very short fragment, take a 120ms verification frame:
                    if is_dub and (not self.last_seen_text or len(text.split()) <= 2):
                        time.sleep(0.12)
                        img2 = self.ocr_engine.capture_region(region)
                        if img2:
                            t2 = self.ocr_engine.extract_text(img2, lang=ocr_lang, is_dubbing=is_dub)
                            t2 = self.ocr_engine.clean_dialogue_text(t2, lang=ocr_lang)
                            if t2 and len(t2) >= len(text):
                                text = t2
                            elif not t2:
                                # Initial capture was a 1-frame visual flicker/glitch; ignore
                                time.sleep(interval)
                                continue

                    # 2. Check if identical or practically identical to current dialogue
                    if self._is_same_dialogue(text, self.last_seen_text):
                        time.sleep(interval)
                        continue

                    # 3. Check recent spoken history to eliminate OCR glitch ping-pong / rolling subtitle duplicate replay
                    now = time.time()
                    if not hasattr(self, "recent_spoken_history"):
                        self.recent_spoken_history = []
                    self.recent_spoken_history = [
                        (rt, ts) for rt, ts in self.recent_spoken_history
                        if now - ts < 10.0
                    ]
                    c_text = self._clean_for_comparison(text)
                    already_spoken = False
                    for rt, ts in self.recent_spoken_history:
                        if now - ts >= 7.0:
                            continue
                        if self._is_same_dialogue(text, rt):
                            already_spoken = True
                            break
                        c_rt = self._clean_for_comparison(rt)
                        # Multi-word substring/prefix check: prevent re-speaking rolling subtitle lines
                        if c_text and c_rt and (c_text in c_rt or c_rt in c_text):
                            if min(len(c_text), len(c_rt)) / max(len(c_text), len(c_rt)) > 0.70:
                                already_spoken = True
                                break

                    if already_spoken:
                        self.last_seen_text = text
                        time.sleep(interval)
                        continue

                    # Record immediately to prevent subsequent frames from double-translating
                    self.recent_spoken_history.append((text, now))

                    # Screen dialogue legitimately changed:
                    # In game/click mode, silence previous audio. In film dubbing/queue mode, do NOT cut off speech!
                    if not getattr(self.tts, "queue_mode", False):
                        self.tts.stop()
                    self.last_seen_text = text
                    self.last_text_seen_time = now

                    if is_dub:
                        translated = text
                    else:
                        translated = self.translator.translate_text(text)
                        # Track Gemini usage (rough token estimate: ~1.3 tokens per character)
                        self._gemini_request_count = getattr(self, "_gemini_request_count", 0) + 1
                        self._gemini_total_tokens = getattr(self, "_gemini_total_tokens", 0) + int(len(text) * 1.3)
                    try:
                        with open("debug.log", "a", encoding="utf-8") as f:
                            f.write(f"[Translated]: '{translated}'\n")
                    except Exception:
                        pass

                    if translated:
                        self.root.after(0, lambda o=text, t=translated: self._apply_translation_result(o, t))

                elif not text and self.last_seen_text:
                    now = time.time()
                    # Reset last_seen_text after 2.0s of blank screen so subsequent identical subtitles aren't blocked!
                    if now - self.last_text_seen_time > 2.0:
                        self.last_seen_text = ""
                    # Clear subtitle overlay after auto_clear_sec
                    if auto_clear_sec > 0 and (now - self.last_text_seen_time > auto_clear_sec):
                        if not getattr(self.tts, "queue_mode", False):
                            self.tts.stop()
                        self.root.after(0, self.overlay.clear)
            except Exception as e:
                try:
                    with open("debug.log", "a", encoding="utf-8") as f:
                        f.write(f"[AutoTranslate Loop Error]: {e}\n")
                except Exception:
                    pass

            time.sleep(interval)

    # ══════════════════════════════════════════════════════════════════════════
    # VISUAL BUBBLE TRANSLATION (Tek Seferlik / Sayfa Başına İstek Üzerine)
    # ══════════════════════════════════════════════════════════════════════════

    def trigger_bubble_translate(self):
        """
        Sayfayı TEK SEFERDE analiz eder (Sürekli canlı tarama yapmaz;
        kutucuklar ekranda oynamaz, titremez, token israfı olmaz).
        """
        if getattr(self, "is_bubble_busy", False):
            self.set_status("⏳ Sayfa analiz ediliyor, lütfen bekleyin...", "#bd93f9")
            return

        region = self.config.get("region")
        if not region:
            self.log("⚠️ Sayfa Çevirisi için önce bir bölge seçin (F8) veya pencereye kilitleyin (F7).")
            return

        gem_key = self.config.get("gemini_api_key", "") or self.config.get("api_key", "")
        if not gem_key:
            self.log("⚠️ Sayfa Çevirisi için Ayarlar'dan Gemini API anahtarı girilmeli.")
            return

        self.is_bubble_busy = True
        self.btn_bubble.config(text="⏳ Çevriliyor...", bg="#4c1d95")
        active_engine_name = self.engine_code_to_display.get(
            self.config.get("engine", "gemini_lite"), "Seçili Motor"
        ).split("(")[0].strip()  # sadece kısa adı al
        self.set_status("🖼 Gemini Vision balonu okuyor → " + active_engine_name + " çeviriyor...", "#bd93f9")

        # Canlı OCR açıksa çakışmaması için durdur
        if self.is_auto_running:
            self._bubble_paused_auto = True
            self.stop_event.set()
            self.is_auto_running = False
            self.btn_auto.config(text="▶ Canlı Çeviriyi Başlat", bg="#00E5FF", fg="#0a192f")

        threading.Thread(target=self._run_bubble_translate, daemon=True).start()

    def clear_bubble_overlay(self):
        """Ekrana çizilmiş olan konuşma balonlarını kapatır/temizler."""
        self.bubble_overlay.clear()
        self.is_bubble_busy = False
        self.btn_bubble.config(text="🖼 Sayfayı Çevir (F9)", bg="#6d28d9", fg="#ffffff")
        self.set_status("● Balonlar gizlendi. Yeni sayfa için F9'a basın.", "#8892b0")
        self.log("🧹 Ekrandaki konuşma balonları temizlendi.")

    def _run_bubble_translate(self):
        """
        Arka plan iş parçacığı: ekranı 1 kez çeker → Gemini Vision ile analiz eder
        → balonları doğal okuma sırasına (yukarıdan aşağıya) dizer
        → hem ekrana numaralı kutuları koyar hem de Diyalog kutusuna listeler.
        """
        try:
            region = self.config.get("region")
            if not region:
                self.is_bubble_busy = False
                return
            rx, ry, rw, rh = int(region[0]), int(region[1]), int(region[2]), int(region[3])

            import mss
            from PIL import Image as _PILImage
            img = None
            try:
                with mss.mss() as sct:
                    monitor = {"left": rx, "top": ry, "width": rw, "height": rh}
                    sct_img = sct.grab(monitor)
                    img = _PILImage.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            except Exception:
                from PIL import ImageGrab as _IG
                img = _IG.grab(bbox=(rx, ry, rx + rw, ry + rh), all_screens=True)
                if img:
                    img = img.convert("RGB")

            if img is None:
                def on_cap_fail():
                    self.is_bubble_busy = False
                    self.btn_bubble.config(text="🖼 Sayfayı Çevir (F9)", bg="#6d28d9", fg="#ffffff")
                    self.log("⚠️ Ekran görüntüsü yakalanamadı.")
                self.root.after(0, on_cap_fail)
                return

            active_eng = self.engine_code_to_display.get(
                self.config.get("engine", "gemini_lite"), ""
            ).split("(")[0].strip()

            ocr_mode = self.config.get("ocr_mode", "gemini")

            if ocr_mode == "manga_ocr":
                self.root.after(0, lambda: self.set_status(
                    f"📖 Manga-OCR balon okuyor → {active_eng} çeviriyor...", "#f1fa8c"
                ))
                raw_bubbles = self.translator.translate_image_bubbles_manga_ocr(img)
            else:
                self.root.after(0, lambda: self.set_status(
                    f"🖼 Gemini Vision balon okuyor → {active_eng} çeviriyor...", "#bd93f9"
                ))
                raw_bubbles = self.translator.translate_image_bubbles(img)

            # Doğal çizgi roman okuma sırasına göre sırala:
            # Önce dikey şerit (y ekseni), ardından yatay (x ekseni)
            bubbles = sorted(
                raw_bubbles,
                key=lambda b: (
                    b.get("box_px", [0, 0, 0, 0])[1] // 70,  # 70px'lik dikey paneller
                    b.get("box_px", [0, 0, 0, 0])[0]        # Soldan sağa
                )
            )

            def apply_bubbles():
                self.is_bubble_busy = False
                self.btn_bubble.config(text="🖼 Sayfayı Çevir (F9)", bg="#6d28d9", fg="#ffffff")

                if bubbles:
                    n = len(bubbles)
                    active_eng2 = self.engine_code_to_display.get(
                        self.config.get("engine", "gemini_lite"), ""
                    ).split("(")[0].strip()
                    # 1. Ekrana numaralı [1, 2, 3...] balonları çiz (Sabit durur, asla oynamaz)
                    self.bubble_overlay.show_bubbles(rx, ry, rw, rh, bubbles)
                    ocr_label = "Manga-OCR" if ocr_mode == "manga_ocr" else "Gemini Vision"
                    self.set_status(f"🖼 {n} balon okundu ({ocr_label}) • Çeviri: {active_eng2} ✅", "#50fa7b")

                    # 2. 'Son Okunan ve Çevrilen Diyalog' alanına numaralı liste olarak yazdır
                    self.log(f"\n📖 ── [Sayfa Çevirisi — {n} Balon | 🖼 Görüntü Okuma: {ocr_label} | 📝 Çeviri: {active_eng2}] ──")
                    full_dialogue_text = []
                    for idx, b in enumerate(bubbles, 1):
                        tr_text = b.get("tr", "").strip()
                        orig_text = b.get("orig", "").strip()
                        if tr_text:
                            self.log(f"  🗨️ {idx}. Balon: {tr_text}")
                            full_dialogue_text.append(f"{idx}. {tr_text}")
                            # Konuşma geçmişine (F10) ekle
                            self.history_window.add_entry(f"[{idx}. Balon] {orig_text}", tr_text)
                    self.log("──────────────────────────────────────────\n")

                    # 3. Sesli Dublaj açıksa sırayla seslendir
                    if self.tts_var.get() and full_dialogue_text:
                        combined_speech = " ... ".join(full_dialogue_text[:6])
                        threading.Thread(target=self.tts.speak, args=(combined_speech,), daemon=True).start()
                else:
                    self.bubble_overlay.clear()
                    self.set_status("🖼 Bu alanda metin balonu algılanamadı.", "#f1fa8c")
                    self.log("🖼 Seçili alanda metin balonu algılanamadı.")

            self.root.after(0, apply_bubbles)

        except Exception as e:
            def show_err():
                self.is_bubble_busy = False
                self.btn_bubble.config(text="🖼 Sayfayı Çevir (F9)", bg="#6d28d9", fg="#ffffff")
                self.log(f"⚠️ Görsel Çeviri hatası: {type(e).__name__}: {e}")
                self.set_status("⚠️ Hata oluştu.", "#ff5555")
            self.root.after(0, show_err)






    def open_credit_report(self):
        """Opens a styled credit/quota report popup for all active API services."""
        import datetime
        modal = tk.Toplevel(self.root)
        modal.title("💳 API Kredi & Kota Raporu")
        modal.geometry("540x560")
        t = self.get_theme_dict()
        modal.configure(bg=t["bg_win"])
        modal.attributes("-topmost", True)
        modal.grab_set()
        modal.resizable(False, False)

        BG = t["bg_win"]
        CARD = t["bg_card"]
        BORDER = t["border"]
        CYAN = t["accent"]
        GREEN = t["success"]
        YELLOW = t["warning"]
        ORANGE = t["warning"]
        RED = t["danger"]
        PURPLE = t["accent"]
        MUTED = t["text_secondary"]
        TEXT = t["text_primary"]
        BG_SUB = t["bg_card_sub"]

        # ── Header ──────────────────────────────────────────────────────────────
        hdr = tk.Frame(modal, bg=t["bg_card"], pady=12, bd=1, relief=tk.SOLID)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text="💳  API Kredi & Kota Raporu", bg=t["bg_card"], fg=CYAN,
                 font=("Segoe UI", 13, "bold")).pack()
        tk.Label(hdr, text=f"Güncel Zaman: {datetime.datetime.now().strftime('%d.%m.%Y %H:%M:%S')}",
                 bg=t["bg_card"], fg=MUTED, font=("Segoe UI", 8)).pack()

        # ── Scrollable body ──────────────────────────────────────────────────────
        body = tk.Frame(modal, bg=BG)
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=8)

        def make_card(parent, title, color=CYAN):
            outer = tk.Frame(parent, bg=BORDER, bd=1, relief=tk.SOLID)
            outer.pack(fill=tk.X, pady=5)
            inner = tk.Frame(outer, bg=CARD, padx=12, pady=10)
            inner.pack(fill=tk.X)
            tk.Label(inner, text=title, bg=CARD, fg=color,
                     font=("Segoe UI", 9, "bold")).pack(anchor=tk.W)
            sep = tk.Frame(inner, bg=BORDER, height=1)
            sep.pack(fill=tk.X, pady=(3, 6))
            return inner

        def row(parent, label, value, val_color=None):
            f = tk.Frame(parent, bg=CARD)
            f.pack(fill=tk.X, pady=1)
            tk.Label(f, text=label, bg=CARD, fg=MUTED,
                     font=("Segoe UI", 8), width=26, anchor=tk.W).pack(side=tk.LEFT)
            tk.Label(f, text=value, bg=CARD, fg=val_color or TEXT,
                     font=("Segoe UI", 8, "bold"), anchor=tk.W).pack(side=tk.LEFT)

        def bar(parent, used, total, color=GREEN):
            """Draws a progress bar for used/total."""
            if total <= 0:
                return
            f = tk.Frame(parent, bg=CARD)
            f.pack(fill=tk.X, pady=(2, 4))
            pct = min(1.0, used / total)
            bar_frame = tk.Frame(f, bg=BG_SUB, height=10, bd=0)
            bar_frame.pack(fill=tk.X)
            bar_fill = tk.Frame(bar_frame, bg=color if pct < 0.8 else (YELLOW if pct < 0.95 else RED),
                                height=10, width=int(480 * pct))
            bar_fill.place(x=0, y=0)

        # ─────────────────────────────────────────────────────────────────────────
        # 1. ElevenLabs
        # ─────────────────────────────────────────────────────────────────────────
        prov = self.config.get("tts_provider", "edge_tts")
        eleven_card = make_card(body, "⚡  ElevenLabs TTS", YELLOW)

        if prov == "elevenlabs":
            el_key = self.config.get("elevenlabs_api_key", "")
            if el_key:
                # Show a loading label then fetch asynchronously
                lbl_el_status = tk.Label(eleven_card, text="⏳ API'den veri alınıyor...",
                                         bg=CARD, fg=MUTED, font=("Segoe UI", 8))
                lbl_el_status.pack(anchor=tk.W)

                def fetch_eleven():
                    result = self.tts.check_elevenlabs_balance()
                    if result:
                        remaining, total = result
                        used = total - remaining
                        pct = used / total * 100 if total > 0 else 0
                        reset_info = ""
                        # Try to get reset date
                        try:
                            import requests as _req
                            r2 = _req.get("https://api.elevenlabs.io/v1/user/subscription",
                                          headers={"xi-api-key": el_key}, timeout=4, verify=False)
                            if r2.status_code == 200:
                                d = r2.json()
                                reset_ts = d.get("next_character_count_reset_unix", 0)
                                if reset_ts:
                                    dt_reset = datetime.datetime.fromtimestamp(reset_ts)
                                    reset_info = dt_reset.strftime("%d.%m.%Y")
                                tier = d.get("tier", "?")
                                next_invoice = d.get("next_invoice", {})
                                next_amount = next_invoice.get("amount_due_cents", 0) / 100 if next_invoice else 0
                        except Exception:
                            tier = "?"
                            next_amount = 0

                        def update_ui():
                            lbl_el_status.destroy()
                            row(eleven_card, "Plan / Tier:", tier.capitalize() if tier != "?" else "?", PURPLE)
                            row(eleven_card, "Kullanılan Karakter:", f"{used:,}", ORANGE if pct > 70 else GREEN)
                            row(eleven_card, "Toplam Limit:", f"{total:,}", CYAN)
                            row(eleven_card, "Kalan Karakter:", f"{remaining:,}", RED if pct > 90 else (ORANGE if pct > 70 else GREEN))
                            row(eleven_card, "Kullanım Oranı:", f"{pct:.1f}%", RED if pct > 90 else (ORANGE if pct > 70 else GREEN))
                            if reset_info:
                                row(eleven_card, "Sıfırlanma Tarihi:", reset_info, MUTED)
                            bar(eleven_card, used, total)
                            # Session usage
                            sess_total = getattr(self.tts, "total_session_credits", 0)
                            row(eleven_card, "Bu Oturumda Harcanan:", f"{sess_total:,} karakter", ORANGE)
                        modal.after(0, update_ui)
                    else:
                        modal.after(0, lambda: lbl_el_status.config(
                            text="❌ API'e ulaşılamadı. Anahtar geçersiz veya bağlantı yok.", fg=RED))

                threading.Thread(target=fetch_eleven, daemon=True).start()
            else:
                row(eleven_card, "Durum:", "API anahtarı girilmemiş.", RED)
        else:
            row(eleven_card, "Aktif Değil:", "ElevenLabs seçili değil.", MUTED)

        sess_total = getattr(self.tts, "total_session_credits", 0)
        if prov == "elevenlabs":
            row(eleven_card, "Oturum Kullanımı:", f"{sess_total:,} karakter", ORANGE)

        # ─────────────────────────────────────────────────────────────────────────
        # 2. Google Cloud TTS (Chirp)
        # ─────────────────────────────────────────────────────────────────────────
        google_card = make_card(body, "🔵  Google Cloud TTS (Chirp 3 HD & Wavenet)", CYAN)

        goog_synth_count = getattr(self.tts, "_google_synth_count", 0)
        goog_char_count = getattr(self.tts, "_google_char_count", 0)

        if prov == "google_chirp":
            row(google_card, "Durum:", "✅ Aktif", GREEN)
        else:
            row(google_card, "Durum:", "Aktif değil.", MUTED)

        row(google_card, "Ücretsiz Kota (Aylık):", "Chirp HD: 1M / WaveNet: 1M karakter", MUTED)
        row(google_card, "Bu Oturumda Sentez:", f"{goog_synth_count} istek", CYAN)
        row(google_card, "Bu Oturumda Karakter:", f"{goog_char_count:,} karakter", CYAN)
        tk.Label(google_card,
                 text="ℹ️  Google kalan kotasını API üzerinden doğrudan sunmuyor. Cloud Console → IAM & Admin → Quotas bölümünden izleyin.",
                 bg=CARD, fg=MUTED, font=("Segoe UI", 7), wraplength=460, justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))

        # ─────────────────────────────────────────────────────────────────────────
        # 3. Gemini (Translation Engine)
        # ─────────────────────────────────────────────────────────────────────────
        # Determine engine label from config
        _engine_code = self.config.get("engine", "gemini_lite")
        _engine_label_map = {
            "gemini_lite": "Gemini 3.1 Flash-Lite (Google AI)",
            "gemini":      "Gemini 2.5 Flash",
            "groq":        f"Groq Cloud ({self.config.get('groq_model', 'openai/gpt-oss-120b')})",
            "deepl":       "DeepL API (Edebi & Kusursuz)",
            "bing":        "Microsoft Bing (Ücretsiz & Anahtarsız)",
            "azure":       f"Microsoft Azure Translator ({self.config.get('azure_translator_region', 'global')})",
            "mymemory":    "MyMemory (Ücretsiz Web Yedeği)",
        }
        _engine_label = _engine_label_map.get(_engine_code, _engine_code)

        gem_card = make_card(body, f"🤖  {_engine_label} (Aktif Çeviri Motoru)", PURPLE)
        gem_req_count = getattr(self, "_gemini_request_count", 0)
        gem_tok_count = getattr(self, "_gemini_total_tokens", 0)

        if _engine_code in ("gemini_lite", "gemini"):
            active_key = self.config.get("gemini_api_key", "")
            limit_desc = "1.500 istek/gün, 1M token/dk (AI Studio Ücretsiz)"
        elif _engine_code == "groq":
            active_key = self.config.get("groq_api_key", "")
            limit_desc = "30 istek/dk, 14.400 istek/gün (Groq Ücretsiz Tier)"
        elif _engine_code == "deepl":
            active_key = self.config.get("deepl_api_key", "")
            limit_desc = "500.000 karakter/ay (DeepL Free API)"
        elif _engine_code == "bing":
            active_key = "Gerekmez"
            limit_desc = "Tamamen Ücretsiz & Anahtarsız (Microsoft Neural Web API)"
        elif _engine_code == "azure":
            active_key = self.config.get("azure_translator_key", "")
            limit_desc = "2.000.000 karakter/ay (Azure Translator Free F0 Tier)"
        else:
            active_key = "Gerekmez"
            limit_desc = "Sınırsız (MyMemory Web API)"

        row(gem_card, "Aktif Model / Motor:", _engine_label, PURPLE)
        has_k = bool(active_key and active_key != "Gerekmez")
        row(gem_card, "API Anahtarı:", ("✅ Girilmiş" if has_k or active_key == "Gerekmez" else "❌ Boş"), GREEN if (has_k or active_key == "Gerekmez") else RED)
        row(gem_card, "Bu Oturumda İstek:", f"{gem_req_count} istek", CYAN)
        row(gem_card, "Kota / Limit Bilgisi:", limit_desc, MUTED)

        if _engine_code == "deepl" and active_key:
            lbl_dl_status = tk.Label(gem_card, text="⏳ DeepL API'den canlı kota sorgulanıyor...", bg=CARD, fg=MUTED, font=("Segoe UI", 8))
            lbl_dl_status.pack(anchor=tk.W, pady=(4, 0))

            def fetch_deepl_live():
                try:
                    endpoint = "https://api-free.deepl.com/v2/usage" if active_key.endswith(":fx") else "https://api.deepl.com/v2/usage"
                    resp = requests.get(endpoint, headers={"Authorization": f"DeepL-Auth-Key {active_key}"}, timeout=4, verify=False)
                    if resp.status_code == 200:
                        d = resp.json()
                        used = d.get("character_count", 0)
                        limit = d.get("character_limit", 0)
                        rem = max(0, limit - used)
                        def update_dl():
                            lbl_dl_status.destroy()
                            row(gem_card, "DeepL Sunucu Yanıtı:", "✅ Bağlantı Başarılı & Aktif", GREEN)
                            row(gem_card, "Kullanılan Karakter:", f"{used:,}", CYAN)
                            row(gem_card, "Aylık Toplam Limit:", f"{limit:,}", MUTED)
                            row(gem_card, "Kalan Karakter Kotası:", f"{rem:,}", GREEN if rem > 50000 else ORANGE)
                            bar(gem_card, used, limit)
                        modal.after(0, update_dl)
                    else:
                        modal.after(0, lambda: lbl_dl_status.config(text=f"❌ DeepL API Hatası ({resp.status_code}): {resp.text[:60]}", fg=RED))
                except Exception as ex:
                    modal.after(0, lambda: lbl_dl_status.config(text=f"❌ DeepL bağlantı hatası: {str(ex)[:40]}", fg=RED))

            threading.Thread(target=fetch_deepl_live, daemon=True).start()

        tk.Label(gem_card,
                 text="ℹ️  API sağlayıcınızın detaylı anlık harcama grafiğini konsol panelinden takip edebilirsiniz.",
                 bg=CARD, fg=MUTED, font=("Segoe UI", 7), wraplength=460, justify=tk.LEFT).pack(anchor=tk.W, pady=(4, 0))


        # ─────────────────────────────────────────────────────────────────────────
        # 4. Edge-TTS
        # ─────────────────────────────────────────────────────────────────────────
        edge_card = make_card(body, "🆓  Edge-TTS (Ücretsiz — Microsoft)", GREEN)
        row(edge_card, "Ücret:", "Tamamen Ücretsiz", GREEN)
        row(edge_card, "Kota Limiti:", "Yok (Microsoft sunucusu)", GREEN)
        if prov == "edge_tts":
            row(edge_card, "Durum:", "✅ Aktif", GREEN)
        else:
            row(edge_card, "Durum:", "Aktif değil.", MUTED)

        # ─────────────────────────────────────────────────────────────────────────
        # 5. Piper TTS (Yerel Offline)
        # ─────────────────────────────────────────────────────────────────────────
        piper_card = make_card(body, "🖥️  Piper TTS (100% Offline — Donanım Tabanlı)", GREEN)
        row(piper_card, "Ücret & Maliyet:", "0 TL — Tamamen Ücretsiz", GREEN)
        row(piper_card, "İnternet:", "SIFIR (Tamamen Çevrimdışı / Offline)", GREEN)
        row(piper_card, "Donanım Tüketimi:", "CPU ONNX Optimize (~50ms yanıt, 0 FPS kaybı)", CYAN)
        if prov == "piper":
            row(piper_card, "Durum:", "✅ Aktif", GREEN)
        else:
            row(piper_card, "Durum:", "Aktif değil.", MUTED)

        # ─────────────────────────────────────────────────────────────────────────
        # 6. gTTS (Google Web)
        # ─────────────────────────────────────────────────────────────────────────
        gtts_card = make_card(body, "🌐  Google Translate Web TTS (Ücretsiz Bulut)", CYAN)
        row(gtts_card, "Ücret:", "Ücretsiz (API anahtarı gerekmez)", GREEN)
        row(gtts_card, "Rolü:", "Edge-TTS meşgulken harika acil durum yedeği", MUTED)
        if prov == "gtts":
            row(gtts_card, "Durum:", "✅ Aktif", GREEN)
        else:
            row(gtts_card, "Durum:", "Aktif değil.", MUTED)

        # ── Close Button ─────────────────────────────────────────────────────────
        tk.Button(
            modal, text="✕  Kapat",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["btn_sec_bg"],
            activeforeground=t["accent"],
            font=("Segoe UI", 9, "bold"), bd=0, padx=20, pady=7,
            cursor="hand2", command=modal.destroy
        ).pack(pady=(0, 14))

    def apply_theme(self, theme_name=None, accent_name=None):
        theme_name = theme_name or self.config.get("theme", "dark")
        accent_name = accent_name or self.config.get("accent_color", "emerald")
        self.config["theme"] = theme_name
        self.config["accent_color"] = accent_name
        t = get_theme_dict(theme_name, accent_name)
        try:
            self.root.configure(bg=t["bg_win"])
            
            # Header
            if hasattr(self, "header") and self.header.winfo_exists():
                self.header.configure(bg=t["bg_card"], bd=1, relief=tk.SOLID)
            if hasattr(self, "title_lbl") and self.title_lbl.winfo_exists():
                self.title_lbl.configure(bg=t["bg_card"], fg=t["accent"])
            if hasattr(self, "sub_lbl") and self.sub_lbl.winfo_exists():
                self.sub_lbl.configure(bg=t["bg_card"], fg=t["text_secondary"])
            if hasattr(self, "chk_adult") and self.chk_adult.winfo_exists():
                self.chk_adult.configure(
                    bg=t["bg_card"], fg=t["danger"],
                    selectcolor=t["bg_input"], activebackground=t["bg_card"],
                    activeforeground=t["danger"]
                )
            if hasattr(self, "btn_tray") and self.btn_tray.winfo_exists():
                self.btn_tray.configure(
                    bg=t["btn_sec_bg"], fg=t["btn_sec_fg"],
                    activebackground=t["border"]
                )
                
            # Main card
            if hasattr(self, "main_card") and self.main_card.winfo_exists():
                self.main_card.configure(bg=t["bg_win"])
                
            # 1. Region Selection Bar
            if hasattr(self, "reg_frame") and self.reg_frame.winfo_exists():
                self.reg_frame.configure(bg=t["bg_card"], fg=t["text_primary"], bd=1, relief=tk.SOLID)
            if hasattr(self, "reg_inner") and self.reg_inner.winfo_exists():
                self.reg_inner.configure(bg=t["bg_card"])
            if hasattr(self, "btn_select") and self.btn_select.winfo_exists():
                self.btn_select.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
            if hasattr(self, "btn_lock_win") and self.btn_lock_win.winfo_exists():
                self.btn_lock_win.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
            if hasattr(self, "chk_sticky") and self.chk_sticky.winfo_exists():
                self.chk_sticky.configure(
                    bg=t["bg_card"], fg=t["text_primary"],
                    selectcolor=t["bg_input"], activebackground=t["bg_card"],
                    activeforeground=t["accent"]
                )
            if hasattr(self, "lbl_region_info") and self.lbl_region_info.winfo_exists():
                reg = self.config.get("region")
                fg_col = t["accent"] if reg else t["text_secondary"]
                self.lbl_region_info.configure(bg=t["bg_card"], fg=fg_col)
            if hasattr(self, "btn_profile_badge") and self.btn_profile_badge.winfo_exists():
                self.btn_profile_badge.configure(bg=t["badge_bg"], fg=t["badge_fg"], activebackground=t["border"])
                
            # 2. Translation & Dubbing Controls
            if hasattr(self, "action_frame") and self.action_frame.winfo_exists():
                self.action_frame.configure(bg=t["bg_card"], fg=t["text_primary"], bd=1, relief=tk.SOLID)
            if hasattr(self, "act_inner") and self.act_inner.winfo_exists():
                self.act_inner.configure(bg=t["bg_card"])
            if hasattr(self, "btn_auto") and self.btn_auto.winfo_exists():
                if self.is_auto_running and not getattr(self, "is_dubbing_only_mode", False):
                    self.btn_auto.configure(bg=t["danger"], fg="#ffffff", activebackground="#dc2626")
                else:
                    self.btn_auto.configure(bg=t["accent"], fg=t["accent_fg"], activebackground=t["accent_hover"])
            if hasattr(self, "btn_dubbing_live") and self.btn_dubbing_live.winfo_exists():
                if self.is_auto_running and getattr(self, "is_dubbing_only_mode", False):
                    self.btn_dubbing_live.configure(bg=t["danger"], fg="#ffffff", activebackground="#dc2626")
                else:
                    self.btn_dubbing_live.configure(bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"])
            if hasattr(self, "btn_history") and self.btn_history.winfo_exists():
                self.btn_history.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
            if hasattr(self, "btn_cast") and self.btn_cast.winfo_exists():
                self.btn_cast.configure(bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"])
            if hasattr(self, "btn_bubble") and self.btn_bubble.winfo_exists():
                self.btn_bubble.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
            if hasattr(self, "btn_clear_bubble") and self.btn_clear_bubble.winfo_exists():
                self.btn_clear_bubble.configure(bg=t["btn_sec_bg"], fg=t["text_secondary"], activebackground=t["border"])
            if hasattr(self, "chk_tts") and self.chk_tts.winfo_exists():
                self.chk_tts.configure(
                    bg=t["bg_card"], fg=t["text_primary"],
                    selectcolor=t["bg_input"], activebackground=t["bg_card"],
                    activeforeground=t["accent"]
                )
            if hasattr(self, "lbl_narrator") and self.lbl_narrator.winfo_exists():
                self.lbl_narrator.configure(bg=t["bg_card"], fg=t["text_secondary"])
            if hasattr(self, "lbl_lang") and self.lbl_lang.winfo_exists():
                self.lbl_lang.configure(bg=t["bg_card"], fg=t["text_secondary"])
            if hasattr(self, "btn_toggle_overlay") and self.btn_toggle_overlay.winfo_exists():
                self.btn_toggle_overlay.configure(bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"])
            if hasattr(self, "font_frame") and self.font_frame.winfo_exists():
                self.font_frame.configure(bg=t["bg_card"])
            if hasattr(self, "btn_font_dec") and self.btn_font_dec.winfo_exists():
                self.btn_font_dec.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
            if hasattr(self, "lbl_font_size") and self.lbl_font_size.winfo_exists():
                self.lbl_font_size.configure(bg=t["bg_card"], fg=t["accent"])
            if hasattr(self, "btn_font_inc") and self.btn_font_inc.winfo_exists():
                self.btn_font_inc.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
                
            # Dubbing info strip
            if hasattr(self, "dub_info_frame") and self.dub_info_frame.winfo_exists():
                self.dub_info_frame.configure(bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
            if hasattr(self, "lbl_dub_info") and self.lbl_dub_info.winfo_exists():
                self.lbl_dub_info.configure(bg=t["bg_card_sub"], fg=t["accent"])
                
            # 3. Live Log & Preview Box
            if hasattr(self, "log_frame") and self.log_frame.winfo_exists():
                self.log_frame.configure(bg=t["bg_card"], bd=1, relief=tk.SOLID)
            if hasattr(self, "log_title") and self.log_title.winfo_exists():
                self.log_title.configure(bg=t["bg_card_sub"])
            if hasattr(self, "lbl_log_header") and self.lbl_log_header.winfo_exists():
                self.lbl_log_header.configure(bg=t["bg_card_sub"], fg=t["text_secondary"])
            if hasattr(self, "btn_clear_hist") and self.btn_clear_hist.winfo_exists():
                self.btn_clear_hist.configure(bg=t["bg_card_sub"], fg=t["danger"], activebackground=t["border"])
            if hasattr(self, "btn_clear_log") and self.btn_clear_log.winfo_exists():
                self.btn_clear_log.configure(bg=t["bg_card_sub"], fg=t["danger"], activebackground=t["border"])
            if hasattr(self, "txt_log") and self.txt_log.winfo_exists():
                self.txt_log.configure(
                    bg=t["bg_input"], fg=t["text_primary"],
                    insertbackground=t["text_primary"]
                )
                
            # 4. Settings & Motor Bar
            if hasattr(self, "settings_frame") and self.settings_frame.winfo_exists():
                self.settings_frame.configure(bg=t["bg_win"])
            if hasattr(self, "lbl_engine") and self.lbl_engine.winfo_exists():
                self.lbl_engine.configure(bg=t["bg_win"], fg=t["text_secondary"])
            if hasattr(self, "btn_settings") and self.btn_settings.winfo_exists():
                self.btn_settings.configure(bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], activebackground=t["border"])
            if hasattr(self, "btn_credits") and self.btn_credits.winfo_exists():
                self.btn_credits.configure(bg=t["btn_sec_bg"], fg=t["accent"], activebackground=t["border"])
                
            # Status Bar
            if hasattr(self, "status_bar") and self.status_bar.winfo_exists():
                self.status_bar.configure(bg=t["bg_card"], fg=t["text_secondary"])

            self._setup_log_tags(t)
        except Exception as e:
            print(f"[apply_theme error]: {e}")

    def open_settings_modal(self):
        cur_theme = self.config.get("theme", "dark")
        cur_accent = self.config.get("accent_color", "emerald")
        t = get_theme_dict(cur_theme, cur_accent)

        modal = tk.Toplevel(self.root)
        modal.title("Vuno Çeviri — Sistem Ayarları")
        modal.geometry("630x740")
        modal.configure(bg=t["bg_win"])
        modal.attributes("-topmost", True)
        modal.grab_set()

        # Top Header
        top_header = tk.Frame(modal, bg=t["bg_card"], height=54, bd=1, relief=tk.SOLID)
        top_header.pack(fill=tk.X)

        title_box = tk.Frame(top_header, bg=t["bg_card"])
        title_box.pack(side=tk.LEFT, padx=16, pady=8)

        lbl_modal_title = tk.Label(
            title_box, text="⚙️  Vuno Çeviri — Sistem Ayarları",
            bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 12, "bold")
        )
        lbl_modal_title.pack(anchor=tk.W)

        lbl_modal_sub = tk.Label(
            title_box, text="Kurumsal Çeviri Motorları, Seslendirme (TTS), Manga OCR ve Arayüz Teması",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8)
        )
        lbl_modal_sub.pack(anchor=tk.W)

        # Bottom Fixed Bar for Save / Cancel
        bottom_bar = tk.Frame(modal, bg=t["bg_card"], height=52, bd=1, relief=tk.SOLID)
        bottom_bar.pack(side=tk.BOTTOM, fill=tk.X)

        # Tab Selection Bar
        tab_bar = tk.Frame(modal, bg=t["bg_win"])
        tab_bar.pack(fill=tk.X, padx=14, pady=(10, 6))

        tab_buttons = {}
        tab_frames = {}

        tabs = [
            ("trans", "🌐 Çeviri Motorları"),
            ("tts", "🔊 Seslendirme (TTS)"),
            ("ocr", "📖 Manga & OCR"),
            ("ui", "🎨 Görünüm & Sistem")
        ]

        active_tab_var = tk.StringVar(value="trans")

        def show_tab(target):
            active_tab_var.set(target)
            curr_t = get_theme_dict(self.config.get("theme", "dark"), self.config.get("accent_color", "emerald"))
            for tab_id, frame in tab_frames.items():
                if tab_id == target:
                    frame.pack(fill=tk.BOTH, expand=True)
                else:
                    frame.pack_forget()
            for tab_id, btn in tab_buttons.items():
                if tab_id == target:
                    btn.configure(bg=curr_t["accent"], fg=curr_t["accent_fg"], font=("Segoe UI", 9, "bold"))
                else:
                    btn.configure(bg=curr_t["btn_sec_bg"], fg=curr_t["btn_sec_fg"], font=("Segoe UI", 9))

        for tab_id, tab_label in tabs:
            btn = tk.Button(
                tab_bar, text=tab_label,
                bd=0, padx=12, pady=6, cursor="hand2",
                command=lambda tid=tab_id: show_tab(tid)
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            tab_buttons[tab_id] = btn

        tab_container = tk.Frame(modal, bg=t["bg_win"])
        tab_container.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 6))

        def make_tab_canvas():
            f = tk.Frame(tab_container, bg=t["bg_win"])
            c = tk.Canvas(f, bg=t["bg_win"], highlightthickness=0)
            sb = tk.Scrollbar(f, orient="vertical", command=c.yview)
            sc = tk.Frame(c, bg=t["bg_win"])
            sc.bind("<Configure>", lambda e: c.configure(scrollregion=c.bbox("all")))
            cw = c.create_window((0, 0), window=sc, anchor="nw", width=590)
            c.bind("<Configure>", lambda e: c.itemconfig(cw, width=e.width))
            c.configure(yscrollcommand=sb.set)
            c.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            sb.pack(side=tk.RIGHT, fill=tk.Y)
            def _w(e):
                c.yview_scroll(int(-1 * (e.delta / 120)), "units")
            f.bind("<MouseWheel>", _w)
            sc.bind("<MouseWheel>", _w)
            c.bind("<MouseWheel>", _w)
            return f, sc

        f_trans, sc_trans = make_tab_canvas()
        tab_frames["trans"] = f_trans

        f_tts, sc_tts = make_tab_canvas()
        tab_frames["tts"] = f_tts

        f_ocr, sc_ocr = make_tab_canvas()
        tab_frames["ocr"] = f_ocr

        f_ui, sc_ui = make_tab_canvas()
        tab_frames["ui"] = f_ui

        # =========================================================================
        # TAB 1: 🌐 ÇEVİRİ MOTORLARI
        # =========================================================================
        # Card 0: Çevirisiz Doğrudan Okuma (Dublaj Modu)
        card_none = tk.LabelFrame(
            sc_trans, text=" 🚫 Doğrudan Okuma Modu (Çevirisiz Dublaj) ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_none.pack(fill=tk.X, pady=(0, 8), ipady=3)
        tk.Label(
            card_none,
            text="• Ekrandaki metin veya altyazı zaten Türkçe ise (örneğin Türkçe altyazılı dizi/film izlerken)\n"
                 "  çeviri motorunu kapatabilirsiniz.\n"
                 "• OCR taranan metni sıfır gecikmeyle ve API tüketmeden doğrudan seslendiriciye (TTS) aktarır.\n"
                 "• Kullanım: Ana ekrandaki 'Motor' listesinden '🚫 Çeviri Yok' seçeneğini seçmeniz yeterlidir.",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 9), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=10, pady=4)

        # Card 1: Google Gemini
        card_gem = tk.LabelFrame(
            sc_trans, text=" 🤖 Google Gemini AI (Flash-Lite / Vision) ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_gem.pack(fill=tk.X, pady=(0, 8), ipady=4)

        tk.Label(
            card_gem, text="Google AI Studio API Anahtarı:",
            bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W, padx=10, pady=(4, 2))

        api_entry = tk.Entry(
            card_gem, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"],
            font=("Segoe UI", 10), bd=1, relief=tk.SOLID
        )
        api_entry.pack(fill=tk.X, padx=10, pady=2)
        api_entry.insert(0, self.config.get("gemini_api_key", ""))

        gem_row = tk.Frame(card_gem, bg=t["bg_card"])
        gem_row.pack(fill=tk.X, padx=10, pady=4)
        tk.Label(
            gem_row, text="Gemini Modeli:",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 9)
        ).pack(side=tk.LEFT)

        _DEFAULT_GEMINI_MODELS = [
            ("Gemini 3.1 Flash Lite (Önerilen)", "gemini-3.1-flash-lite"),
            ("Gemini 3.5 Flash", "gemini-3.5-flash"),
            ("Gemini 3.5 Flash Lite", "gemini-3.5-flash-lite"),
            ("Gemini 3.6 Flash", "gemini-3.6-flash"),
            ("Gemini 3.7 Flash", "gemini-3.7-flash"),
            ("Gemini 3.8 Flash", "gemini-3.8-flash"),
            ("Gemini 3 Flash Preview", "gemini-3-flash-preview"),
            ("Gemini 2.5 Flash", "gemini-2.5-flash"),
            ("Gemini 2.5 Flash Lite", "gemini-2.5-flash-lite"),
            ("Gemini 3.1 Pro Preview", "gemini-3.1-pro-preview"),
            ("Gemini 2.5 Pro", "gemini-2.5-pro"),
        ]
        cached_gem = self.config.get("gemini_models_cached", [])
        if cached_gem and isinstance(cached_gem, list) and len(cached_gem) > 0:
            gem_models = []
            for item in cached_gem:
                if isinstance(item, (list, tuple)) and len(item) == 2:
                    lbl, mid = item
                else:
                    lbl, mid = str(item), str(item)
                gem_models.append((lbl, mid))
        else:
            gem_models = list(_DEFAULT_GEMINI_MODELS)

        cur_gem_mid = self.config.get("gemini_model", "gemini-3.1-flash-lite")
        seen_gem = {mid for _, mid in gem_models}
        if cur_gem_mid and cur_gem_mid not in seen_gem:
            gem_models.insert(0, (cur_gem_mid, cur_gem_mid))

        gem_mod_map = {lbl: mid for lbl, mid in gem_models}
        inv_gem_mod_map = {mid: lbl for lbl, mid in gem_models}
        gem_model_var = tk.StringVar(value=inv_gem_mod_map.get(cur_gem_mid, gem_models[0][0]))

        cb_gem_model = ttk.Combobox(
            gem_row, textvariable=gem_model_var,
            values=[lbl for lbl, _ in gem_models],
            state="readonly", width=34
        )
        cb_gem_model.pack(side=tk.LEFT, padx=8)

        btn_fetch_gem = tk.Button(
            gem_row, text="🔄 Modelleri Çek",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], font=("Segoe UI", 8, "bold"),
            bd=0, padx=8, pady=3, cursor="hand2"
        )
        btn_fetch_gem.pack(side=tk.LEFT, padx=4)

        lbl_cur_gem_selected = tk.Label(
            card_gem, text=f"📌 Aktif Seçili Model: {cur_gem_mid}",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 8, "bold")
        )
        lbl_cur_gem_selected.pack(anchor=tk.W, padx=10, pady=(2, 2))

        def on_gem_combobox_change(event=None):
            chosen_lbl = gem_model_var.get()
            chosen_id = gem_mod_map.get(chosen_lbl, chosen_lbl)
            self.config["gemini_model"] = chosen_id
            lbl_cur_gem_selected.config(text=f"📌 Aktif Seçili Model: {chosen_id}")

        cb_gem_model.bind("<<ComboboxSelected>>", on_gem_combobox_change)

        lbl_gem_fetch_info = tk.Label(card_gem, text="", bg=t["bg_card"], fg=t["success"], font=("Segoe UI", 8))
        lbl_gem_fetch_info.pack(anchor=tk.W, padx=10)

        def do_fetch_gem_models():
            lbl_gem_fetch_info.config(text="⏳ Modeller çekiliyor...", fg=t["warning"])
            btn_fetch_gem.config(state="disabled")
            def _worker():
                models = fetch_gemini_models(api_entry.get().strip())
                def _done():
                    btn_fetch_gem.config(state="normal")
                    if models:
                        self.config["gemini_models_cached"] = models
                        save_config(self.config)
                        gem_mod_map.clear()
                        inv_gem_mod_map.clear()
                        new_labels = []
                        for item in models:
                            if isinstance(item, (list, tuple)) and len(item) == 2:
                                lbl, mid = item
                            else:
                                lbl, mid = str(item), str(item)
                            gem_mod_map[lbl] = mid
                            inv_gem_mod_map[mid] = lbl
                            new_labels.append(lbl)
                        cb_gem_model["values"] = new_labels
                        cur_id = self.config.get("gemini_model", "")
                        if cur_id in inv_gem_mod_map:
                            gem_model_var.set(inv_gem_mod_map[cur_id])
                            lbl_cur_gem_selected.config(text=f"📌 Aktif Seçili Model: {cur_id}")
                        elif new_labels:
                            first_lbl = new_labels[0]
                            first_id = gem_mod_map[first_lbl]
                            gem_model_var.set(first_lbl)
                            self.config["gemini_model"] = first_id
                            lbl_cur_gem_selected.config(text=f"📌 Aktif Seçili Model: {first_id}")
                        lbl_gem_fetch_info.config(text=f"✅ {len(models)} aktif model bulundu ve kaydedildi.", fg=t["success"])
                    else:
                        lbl_gem_fetch_info.config(text="❌ Modeller çekilemedi. API anahtarını kontrol edin.", fg=t["danger"])
                modal.after(0, _done)
            import threading
            threading.Thread(target=_worker, daemon=True).start()

        btn_fetch_gem.config(command=do_fetch_gem_models)

        # Card 2: Groq Cloud LPU
        card_groq = tk.LabelFrame(
            sc_trans, text=" ⚡ Groq Cloud LPU (Ultra Hızlı AI) ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_groq.pack(fill=tk.X, pady=(0, 8), ipady=4)

        tk.Label(
            card_groq, text="Groq Cloud API Anahtarı (gsk_...):",
            bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W, padx=10, pady=(4, 2))

        groq_entry = tk.Entry(
            card_groq, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"],
            font=("Segoe UI", 10), bd=1, relief=tk.SOLID
        )
        groq_entry.pack(fill=tk.X, padx=10, pady=2)
        groq_entry.insert(0, self.config.get("groq_api_key", ""))

        groq_row = tk.Frame(card_groq, bg=t["bg_card"])
        groq_row.pack(fill=tk.X, padx=10, pady=4)
        tk.Label(
            groq_row, text="Groq Modeli:",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 9)
        ).pack(side=tk.LEFT)

        base_groq_models = [
            ("GPT-OSS 120B (Önerilen - Üst Düzey Zeka & Akıcı)", "openai/gpt-oss-120b"),
            ("GPT-OSS 20B (Ultra Hızlı LPU ~80ms Yanıt)", "openai/gpt-oss-20b"),
            ("Qwen 3.8 27B (Çok Dilli Güçlü Zeka)", "qwen/qwen3.8-27b"),
            ("Llama 3.3 70B Versatile", "llama-3.3-70b-versatile"),
            ("Llama 3.1 8B Instant", "llama-3.1-8b-instant")
        ]
        cached_groq = self.config.get("groq_models_cached", [])
        if cached_groq and isinstance(cached_groq, list) and len(cached_groq) > 0:
            groq_models = []
            for m in cached_groq:
                mid = m[1] if isinstance(m, (list, tuple)) else str(m)
                lbl = m[0] if isinstance(m, (list, tuple)) else str(m)
                groq_models.append((lbl, mid))
        else:
            groq_models = list(base_groq_models)

        cur_groq_mod = self.config.get("groq_model", "openai/gpt-oss-120b")
        seen_groq = {mid for _, mid in groq_models}
        if cur_groq_mod and cur_groq_mod not in seen_groq:
            groq_models.insert(0, (cur_groq_mod, cur_groq_mod))

        groq_mod_map = {lbl: mid for lbl, mid in groq_models}
        inv_groq_mod_map = {mid: lbl for lbl, mid in groq_models}
        groq_model_var = tk.StringVar(value=inv_groq_mod_map.get(cur_groq_mod, groq_models[0][0]))

        cb_groq_model = ttk.Combobox(
            groq_row, textvariable=groq_model_var,
            values=[lbl for lbl, _ in groq_models],
            state="readonly", width=34
        )
        cb_groq_model.pack(side=tk.LEFT, padx=8)

        btn_fetch_groq = tk.Button(
            groq_row, text="🔄 Modelleri Çek",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], font=("Segoe UI", 8, "bold"),
            bd=0, padx=8, pady=3, cursor="hand2"
        )
        btn_fetch_groq.pack(side=tk.LEFT, padx=4)

        lbl_cur_groq_selected = tk.Label(
            card_groq, text=f"📌 Aktif Seçili Model: {cur_groq_mod}",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 8, "bold")
        )
        lbl_cur_groq_selected.pack(anchor=tk.W, padx=10, pady=(2, 2))

        def on_groq_combobox_change(event=None):
            chosen_lbl = groq_model_var.get()
            chosen_id = groq_mod_map.get(chosen_lbl, chosen_lbl)
            self.config["groq_model"] = chosen_id
            lbl_cur_groq_selected.config(text=f"📌 Aktif Seçili Model: {chosen_id}")

        cb_groq_model.bind("<<ComboboxSelected>>", on_groq_combobox_change)

        lbl_groq_fetch_info = tk.Label(card_groq, text="", bg=t["bg_card"], fg=t["success"], font=("Segoe UI", 8))
        lbl_groq_fetch_info.pack(anchor=tk.W, padx=10)

        def do_fetch_groq_models():
            k = groq_entry.get().strip()
            if not k:
                lbl_groq_fetch_info.config(text="⚠️ Önce API anahtarınızı girin.", fg=t["warning"])
                return
            btn_fetch_groq.config(text="⏳ Çekiliyor...", state="disabled")
            def _worker():
                from translator import fetch_groq_models
                models = fetch_groq_models(k)
                def _done():
                    btn_fetch_groq.config(text="🔄 Modelleri Çek", state="normal")
                    if models:
                        self.config["groq_models_cached"] = models
                        save_config(self.config)
                        new_labels = [(m, m) for m in models]
                        groq_mod_map.clear()
                        inv_groq_mod_map.clear()
                        for lbl, mid in new_labels:
                            groq_mod_map[lbl] = mid
                            inv_groq_mod_map[mid] = lbl
                        cb_groq_model["values"] = [lbl for lbl, _ in new_labels]
                        cur_selected = self.config.get("groq_model", "")
                        if cur_selected in inv_groq_mod_map:
                            groq_model_var.set(inv_groq_mod_map[cur_selected])
                            lbl_cur_groq_selected.config(text=f"📌 Aktif Seçili Model: {cur_selected}")
                        elif new_labels:
                            first_lbl = new_labels[0][0]
                            first_id = groq_mod_map[first_lbl]
                            groq_model_var.set(first_lbl)
                            self.config["groq_model"] = first_id
                            lbl_cur_groq_selected.config(text=f"📌 Aktif Seçili Model: {first_id}")
                        lbl_groq_fetch_info.config(text=f"✅ {len(models)} aktif model bulundu ve kaydedildi.", fg=t["success"])
                    else:
                        lbl_groq_fetch_info.config(text="❌ Modeller çekilemedi. API anahtarını kontrol edin.", fg=t["danger"])
                modal.after(0, _done)
            import threading
            threading.Thread(target=_worker, daemon=True).start()

        btn_fetch_groq.config(command=do_fetch_groq_models)

        # Card 3: Bing, DeepL & Azure
        card_others = tk.LabelFrame(
            sc_trans, text=" 🌐 Microsoft Bing, DeepL & Azure Translator ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_others.pack(fill=tk.X, pady=(0, 8), ipady=4)

        tk.Label(
            card_others,
            text="• Microsoft Bing: Tamamen ücretsiz ve anahtarsız Neural MT motoru.\n"
                 "• DeepL: Kusursuz edebi dilbilgisi için API anahtarı (örn: ...:fx) girilebilir.\n"
                 "• Microsoft Azure: Aylık 2 milyon karakter ücretsiz resmi kurumsal çeviri.",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=10, pady=(2, 6))

        tk.Label(card_others, text="DeepL API Anahtarı:", bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, padx=10)
        deepl_entry = tk.Entry(card_others, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"], font=("Segoe UI", 10), bd=1, relief=tk.SOLID)
        deepl_entry.pack(fill=tk.X, padx=10, pady=(2, 6))
        deepl_entry.insert(0, self.config.get("deepl_api_key", ""))

        tk.Label(card_others, text="Azure Translator Anahtarı & Bölge:", bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, padx=10)
        az_row = tk.Frame(card_others, bg=t["bg_card"])
        az_row.pack(fill=tk.X, padx=10, pady=(2, 6))
        azure_key_entry = tk.Entry(az_row, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"], font=("Segoe UI", 10), bd=1, relief=tk.SOLID)
        azure_key_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        azure_key_entry.insert(0, self.config.get("azure_translator_key", ""))

        azure_region_entry = tk.Entry(az_row, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"], font=("Segoe UI", 10), bd=1, relief=tk.SOLID, width=12)
        azure_region_entry.pack(side=tk.RIGHT)
        azure_region_entry.insert(0, self.config.get("azure_translator_region", "global"))

        # =========================================================================
        # TAB 2: 🔊 SESLENDİRME (TTS)
        # =========================================================================
        card_tts_sel = tk.LabelFrame(
            sc_tts, text=" 🔊 TTS Motoru & Sağlayıcı Seçimi ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_tts_sel.pack(fill=tk.X, pady=(0, 8), ipady=4)

        prov_sel_row = tk.Frame(card_tts_sel, bg=t["bg_card"])
        prov_sel_row.pack(fill=tk.X, padx=10, pady=6)
        tk.Label(prov_sel_row, text="Aktif TTS Motoru:", bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)

        tts_providers = [
            ("Microsoft Edge-TTS (Ücretsiz & Dahili)", "edge_tts"),
            ("Piper TTS (Yerel / 100% Offline Sinir Ağı)", "piper"),
            ("Kokoro TTS (Yerel / Ultra AI İngilizce & Global)", "kokoro"),
            ("Google Çeviri TTS (Ücretsiz Web Yedeği)", "gtts"),
            ("Google Cloud TTS (Chirp 3 HD & Wavenet)", "google_chirp"),
            ("ElevenLabs (Ultra AI Türkçe)", "elevenlabs")
        ]
        cur_prov = self.config.get("tts_provider", "edge_tts")
        prov_map = {name: val for name, val in tts_providers}
        inv_prov_map = {val: name for name, val in tts_providers}
        prov_var = tk.StringVar(value=inv_prov_map.get(cur_prov, tts_providers[0][0]))

        cb_prov = ttk.Combobox(
            prov_sel_row, textvariable=prov_var,
            values=[name for name, _ in tts_providers],
            state="readonly", width=36
        )
        cb_prov.pack(side=tk.LEFT, padx=8)

        # Dynamic Provider Detail Frames
        edge_box = tk.Frame(card_tts_sel, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        tk.Label(edge_box, text="✅ Edge-TTS: Tamamen ücretsiz, sıfır kurulum gerektirir. Kadın: Emel, Erkek: Ahmet.", bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 9)).pack(padx=10, pady=6)

        piper_box = tk.Frame(card_tts_sel, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        tk.Label(piper_box, text="✅ Piper TTS: 100% Yerel ve Çevrimdışı. Erkek: Fahrettin, Kadın: DFKI.", bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 9)).pack(padx=10, pady=6)

        kokoro_box = tk.Frame(card_tts_sel, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        lbl_k_status = tk.Label(kokoro_box, bg=t["bg_card_sub"], font=("Segoe UI", 9, "bold"))
        lbl_k_status.pack(side=tk.LEFT, padx=10, pady=6)
        btn_k_dl = tk.Button(kokoro_box, text="⬇ Modeli İndir (~115 MB)", bg=t["accent"], fg=t["accent_fg"], font=("Segoe UI", 8, "bold"), bd=0, padx=8, pady=3, cursor="hand2")
        k_voice_frame = tk.Frame(kokoro_box, bg=t["bg_card_sub"])
        k_fem_map = {lbl: vid for lbl, vid in KOKORO_FEMALE_VOICES}
        inv_k_fem = {vid: lbl for lbl, vid in KOKORO_FEMALE_VOICES}
        cur_k_fem = self.config.get("kokoro_voice_female", "af_bella")
        var_k_fem = tk.StringVar(value=inv_k_fem.get(cur_k_fem, KOKORO_FEMALE_VOICES[0][0]))
        k_male_map = {lbl: vid for lbl, vid in KOKORO_MALE_VOICES}
        inv_k_male = {vid: lbl for lbl, vid in KOKORO_MALE_VOICES}
        cur_k_male = self.config.get("kokoro_voice_male", "am_adam")
        var_k_male = tk.StringVar(value=inv_k_male.get(cur_k_male, KOKORO_MALE_VOICES[0][0]))

        def refresh_kokoro_ui():
            if self.tts.is_kokoro_installed():
                lbl_k_status.config(text="✅ Model Kurulu & Hazır", fg=t["success"])
                btn_k_dl.pack_forget()
                k_voice_frame.pack(fill=tk.X, padx=8, pady=4)
            else:
                lbl_k_status.config(text="⚠️ Model henüz indirilmedi (~115 MB)", fg=t["warning"])
                btn_k_dl.pack(side=tk.RIGHT, padx=10, pady=6)
                k_voice_frame.pack_forget()

        def start_kokoro_download():
            btn_k_dl.config(state="disabled", text="İndiriliyor...")
            def _worker():
                ok, err = self.tts.download_kokoro_model()
                modal.after(0, refresh_kokoro_ui)
            import threading
            threading.Thread(target=_worker, daemon=True).start()
        btn_k_dl.config(command=start_kokoro_download)

        gtts_box = tk.Frame(card_tts_sel, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        tk.Label(gtts_box, text="✅ Google Çeviri TTS: Limitsiz ücretsiz bulut seslendirmesi.", bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 9)).pack(padx=10, pady=6)

        g_box = tk.Frame(card_tts_sel, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        tk.Label(g_box, text="Google Cloud API Anahtarı:", bg=t["bg_card_sub"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, padx=8, pady=(4, 2))
        google_entry = tk.Entry(g_box, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"], font=("Segoe UI", 9), bd=1, relief=tk.SOLID)
        google_entry.pack(fill=tk.X, padx=8, pady=2)
        google_entry.insert(0, self.config.get("google_tts_key", ""))
        g_fem_map = {lbl: vid for lbl, vid in GOOGLE_FEMALE_VOICES}
        inv_g_fem = {vid: lbl for lbl, vid in GOOGLE_FEMALE_VOICES}
        cur_g_fem = self.config.get("google_voice_female", "tr-TR-Chirp3-HD-Aoede")
        var_g_fem = tk.StringVar(value=inv_g_fem.get(cur_g_fem, GOOGLE_FEMALE_VOICES[0][0]))
        g_male_map = {lbl: vid for lbl, vid in GOOGLE_MALE_VOICES}
        inv_g_male = {vid: lbl for lbl, vid in GOOGLE_MALE_VOICES}
        cur_g_male = self.config.get("google_voice_male", "tr-TR-Chirp3-HD-Fenrir")
        var_g_male = tk.StringVar(value=inv_g_male.get(cur_g_male, GOOGLE_MALE_VOICES[0][0]))

        e_box = tk.Frame(card_tts_sel, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        tk.Label(e_box, text="ElevenLabs API Anahtarı (xi-api-key):", bg=t["bg_card_sub"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, padx=8, pady=(4, 2))
        eleven_entry = tk.Entry(e_box, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"], font=("Segoe UI", 9), bd=1, relief=tk.SOLID)
        eleven_entry.pack(fill=tk.X, padx=8, pady=2)
        eleven_entry.insert(0, self.config.get("elevenlabs_key", ""))
        eleven_models = [
            ("Turbo v2.5 (0.5x Kredi - Hızlı & Ekonomik)", "eleven_turbo_v2_5"),
            ("Flash v2.5 (0.5x Kredi - Ultra Hızlı ~75ms)", "eleven_flash_v2_5")
        ]
        el_mod_map = {lbl: mid for lbl, mid in eleven_models}
        inv_el_mod = {mid: lbl for lbl, mid in eleven_models}
        cur_el_mod = self.config.get("elevenlabs_model", "eleven_turbo_v2_5")
        var_el_mod = tk.StringVar(value=inv_el_mod.get(cur_el_mod, eleven_models[0][0]))
        e_fem_map = {lbl: vid for lbl, vid in ELEVEN_FEMALE_VOICES}
        inv_e_fem = {vid: lbl for lbl, vid in ELEVEN_FEMALE_VOICES}
        cur_e_fem = self.config.get("elevenlabs_voice_female", "21m00Tcm4TlvDq8ikWAM")
        var_e_fem = tk.StringVar(value=inv_e_fem.get(cur_e_fem, ELEVEN_FEMALE_VOICES[0][0]))
        e_male_map = {lbl: vid for lbl, vid in ELEVEN_MALE_VOICES}
        inv_e_male = {vid: lbl for lbl, vid in ELEVEN_MALE_VOICES}
        cur_e_male = self.config.get("elevenlabs_voice_male", "ErXwobaYiN019PkySvjV")
        var_e_male = tk.StringVar(value=inv_e_male.get(cur_e_male, ELEVEN_MALE_VOICES[0][0]))

        def update_provider_cards(event=None):
            chosen = prov_map.get(prov_var.get(), "edge_tts")
            for b in [edge_box, piper_box, kokoro_box, gtts_box, g_box, e_box]:
                b.pack_forget()
            if chosen == "piper":
                piper_box.pack(fill=tk.X, padx=10, pady=6)
            elif chosen == "kokoro":
                kokoro_box.pack(fill=tk.X, padx=10, pady=6)
                refresh_kokoro_ui()
            elif chosen == "gtts":
                gtts_box.pack(fill=tk.X, padx=10, pady=6)
            elif chosen == "google_chirp":
                g_box.pack(fill=tk.X, padx=10, pady=6)
            elif chosen == "elevenlabs":
                e_box.pack(fill=tk.X, padx=10, pady=6)
            else:
                edge_box.pack(fill=tk.X, padx=10, pady=6)

        cb_prov.bind("<<ComboboxSelected>>", update_provider_cards)
        update_provider_cards()

        # Dubbing Masası & Hız Kartı
        card_tts_extra = tk.LabelFrame(
            sc_tts, text=" 🎭 Karakter Masası & Ses Hızı ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_tts_extra.pack(fill=tk.X, pady=(0, 8), ipady=4)

        btn_open_cast = tk.Button(
            card_tts_extra, text="🎭 Karakter Seslendirme Masasını Aç (Dublaj)",
            bg=t["btn_sec_bg"], fg=t["accent"], font=("Segoe UI", 9, "bold"),
            bd=0, padx=12, pady=6, cursor="hand2", command=self.open_dubbing_modal
        )
        btn_open_cast.pack(fill=tk.X, padx=10, pady=(4, 6))

        rate_row = tk.Frame(card_tts_extra, bg=t["bg_card"])
        rate_row.pack(fill=tk.X, padx=10, pady=4)
        tk.Label(rate_row, text="Ses Hızı:", bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        rate_map = {
            "Yavaş (-10%)": "-10%",
            "Normal (+0%)": "+0%",
            "Akıcı (+15% - Varsayılan)": "+15%",
            "Hızlı (+25%)": "+25%",
            "Ultra Hızlı (+35%)": "+35%",
            "Çok Hızlı (+50%)": "+50%"
        }
        inv_rate_map = {v: k for k, v in rate_map.items()}
        cur_rate_label = inv_rate_map.get(self.config.get("tts_rate", "+15%"), "Akıcı (+15% - Varsayılan)")
        rate_var = tk.StringVar(value=cur_rate_label)
        cb_rate = ttk.Combobox(rate_row, textvariable=rate_var, values=list(rate_map.keys()), state="readonly", width=26)
        cb_rate.pack(side=tk.LEFT, padx=8)

        # Dinamik Hız Adaptasyonu (Altyazı temposuna göre hızı otomatik ayarlar)
        adaptive_speed_var = tk.BooleanVar(value=self.config.get("adaptive_dubbing_speed", True))
        chk_adaptive = tk.Checkbutton(
            card_tts_extra,
            text="⚡ Dinamik Hız Adaptasyonu (Film & Video Altyazı Senkronu)",
            variable=adaptive_speed_var,
            bg=t["bg_card"], fg=t["accent"], selectcolor=t["bg_input"],
            activebackground=t["bg_card"], activeforeground=t["accent"],
            font=("Segoe UI", 9, "bold")
        )
        chk_adaptive.pack(anchor=tk.W, padx=10, pady=(6, 1))

        tk.Label(
            card_tts_extra,
            text="  • Altyazıların geliş sıklığını ve metin uzunluğunu gerçek zamanlı analiz eder.\n"
                 "  • Hızlı sahnelerde ses hızını yapaylaşmadan dinamik artırarak (+%0 ile +%60 arası)\n"
                 "    dublajın video ile tam senkron kalmasını sağlar, ses gecikmesini ve kesilmelerini önler.",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=14, pady=(0, 4))

        # Kesintisiz Sıralı Dublaj (Film & Dizi Modu - Replikleri yarıda kesmez, peş peşe tamamlar)
        dubbing_queue_var = tk.BooleanVar(value=self.config.get("dubbing_queue_mode", True))
        chk_queue = tk.Checkbutton(
            card_tts_extra,
            text="🎬 Kesintisiz Sıralı Dublaj (Film & Dizi Modu — Replikleri Yarıda Kesmez)",
            variable=dubbing_queue_var,
            bg=t["bg_card"], fg=t["accent"], selectcolor=t["bg_input"],
            activebackground=t["bg_card"], activeforeground=t["accent"],
            font=("Segoe UI", 9, "bold")
        )
        chk_queue.pack(anchor=tk.W, padx=10, pady=(4, 1))

        tk.Label(
            card_tts_extra,
            text="  • Yeni altyazı gelse bile önceki cümlenin sesini yarıda kesmez, sıraya alıp peş peşe seslendirir.\n"
                 "  • Oyunlarda tıklamayla geçiş için kapatılabilir; film ve dizilerde ise açık kalması önerilir.",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=14, pady=(0, 4))

        # Karakter Bazlı Çoklu Seslendirme (Oyun Modu) vs Tek Sesli Dublaj (Film & Dizi Modu)
        character_mode_var = tk.BooleanVar(value=self.config.get("tts_character_mode", False))
        chk_char_mode = tk.Checkbutton(
            card_tts_extra,
            text="🎭 Karakter Bazlı Çoklu Seslendirme (Oyun Modu — Kadın/Erkek Karakterleri Ayrıştırır)",
            variable=character_mode_var,
            bg=t["bg_card"], fg=t["accent"], selectcolor=t["bg_input"],
            activebackground=t["bg_card"], activeforeground=t["accent"],
            font=("Segoe UI", 9, "bold")
        )
        chk_char_mode.pack(anchor=tk.W, padx=10, pady=(4, 1))

        tk.Label(
            card_tts_extra,
            text="  • Açık (Görsel Roman / Oyun): Karakter isimlerini algılayıp Kadın/Erkek seslerine dağıtır.\n"
                 "  • Kapalı (Film & Dizi Dublajı — Önerilen): Tüm replikleri tek bir dublajcı (seçtiğiniz ses) okur;\n"
                 "    altyazıdaki konuşmaları bölmez, farklı seslere karıştırmaz.",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=14, pady=(0, 4))

        # Dublaj Altyazı Dili (Türkçe Altyazı vs İngilizce Altyazı)
        dub_lang_row = tk.Frame(card_tts_extra, bg=t["bg_card"])
        dub_lang_row.pack(fill=tk.X, padx=10, pady=(4, 6))
        tk.Label(dub_lang_row, text="🌐 Dublaj Altyazı Dili:", bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        dub_lang_map = {
            "Otomatik (Motora Göre • Kokoro=İngilizce, Arnold=Türkçe)": "auto",
            "🇹🇷 Türkçe Altyazı (Türkçe film/dizi dublajı)": "tr",
            "🇬🇧 İngilizce Altyazı (İngilizce video/altyazı dinleme)": "en"
        }
        inv_dub_lang_map = {v: k for k, v in dub_lang_map.items()}
        cur_dub_lang = inv_dub_lang_map.get(self.config.get("dubbing_ocr_lang", "auto"), "Otomatik (Motora Göre • Kokoro=İngilizce, Arnold=Türkçe)")
        dub_lang_var = tk.StringVar(value=cur_dub_lang)
        cb_dub_lang = ttk.Combobox(dub_lang_row, textvariable=dub_lang_var, values=list(dub_lang_map.keys()), state="readonly", width=44)
        cb_dub_lang.pack(side=tk.LEFT, padx=8)

        # =========================================================================
        # TAB 3: 📖 MANGA & OCR (F9)
        # =========================================================================
        card_ocr = tk.LabelFrame(
            sc_ocr, text=" 📷 F9 Sayfa Çevirisi — OCR Motoru Seçimi ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_ocr.pack(fill=tk.X, pady=(0, 8), ipady=4)

        ocr_mode_var = tk.StringVar(value=self.config.get("ocr_mode", "gemini"))

        # Gemini Vision Card
        gem_ocr_card = tk.Frame(card_ocr, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        gem_ocr_card.pack(fill=tk.X, padx=8, pady=(4, 4), ipady=3)
        tk.Radiobutton(
            gem_ocr_card, text="🖼  Gemini Vision (Önerilen • İngilizce, Korece, Japonca Tüm Diller • ÜCRETSİZ)",
            variable=ocr_mode_var, value="gemini",
            bg=t["bg_card_sub"], fg=t["accent"], selectcolor=t["bg_input"],
            activebackground=t["bg_card_sub"], activeforeground=t["accent"],
            font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W, padx=8, pady=(2, 1))
        tk.Label(
            gem_ocr_card,
            text="• İngilizce, Korece (Manhwa), Japonca tüm dillerde balonları mükemmel bulur.\n"
                 "• Konuşma akışını ve sahne bağlamını anlar, akıcı doğal Türkçe çevirir.\n"
                 "• %100 ÜCRETSİZ: Google AI Studio ile günde 1.500 sayfa / 0 TL.",
            bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 8), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=24, pady=(0, 4))

        # Manga OCR Card
        mocr_card = tk.Frame(card_ocr, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
        mocr_card.pack(fill=tk.X, padx=8, pady=(4, 6), ipady=3)
        tk.Radiobutton(
            mocr_card, text="📖  Manga-OCR (Yalnızca Orijinal JAPONCA Çizgi Romanlar İçin)",
            variable=ocr_mode_var, value="manga_ocr",
            bg=t["bg_card_sub"], fg=t["success"], selectcolor=t["bg_input"],
            activebackground=t["bg_card_sub"], activeforeground=t["success"],
            font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W, padx=8, pady=(2, 1))
        tk.Label(
            mocr_card,
            text="• ⚠️ DİKKAT: Yalnızca ham Japonca karakterleri (Kanji/Kana) okur. İngilizce metinleri desteklemez!\n"
                 "• Tamamen yerel / çevrimdışı model (~400 MB).\n"
                 "• Metin çevirisi: seçtiğiniz motor (Azure, DeepL vb.) üzerinden yapılır.",
            bg=t["bg_card_sub"], fg=t["text_secondary"], font=("Segoe UI", 8), justify=tk.LEFT
        ).pack(anchor=tk.W, padx=24, pady=(0, 4))

        mocr_action_row = tk.Frame(mocr_card, bg=t["bg_card_sub"])
        mocr_action_row.pack(fill=tk.X, padx=24, pady=(0, 6))

        lbl_mocr_status = tk.Label(mocr_action_row, bg=t["bg_card_sub"], font=("Segoe UI", 8, "bold"))
        lbl_mocr_status.pack(side=tk.LEFT)

        btn_mocr_install = tk.Button(
            mocr_action_row, text="⬇ Manga-OCR Modelini Kur (~400 MB)",
            bg=t["accent"], fg=t["accent_fg"], font=("Segoe UI", 8, "bold"),
            bd=0, padx=10, pady=3, cursor="hand2"
        )

        def refresh_mocr_ui():
            if is_manga_ocr_model_ready():
                lbl_mocr_status.config(text="✅ Manga-OCR Kurulu & Model Hazır", fg=t["success"])
                btn_mocr_install.pack_forget()
            else:
                lbl_mocr_status.config(text="⚠️ Model henüz indirilmedi (~400 MB)", fg=t["warning"])
                btn_mocr_install.config(state="normal", bg=t["accent"], fg=t["accent_fg"], text="⬇ Manga-OCR Modelini Kur (~400 MB)")
                btn_mocr_install.pack(side=tk.LEFT, padx=(10, 0))

        def start_mocr_install():
            btn_mocr_install.config(state="disabled", text="Kuruluyor...")
            def _worker():
                def _prog(pct, msg):
                    try:
                        modal.after(0, lambda: lbl_mocr_status.config(text=f"⬇ {msg} ({pct}%)", fg=t["accent"]))
                    except Exception:
                        pass
                ok, err = install_manga_ocr(progress_callback=_prog)
                try:
                    if ok:
                        modal.after(0, refresh_mocr_ui)
                        modal.after(0, lambda: messagebox.showinfo("Manga-OCR", "Manga-OCR başarıyla kuruldu!", parent=modal))
                    else:
                        modal.after(0, lambda: (
                            btn_mocr_install.config(state="normal", text="Tekrar Dene"),
                            lbl_mocr_status.config(text=f"❌ Hata: {err[:80]}", fg=t["danger"])
                        ))
                except Exception:
                    pass
            import threading
            threading.Thread(target=_worker, daemon=True).start()

        btn_mocr_install.config(command=start_mocr_install)
        refresh_mocr_ui()

        # =========================================================================
        # TAB 4: 🎨 GÖRÜNÜM & SİSTEM
        # =========================================================================
        card_theme = tk.LabelFrame(
            sc_ui, text=" 🎨 Arayüz Teması & Kurumsal Renk ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_theme.pack(fill=tk.X, pady=(0, 8), ipady=4)

        theme_var = tk.StringVar(value=self.config.get("theme", "dark"))
        accent_var = tk.StringVar(value=self.config.get("accent_color", "emerald"))

        def on_theme_or_accent_changed():
            new_theme = theme_var.get()
            new_accent = accent_var.get()
            self.apply_theme(new_theme, new_accent)
            show_tab(active_tab_var.get())

        tk.Label(
            card_theme, text="Görünüm Modu:",
            bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W, padx=10, pady=(4, 2))

        theme_row = tk.Frame(card_theme, bg=t["bg_card"])
        theme_row.pack(fill=tk.X, padx=10, pady=2)

        tk.Radiobutton(
            theme_row, text="🌑  Koyu Tema (Kurumsal Slate & Gece Modu)",
            variable=theme_var, value="dark", command=on_theme_or_accent_changed,
            bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"],
            font=("Segoe UI", 9, "bold")
        ).pack(side=tk.LEFT, padx=(0, 16))

        tk.Radiobutton(
            theme_row, text="☀️  Açık Tema (Kurumsal Modern & Ferah)",
            variable=theme_var, value="light", command=on_theme_or_accent_changed,
            bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"],
            font=("Segoe UI", 9, "bold")
        ).pack(side=tk.LEFT)

        tk.Label(
            card_theme, text="Vurgu ve Buton Rengi (Popüler Kurumsal Renk Paleti):",
            bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W, padx=10, pady=(10, 4))

        accent_grid = tk.Frame(card_theme, bg=t["bg_card"])
        accent_grid.pack(fill=tk.X, padx=10, pady=2)

        accents_list = [
            ("emerald", "🟢 Koyu Zümrüt Yeşili (Önerilen)"),
            ("blue", "🔵 Kraliyet Mavisi"),
            ("indigo", "🟣 Modern İndigo"),
            ("amber", "🟠 Sıcak Kehribar"),
            ("ruby", "🔴 Yakut Kırmızısı"),
            ("graphite", "⚪ Modern Grafit")
        ]

        for i, (ackey, actitle) in enumerate(accents_list):
            row_idx = i // 2
            col_idx = i % 2
            rb = tk.Radiobutton(
                accent_grid, text=actitle,
                variable=accent_var, value=ackey, command=on_theme_or_accent_changed,
                bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"],
                font=("Segoe UI", 9)
            )
            rb.grid(row=row_idx, column=col_idx, sticky=tk.W, padx=8, pady=3)

        card_sub = tk.LabelFrame(
            sc_ui, text=" 🎬 Altyazı Tasarımı ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_sub.pack(fill=tk.X, pady=(0, 8), ipady=4)

        style_var = tk.StringVar(value=self.config.get("subtitle_style", "cinema"))
        tk.Radiobutton(card_sub, text="🎬 Film Altyazısı (Transparan arkaplan + Siyah kontur)", variable=style_var, value="cinema", bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"], font=("Segoe UI", 9)).pack(anchor=tk.W, padx=10, pady=1)
        tk.Radiobutton(card_sub, text="🗂️ Modern Kart (Hafif yarı saydam kutu)", variable=style_var, value="card", bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"], font=("Segoe UI", 9)).pack(anchor=tk.W, padx=10, pady=1)

        shadow_var = tk.BooleanVar(value=self.config.get("subtitle_bg_shadow", False))
        tk.Checkbutton(card_sub, text="⬛ Koyu gölge / karartma şeridi (Parlak sahneler için)", variable=shadow_var, bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"], font=("Segoe UI", 9)).pack(anchor=tk.W, padx=10, pady=(2, 4))

        sub_opt_row = tk.Frame(card_sub, bg=t["bg_card"])
        sub_opt_row.pack(fill=tk.X, padx=10, pady=4)
        tk.Label(sub_opt_row, text="Renk:", bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        color_var = tk.StringVar(value=self.config.get("subtitle_color", "#FFE600"))
        cb_color = ttk.Combobox(sub_opt_row, textvariable=color_var, values=["#FFE600", "#FFFFFF", "#00E5FF", "#FFEB3B"], state="readonly", width=10)
        cb_color.pack(side=tk.LEFT, padx=8)

        tk.Label(card_sub, text="Yazı Boyutu (12px - 36px):", bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8)).pack(anchor=tk.W, padx=10, pady=(4, 0))
        size_scale = tk.Scale(card_sub, from_=12, to=36, orient=tk.HORIZONTAL, bg=t["bg_card"], fg=t["text_primary"], highlightthickness=0)
        size_scale.set(self.config.get("font_size", 18))
        size_scale.pack(fill=tk.X, padx=10, pady=2)

        tk.Label(card_sub, text="Otomatik Altyazı Temizleme (0 - 15 sn):", bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8)).pack(anchor=tk.W, padx=10, pady=(4, 0))
        clear_scale = tk.Scale(card_sub, from_=0, to=15, orient=tk.HORIZONTAL, bg=t["bg_card"], fg=t["text_primary"], highlightthickness=0)
        clear_scale.set(self.config.get("auto_clear_sec", 6))
        clear_scale.pack(fill=tk.X, padx=10, pady=2)

        card_sys = tk.LabelFrame(
            sc_ui, text=" ⚙️ Sistem & Altyazı Seçenekleri ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 10, "bold"),
            bd=1, relief=tk.SOLID
        )
        card_sys.pack(fill=tk.X, pady=(0, 8), ipady=4)

        show_orig_var = tk.BooleanVar(value=self.config.get("show_original", False))
        tk.Checkbutton(card_sys, text="Orijinal İngilizce cümleyi parantez içinde göster", variable=show_orig_var, bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"], font=("Segoe UI", 9)).pack(anchor=tk.W, padx=10, pady=2)

        dyn_color_var = tk.BooleanVar(value=self.config.get("dynamic_subtitle_color", True))
        tk.Checkbutton(card_sys, text="🎨 Karaktere / Cinsiyete Göre Dinamik Renk (Kadın: Pembe, Erkek: Mavi)", variable=dyn_color_var, bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"], font=("Segoe UI", 9)).pack(anchor=tk.W, padx=10, pady=2)

        auto_prof_var = tk.BooleanVar(value=self.config.get("auto_game_profile", False))
        tk.Checkbutton(card_sys, text="🎮 Otomatik Oyun Dublaj Profili Oluştur (Pencere Değişince)", variable=auto_prof_var, bg=t["bg_card"], fg=t["text_primary"], selectcolor=t["bg_input"], font=("Segoe UI", 9)).pack(anchor=tk.W, padx=10, pady=(2, 6))

        # Save Button in Bottom Bar
        def save_and_close():
            self.config["theme"] = theme_var.get()
            self.config["accent_color"] = accent_var.get()
            self.config["gemini_api_key"] = api_entry.get().strip()
            self.config["gemini_model"] = gem_mod_map.get(gem_model_var.get(), gem_model_var.get())
            self.config["ocr_mode"] = ocr_mode_var.get()
            self.config["groq_api_key"] = groq_entry.get().strip()
            self.config["groq_model"] = groq_mod_map.get(groq_model_var.get(), groq_model_var.get())
            self.config["deepl_api_key"] = deepl_entry.get().strip()
            self.config["azure_translator_key"] = azure_key_entry.get().strip()
            self.config["azure_translator_region"] = azure_region_entry.get().strip() or "global"

            chosen_prov = prov_map.get(prov_var.get(), "edge_tts")
            self.config["tts_provider"] = chosen_prov
            self.config["google_tts_key"] = google_entry.get().strip()
            self.config["elevenlabs_key"] = eleven_entry.get().strip()

            g_f = g_fem_map.get(var_g_fem.get(), "tr-TR-Chirp3-HD-Aoede")
            g_m = g_male_map.get(var_g_male.get(), "tr-TR-Chirp3-HD-Fenrir")
            self.config["google_voice_female"] = g_f
            self.config["google_voice_male"] = g_m
            self.tts.set_google_voices(g_f, g_m)

            el_m = el_mod_map.get(var_el_mod.get(), "eleven_turbo_v2_5")
            e_f = e_fem_map.get(var_e_fem.get(), "21m00Tcm4TlvDq8ikWAM")
            e_m = e_male_map.get(var_e_male.get(), "pNInz6obpgDQGcFmaJgB")
            self.config["elevenlabs_model"] = el_m
            self.config["elevenlabs_voice_female"] = e_f
            self.config["elevenlabs_voice_male"] = e_m
            self.tts.set_elevenlabs_model(el_m)
            self.tts.set_elevenlabs_voices(e_f, e_m)

            k_f = k_fem_map.get(var_k_fem.get(), "af_bella")
            k_m = k_male_map.get(var_k_male.get(), "am_adam")
            self.config["kokoro_voice_female"] = k_f
            self.config["kokoro_voice_male"] = k_m
            self.tts.set_kokoro_voices(k_f, k_m)

            self.config["subtitle_style"] = style_var.get()
            self.config["subtitle_color"] = color_var.get()
            self.config["subtitle_bg_shadow"] = shadow_var.get()
            chosen_rate = rate_map.get(rate_var.get(), "+15%")
            self.config["tts_rate"] = chosen_rate
            self.config["adaptive_dubbing_speed"] = adaptive_speed_var.get()
            self.config["dubbing_queue_mode"] = dubbing_queue_var.get()
            self.tts.set_queue_mode(self.config["dubbing_queue_mode"] or getattr(self, "is_dubbing_only_mode", False))
            self.config["tts_character_mode"] = character_mode_var.get()
            if not getattr(self, "is_dubbing_only_mode", False):
                self.tts.set_character_mode(self.config["tts_character_mode"])
            self.config["dubbing_ocr_lang"] = dub_lang_map.get(dub_lang_var.get(), "auto")
            self.config["font_size"] = size_scale.get()
            self.config["auto_clear_sec"] = clear_scale.get()
            self.config["show_original"] = show_orig_var.get()
            self.config["dynamic_subtitle_color"] = dyn_color_var.get()
            self.config["auto_game_profile"] = auto_prof_var.get()

            save_config(self.config)

            self.translator.set_api_key(self.config["gemini_api_key"])
            self.translator.set_gemini_model(self.config["gemini_model"])
            self.translator.set_ocr_mode(self.config["ocr_mode"])
            self.translator.set_groq_config(self.config["groq_api_key"], self.config["groq_model"])
            self.translator.set_deepl_key(self.config["deepl_api_key"])
            self.translator.set_azure_config(self.config["azure_translator_key"], self.config["azure_translator_region"])
            self.tts.set_provider(chosen_prov)
            self.tts.set_google_key(self.config["google_tts_key"])
            self.tts.set_elevenlabs_key(self.config["elevenlabs_key"])
            self.tts.set_rate(chosen_rate)

            self.overlay.set_style(self.config["subtitle_style"], self.config["subtitle_color"])
            self.overlay.set_bg_shadow(self.config["subtitle_bg_shadow"])
            self.overlay.set_font_size(self.config["font_size"])
            if hasattr(self, "lbl_font_size"):
                self.lbl_font_size.config(text=f"{self.config['font_size']}px")

            self.apply_theme(self.config["theme"], self.config["accent_color"])
            modal.destroy()
            self.update_dubbing_info_bar()
            prov_display = self.tts.get_provider_title()
            acc_title = ACCENT_PALETTES.get(self.config['accent_color'], {}).get('title', self.config['accent_color'])
            self.log(f"⚙ Ayarlar güncellendi. Tema: {self.config['theme'].upper()} | Vurgu: {acc_title} | TTS: {prov_display}")

        btn_save = tk.Button(
            bottom_bar, text="✓ Değişiklikleri Kaydet",
            bg=t["accent"], fg=t["accent_fg"], font=("Segoe UI", 10, "bold"),
            bd=0, padx=18, pady=6, cursor="hand2", command=save_and_close
        )
        btn_save.pack(side=tk.RIGHT, padx=14, pady=8)

        btn_cancel = tk.Button(
            bottom_bar, text="Vazgeç",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], font=("Segoe UI", 10),
            bd=0, padx=12, pady=6, cursor="hand2", command=modal.destroy
        )
        btn_cancel.pack(side=tk.RIGHT, padx=6, pady=8)

        show_tab("trans")


def main():
    try:
        # Guarantee single-instance: terminate any other python process running this main.py
        import os
        current_pid = os.getpid()
        try:
            import subprocess
            cmd = f'Get-CimInstance Win32_Process | Where-Object {{ ($_.ProcessName -match "python") -and ($_.CommandLine -match "main.py") -and ($_.ProcessId -ne {current_pid}) }} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}'
            subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=2)
        except Exception:
            pass

        root = tk.Tk()
        app = VunoApp(root)
        root.mainloop()
    except Exception as e:
        import traceback
        with open("crash.log", "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise e

if __name__ == "__main__":
    main()
