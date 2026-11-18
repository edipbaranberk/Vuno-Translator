import tkinter as tk
from tkinter import ttk, messagebox
from config import save_config
from tts_engine import (
    GOOGLE_FEMALE_VOICES, GOOGLE_MALE_VOICES,
    ELEVEN_FEMALE_VOICES, ELEVEN_MALE_VOICES,
    EDGE_FEMALE_VOICES, EDGE_MALE_VOICES,
    PIPER_FEMALE_VOICES, PIPER_MALE_VOICES,
    GTTS_VOICES,
    KOKORO_FEMALE_VOICES, KOKORO_MALE_VOICES
)

class CharacterVoiceModal:
    """
    Dubbing / Voice Cast management window.
    Supports Edge-TTS (Emel/Ahmet), Piper TTS (Offline Fahrettin/DFKI),
    Kokoro TTS (Offline Ultra AI Global), Google Translate TTS (Web),
    Google Cloud TTS (Chirp 3 HD & Wavenet), and ElevenLabs voices.
    """
    PROVIDER_TITLES = {
        "edge_tts": "Microsoft Edge-TTS (Ücretsiz)",
        "piper": "Piper TTS (Yerel / 100% Offline)",
        "kokoro": "Kokoro TTS (Yerel / Ultra AI Global)",
        "gtts": "Google Translate TTS (Ücretsiz Web)",
        "google_chirp": "Google Cloud TTS (Chirp 3 HD & Wavenet)",
        "elevenlabs": "ElevenLabs (Ultra AI)"
    }

    PROVIDER_VOICES = {
        "edge_tts": EDGE_FEMALE_VOICES + EDGE_MALE_VOICES,
        "piper": PIPER_FEMALE_VOICES + PIPER_MALE_VOICES,
        "kokoro": KOKORO_FEMALE_VOICES + KOKORO_MALE_VOICES,
        "gtts": GTTS_VOICES,
        "google_chirp": GOOGLE_FEMALE_VOICES + GOOGLE_MALE_VOICES,
        "elevenlabs": ELEVEN_FEMALE_VOICES + ELEVEN_MALE_VOICES
    }

    def __init__(self, master, config, tts_engine, on_update_callback=None):
        self.master = master
        self.config = config
        self.tts = tts_engine
        self.on_update = on_update_callback
        self.window = None

    def get_current_provider(self):
        return getattr(self.tts, "provider", self.config.get("tts_provider", "edge_tts"))

    def get_voice_list(self):
        prov = self.get_current_provider()
        return self.PROVIDER_VOICES.get(prov, self.PROVIDER_VOICES["edge_tts"])

    def voice_id_to_label(self, voice_id, char_name=None):
        if not voice_id:
            return self.get_voice_list()[0][0]
        # Direct match in any provider
        for prov_list in self.PROVIDER_VOICES.values():
            for lbl, vid in prov_list:
                if vid == voice_id:
                    return lbl
        # If legacy gtts_tr or unassigned, check character name for gender
        if voice_id == "gtts_tr" and char_name:
            c_low = char_name.lower().strip()
            if hasattr(self.tts, "COMMON_MALE_NAMES") and any(m in c_low.split() or m == c_low for m in self.tts.COMMON_MALE_NAMES):
                v_list = self.get_voice_list()
                for lbl, vid in v_list:
                    if "male" in vid.lower() or "fahrettin" in vid.lower() or "ahmet" in vid.lower():
                        return lbl
        # Fallback gender guess
        v_low = str(voice_id).lower()
        if any(m in v_low for m in ("ahmet", "fenrir", "puck", "wavenet-b", "pninz", "adam", "antoni", "josh", "fahrettin", "gtts_male", "_male", "am_", "bm_", "kokoro_am", "kokoro_bm")):
            return self.get_voice_list()[1][0] if len(self.get_voice_list()) > 1 else self.get_voice_list()[0][0]
        return self.get_voice_list()[0][0]

    def label_to_voice_id(self, label):
        for prov_list in self.PROVIDER_VOICES.values():
            for lbl, vid in prov_list:
                if lbl == label:
                    return vid
        return self.get_voice_list()[0][1]

    def get_theme(self):
        try:
            from ui_widgets import get_theme_dict
            theme_name = self.config.get("theme", "dark")
            accent_key = self.config.get("accent_color", "emerald")
            return get_theme_dict(theme_name, accent_key)
        except Exception:
            return {
                "bg_win": "#0f1117", "bg_card": "#161b22", "bg_card_sub": "#21262d",
                "bg_input": "#0d1117", "border": "#30363d", "text_primary": "#f0f6fc",
                "text_secondary": "#8b949e", "accent": "#10b981", "accent_fg": "#ffffff",
                "btn_sec_bg": "#21262d", "btn_sec_fg": "#c9d1d9", "danger": "#ef4444"
            }

    def show(self):
        if self.window and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            return

        t = self.get_theme()
        self.current_theme = t

        self.window = tk.Toplevel(self.master)
        self.window.title("🎭 Karakter Seslendirme Masası (Dublaj)")
        self.window.geometry("680x620")
        self.window.configure(bg=t["bg_win"])
        self.window.attributes("-topmost", True)
        self.window.grab_set()

        # Header
        header = tk.Frame(self.window, bg=t["bg_card"], height=52, bd=1, relief=tk.SOLID)
        header.pack(fill=tk.X, side=tk.TOP)

        tk.Label(
            header, text="🎭 Karakter Seslendiricileri (Dublaj)",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 12, "bold")
        ).pack(side=tk.LEFT, padx=14, pady=10)

        prov = self.get_current_provider()
        prov_label = self.PROVIDER_TITLES.get(prov, prov)
        tk.Label(
            header, text=f"Motor: {prov_label}",
            bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 8, "italic")
        ).pack(side=tk.RIGHT, padx=14, pady=10)

        # Main Switch Frame
        switch_frame = tk.Frame(self.window, bg=t["bg_win"])
        switch_frame.pack(fill=tk.X, padx=14, pady=(8, 4))

        self.char_mode_var = tk.BooleanVar(value=self.config.get("tts_character_mode", True))
        chk_mode = tk.Checkbutton(
            switch_frame, text="Karakter Bazlı Çoklu Seslendirmeyi Aktif Et",
            variable=self.char_mode_var,
            bg=t["bg_win"], fg=t["text_primary"], selectcolor=t["bg_input"],
            activebackground=t["bg_win"], activeforeground=t["accent"],
            font=("Segoe UI", 10, "bold")
        )
        chk_mode.pack(anchor=tk.W)

        # 0. GAME PROFILE SELECTOR BAR
        prof_frame = tk.Frame(self.window, bg=t["bg_card"], bd=1, relief=tk.SOLID)
        prof_frame.pack(fill=tk.X, padx=14, pady=(2, 6), ipady=3)

        tk.Label(
            prof_frame, text="🎮 Oyun Dublaj Profili:",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 9, "bold")
        ).pack(side=tk.LEFT, padx=(10, 6), pady=4)

        profs = list(self.config.get("game_profiles", {}).keys())
        if not profs:
            profs = ["A Ren'Py Game", "Genel Profil"]

        cur_prof = self.config.get("active_profile", profs[0])
        self.prof_var = tk.StringVar(value=cur_prof)
        self.cb_profile = ttk.Combobox(
            prof_frame, textvariable=self.prof_var,
            values=profs, state="readonly", width=24
        )
        self.cb_profile.pack(side=tk.LEFT, padx=4)
        self.cb_profile.bind("<<ComboboxSelected>>", self._on_profile_switched)

        btn_new_prof = tk.Button(
            prof_frame, text="➕ Yeni Oyun",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], bd=0, padx=8, pady=3,
            font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._create_new_profile_dialog
        )
        btn_new_prof.pack(side=tk.LEFT, padx=4)

        btn_del_prof = tk.Button(
            prof_frame, text="🗑️ Sil",
            bg=t["btn_sec_bg"], fg=t["danger"], bd=0, padx=6, pady=3,
            font=("Segoe UI", 8), cursor="hand2",
            command=self._delete_current_profile
        )
        btn_del_prof.pack(side=tk.LEFT, padx=4)

        # 1. DEFAULT VOICE SELECTOR
        def_frame = tk.LabelFrame(
            self.window, text=" 🗣️ Varsayılan Ses (İsimsiz / Genel Cümleler İçin) ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 9, "bold"),
            bd=1, relief=tk.SOLID
        )
        def_frame.pack(fill=tk.X, padx=14, pady=(4, 6), ipady=4)

        def_inner = tk.Frame(def_frame, bg=t["bg_card"])
        def_inner.pack(fill=tk.X, padx=10, pady=2)

        tk.Label(
            def_inner, text="Karakter adı yoksa ses:",
            bg=t["bg_card"], fg=t["text_primary"], font=("Segoe UI", 9)
        ).pack(side=tk.LEFT)

        voice_options = [lbl for lbl, _ in self.get_voice_list()]
        cur_def = self.config.get("tts_voice", "tr-TR-EmelNeural")
        self.def_voice_var = tk.StringVar(value=self.voice_id_to_label(cur_def))
        self.cb_def_voice = ttk.Combobox(
            def_inner, textvariable=self.def_voice_var,
            values=voice_options,
            state="readonly", width=36
        )
        self.cb_def_voice.pack(side=tk.RIGHT, padx=4)

        # 2. Add New Character Bar
        add_frame = tk.LabelFrame(
            self.window, text=" Yeni Karakter Ekle ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 9, "bold"),
            bd=1, relief=tk.SOLID
        )
        add_frame.pack(fill=tk.X, padx=14, pady=(0, 6), ipady=4)

        add_inner = tk.Frame(add_frame, bg=t["bg_card"])
        add_inner.pack(fill=tk.X, padx=8, pady=4)

        tk.Label(add_inner, text="İsim:", bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.entry_name = tk.Entry(
            add_inner, bg=t["bg_input"], fg=t["text_primary"], insertbackground=t["text_primary"],
            font=("Segoe UI", 9), width=14, bd=1, relief=tk.SOLID
        )
        self.entry_name.pack(side=tk.LEFT, padx=6)

        tk.Label(add_inner, text="Ses:", bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.cb_add_voice = ttk.Combobox(
            add_inner, values=voice_options,
            state="readonly", width=34
        )
        self.cb_add_voice.current(0)
        self.cb_add_voice.pack(side=tk.LEFT, padx=6)

        btn_add = tk.Button(
            add_inner, text="+ Ekle",
            bg=t["accent"], fg=t["accent_fg"],
            font=("Segoe UI", 9, "bold"), bd=0, padx=12, pady=3,
            cursor="hand2", command=self._add_character
        )
        btn_add.pack(side=tk.RIGHT)

        # 3. Character List Container (Scrollable)
        list_frame = tk.LabelFrame(
            self.window, text=" Mevcut Karakter Listesi ",
            bg=t["bg_card"], fg=t["accent"], font=("Segoe UI", 9, "bold"),
            bd=1, relief=tk.SOLID
        )
        list_frame.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 8))

        # Canvas for scrollable list
        self.canvas = tk.Canvas(list_frame, bg=t["bg_card"], highlightthickness=0)
        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=self.canvas.yview)
        self.scroll_content = tk.Frame(self.canvas, bg=t["bg_card"])

        self.scroll_content.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas.create_window((0, 0), window=self.scroll_content, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_wheel(event):
            if self.canvas and self.canvas.winfo_exists():
                delta = -1 if event.delta > 0 else 1
                self.canvas.yview_scroll(delta * 3, "units")

        self.window.bind("<MouseWheel>", _on_wheel)

        self.row_widgets = {}
        self._populate_list()

        # Bottom Buttons
        bottom_bar = tk.Frame(self.window, bg=t["bg_card"], height=48, bd=1, relief=tk.SOLID)
        bottom_bar.pack(fill=tk.X, side=tk.BOTTOM, ipady=4)

        btn_save = tk.Button(
            bottom_bar, text="✓ Değişiklikleri Kaydet",
            bg=t["accent"], fg=t["accent_fg"], font=("Segoe UI", 9, "bold"),
            bd=0, padx=16, pady=6, cursor="hand2",
            command=self._save_and_close
        )
        btn_save.pack(side=tk.RIGHT, padx=14)

        btn_cancel = tk.Button(
            bottom_bar, text="Kapat",
            bg=t["btn_sec_bg"], fg=t["btn_sec_fg"], font=("Segoe UI", 9),
            bd=0, padx=12, pady=6, cursor="hand2",
            command=self.window.destroy
        )
        btn_cancel.pack(side=tk.RIGHT, padx=6)

    def _populate_list(self):
        for widget in self.scroll_content.winfo_children():
            widget.destroy()
        self.row_widgets.clear()

        t = getattr(self, "current_theme", self.get_theme())

        char_map = self.config.get("character_voices", {})
        if not char_map:
            tk.Label(
                self.scroll_content, text="Henüz karakter eklenmedi.",
                bg=t["bg_card"], fg=t["text_secondary"], font=("Segoe UI", 9, "italic")
            ).pack(pady=16)
            return

        voice_options = [lbl for lbl, _ in self.get_voice_list()]

        for name, voice in sorted(char_map.items()):
            row = tk.Frame(self.scroll_content, bg=t["bg_card_sub"], bd=1, relief=tk.SOLID)
            row.pack(fill=tk.X, expand=True, padx=6, pady=3, ipady=3)

            lbl_name = tk.Label(
                row, text=name.capitalize(),
                bg=t["bg_card_sub"], fg=t["text_primary"], font=("Segoe UI", 9, "bold"),
                width=16, anchor=tk.W
            )
            lbl_name.pack(side=tk.LEFT, padx=8)

            voice_var = tk.StringVar(value=self.voice_id_to_label(voice, char_name=name))
            cb = ttk.Combobox(
                row, textvariable=voice_var,
                values=voice_options,
                state="readonly", width=36
            )
            cb.pack(side=tk.LEFT, padx=8)

            btn_del = tk.Button(
                row, text="Sil ✕",
                bg=t["btn_sec_bg"], fg=t["danger"],
                font=("Segoe UI", 8, "bold"),
                bd=0, padx=8, pady=2, cursor="hand2",
                command=lambda n=name: self._remove_character(n)
            )
            btn_del.pack(side=tk.RIGHT, padx=8)

            self.row_widgets[name] = voice_var

    def _on_profile_switched(self, event=None):
        chosen = self.prof_var.get()
        if not chosen or chosen not in self.config.get("game_profiles", {}):
            return
        self.config["active_profile"] = chosen
        prof_data = self.config["game_profiles"][chosen]
        self.config["character_voices"] = prof_data.get("character_voices", {}).copy()
        self.tts.set_character_voices(self.config["character_voices"])
        save_config(self.config)
        self._populate_list()
        if self.on_update:
            self.on_update()

    def _create_new_profile_dialog(self):
        from tkinter import simpledialog
        name = simpledialog.askstring("Yeni Oyun Profili", "Yeni Oyun Adını Girin:\n(Örn: Being a DIK, Witcher 3, Cyberpunk)", parent=self.window)
        if name and name.strip():
            clean_name = name.strip()
            if "game_profiles" not in self.config:
                self.config["game_profiles"] = {}
            if clean_name not in self.config["game_profiles"]:
                self.config["game_profiles"][clean_name] = {
                    "title": clean_name,
                    "region": self.config.get("region"),
                    "character_voices": {}
                }
            self.config["active_profile"] = clean_name
            self.config["character_voices"] = {}
            self.tts.set_character_voices({})
            save_config(self.config)
            profs = list(self.config["game_profiles"].keys())
            self.cb_profile.config(values=profs)
            self.prof_var.set(clean_name)
            self._populate_list()
            if self.on_update:
                self.on_update()

    def _delete_current_profile(self):
        cur = self.prof_var.get()
        profs = self.config.get("game_profiles", {})
        if len(profs) <= 1:
            messagebox.showwarning("Silinemez", "En az bir profil bulunmalıdır.")
            return
        if messagebox.askyesno("Profili Sil", f"'{cur}' oyun profilini ve kayıtlı karakterlerini silmek istediğinize emin misiniz?"):
            del profs[cur]
            next_prof = list(profs.keys())[0]
            self.config["active_profile"] = next_prof
            self.config["character_voices"] = profs[next_prof].get("character_voices", {}).copy()
            self.tts.set_character_voices(self.config["character_voices"])
            save_config(self.config)
            self.cb_profile.config(values=list(profs.keys()))
            self.prof_var.set(next_prof)
            self._populate_list()
            if self.on_update:
                self.on_update()

    def _add_character(self):
        name = self.entry_name.get().strip().lower()
        if not name:
            messagebox.showwarning("Geçersiz İsim", "Lütfen bir karakter ismi girin.")
            return

        selected_label = self.cb_add_voice.get()
        voice_id = self.label_to_voice_id(selected_label)

        if "character_voices" not in self.config:
            self.config["character_voices"] = {}

        self.config["character_voices"][name] = voice_id

        # Also store into active game profile
        act_prof = self.config.get("active_profile", "Genel Profil")
        if "game_profiles" in self.config and act_prof in self.config["game_profiles"]:
            if "character_voices" not in self.config["game_profiles"][act_prof]:
                self.config["game_profiles"][act_prof]["character_voices"] = {}
            self.config["game_profiles"][act_prof]["character_voices"][name] = voice_id

        self.entry_name.delete(0, tk.END)
        self._populate_list()

    def _remove_character(self, name):
        if "character_voices" in self.config and name in self.config["character_voices"]:
            del self.config["character_voices"][name]

        act_prof = self.config.get("active_profile", "Genel Profil")
        if "game_profiles" in self.config and act_prof in self.config["game_profiles"]:
            if name in self.config["game_profiles"][act_prof].get("character_voices", {}):
                del self.config["game_profiles"][act_prof]["character_voices"][name]

        self._populate_list()

    def _save_and_close(self):
        # 1. Update Default Voice
        def_label = self.def_voice_var.get()
        def_voice_id = self.label_to_voice_id(def_label)
        self.config["tts_voice"] = def_voice_id
        self.tts.set_default_voice(def_voice_id)

        # 2. Update character voices from UI rows
        updated_map = {}
        for name, var in self.row_widgets.items():
            label = var.get()
            voice_id = self.label_to_voice_id(label)
            updated_map[name] = voice_id

        self.config["character_voices"] = updated_map
        self.config["tts_character_mode"] = self.char_mode_var.get()

        # 3. Save into current active game profile
        act_prof = self.config.get("active_profile", "Genel Profil")
        if "game_profiles" not in self.config:
            self.config["game_profiles"] = {}
        if act_prof not in self.config["game_profiles"]:
            self.config["game_profiles"][act_prof] = {"title": act_prof, "character_voices": {}}
        self.config["game_profiles"][act_prof]["character_voices"] = updated_map.copy()

        save_config(self.config)

        self.tts.set_character_mode(self.config["tts_character_mode"])
        self.tts.set_character_voices(updated_map)

        if self.on_update:
            self.on_update()

        self.window.destroy()

