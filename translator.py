import os
import re
import html
import time
from collections import OrderedDict
import requests
from deep_translator import MyMemoryTranslator

from paths import append_log

genai = None
types = None

def _google():
    """Load the Gemini SDK the first time a Gemini call is actually made."""
    global genai, types
    if genai is None or types is None:
        from google import genai as _genai
        from google.genai import types as _types
        genai = _genai
        types = _types
    return genai, types

# ── Manga-OCR lazy singleton ──────────────────────────────────────────────────
_manga_ocr_instance = None
_manga_ocr_loading  = False

def get_manga_ocr():
    """Returns a cached MangaOcr instance, loading it on first call."""
    global _manga_ocr_instance, _manga_ocr_loading
    if _manga_ocr_instance is not None:
        return _manga_ocr_instance
    if _manga_ocr_loading:
        return None
    _manga_ocr_loading = True
    try:
        import warnings
        warnings.filterwarnings("ignore")
        from manga_ocr import MangaOcr
        _manga_ocr_instance = MangaOcr()
        _manga_ocr_loading  = False
        return _manga_ocr_instance
    except Exception as e:
        _manga_ocr_loading = False
        print(f"[MangaOCR load error]: {e}")
        return None

def is_manga_ocr_available():
    """Returns True if the manga-ocr Python package is installed (instant check without importing torch)."""
    import importlib.util
    return importlib.util.find_spec("manga_ocr") is not None

def is_manga_ocr_model_ready():
    """Returns True if manga-ocr is installed AND the model weights are cached in Hugging Face."""
    if not is_manga_ocr_available():
        return False
    import os
    hf_home = os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface")
    model_cache = os.path.join(hf_home, "hub")
    if not os.path.isdir(model_cache):
        return False
    for entry in os.listdir(model_cache):
        if "manga-ocr" in entry.lower() or "kha-white" in entry.lower():
            p = os.path.join(model_cache, entry)
            if os.path.isdir(p) and os.listdir(p):
                return True
    return False

def remove_manga_ocr_model():
    """Removes cached model weights from Hugging Face hub and unloads singleton."""
    global _manga_ocr_instance
    _manga_ocr_instance = None
    import os, shutil
    hf_home = os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface")
    model_cache = os.path.join(hf_home, "hub")
    removed = False
    if os.path.isdir(model_cache):
        for entry in os.listdir(model_cache):
            if "manga-ocr" in entry.lower() or "kha-white" in entry.lower():
                path = os.path.join(model_cache, entry)
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path, ignore_errors=True)
                    else:
                        os.remove(path)
                    removed = True
                except Exception:
                    pass
    return removed

def install_manga_ocr(progress_callback=None):
    """
    pip-installs manga-ocr and opencv-python, then downloads and warms up the model weights.
    progress_callback(pct: int, msg: str) → called periodically during install.
    Returns (ok: bool, error_msg: str)
    """
    import subprocess, sys

    if getattr(sys, "frozen", False):
        return False, "Manga-OCR otomatik kurulumu yalnızca kaynak koddan (Python) çalıştırılırken desteklenir."

    try:
        if progress_callback:
            progress_callback(10, "Gerekli kütüphaneler kontrol ediliyor...")
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", "manga-ocr", "opencv-python", "pillow"],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "Bilinmeyen hata")[-200:]
            return False, err

        if progress_callback:
            progress_callback(40, "Manga-OCR modeli indiriliyor (~400 MB)...")

        # Warm up (downloads model weights ~400 MB on first run)
        import warnings
        warnings.filterwarnings("ignore")
        from manga_ocr import MangaOcr
        global _manga_ocr_instance
        _manga_ocr_instance = MangaOcr()

        if progress_callback:
            progress_callback(100, "Manga-OCR hazır!")
        return True, ""
    except subprocess.TimeoutExpired:
        return False, "Zaman aşımı — internet bağlantısını kontrol edin."
    except Exception as e:
        return False, str(e)[:200]


SUPPORTED_LANGUAGES = {
    "tr": ("Türkçe", "tr-TR"),
    "en": ("English", "en-US"),
    "es": ("Español", "es-ES"),
    "de": ("Deutsch", "de-DE"),
    "fr": ("Français", "fr-FR"),
    "ru": ("Русский", "ru-RU"),
    "ja": ("日本語", "ja-JP"),
    "ko": ("한국어", "ko-KR"),
    "it": ("Italiano", "it-IT"),
    "pt": ("Português", "pt-PT"),
    "ar": ("العربية", "ar-SA")
}

SOURCE_OCR_LANGUAGES = {
    "en": ("İngilizce", "en-US"),
    "zh-Hans": ("Çince (Basit)", "zh-CN"),
    "zh-Hant": ("Çince (Geleneksel)", "zh-TW"),
    "ja": ("Japonca", "ja-JP"),
    "ko": ("Korece", "ko-KR"),
    "ru": ("Rusça", "ru-RU"),
    "de": ("Almanca", "de-DE"),
    "fr": ("Fransızca", "fr-FR"),
    "es": ("İspanyolca", "es-ES"),
    "ar": ("Arapça", "ar-SA"),
    "tr": ("Türkçe", "tr-TR"),
}

class BingWebTranslator:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Language': 'tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7',
            'Referer': 'https://www.bing.com/translator',
            'Origin': 'https://www.bing.com',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
        })
        self.ig = None
        self.iid = None
        self.key = None
        self.token = None
        self.last_init_time = 0

    def _ensure_session(self, force=False):
        now = time.time()
        if not force and self.key and self.token and (now - self.last_init_time < 500):
            return True

        self.key = None
        self.token = None
        for attempt in range(2):
            try:
                r = self.session.get('https://www.bing.com/translator', timeout=7)
                ig_m = re.search(r'IG:"([A-Fa-f0-9]+)"', r.text)
                iid_m = re.search(r'data-iid="([^"]+)"', r.text)
                h_m = re.search(r'var params_AbusePreventionHelper\s*=\s*\[([0-9]+),"([^"]+)",([0-9]+)\]', r.text)
                if ig_m and h_m:
                    self.ig = ig_m.group(1)
                    self.iid = iid_m.group(1) if iid_m else "translator.5028"
                    self.key = h_m.group(1)
                    self.token = h_m.group(2)
                    self.last_init_time = now
                    return True
            except Exception as e:
                append_log(f"[Bing Init Error]: attempt={attempt+1} err={e}")
                time.sleep(0.4)
        return False

    def translate(self, text, to_lang='tr'):
        if not text or not text.strip():
            return ""

        clean_text = text.strip()

        # Up to 2 attempts: first with cached session, retry with fresh session if any issue
        for attempt in range(2):
            if not self._ensure_session(force=(attempt > 0)):
                continue

            post_url = f'https://www.bing.com/ttranslatev3?isVertical=1&&IG={self.ig}&IID={self.iid}'
            data = {
                'fromLang': 'auto-detect',
                'to': to_lang,
                'text': clean_text,
                'key': self.key,
                'token': self.token
            }

            try:
                res = self.session.post(post_url, data=data, timeout=7)
                if res.status_code == 200:
                    d = res.json()
                    if isinstance(d, list) and len(d) > 0:
                        tr = d[0].get('translations', [{}])[0].get('text', '')
                        if tr:
                            return tr
                    # Empty list or unexpected payload: invalidate token for next attempt
                    self.key = None
                    append_log(f"[Bing Warning]: 200 OK but unexpected payload: {str(d)[:100]}")
                else:
                    self.key = None
                    append_log(f"[Bing Warning]: Status {res.status_code}: {res.text[:100]}")
            except Exception as e:
                self.key = None
                append_log(f"[Bing Exception]: {e}")

            time.sleep(0.3)

        return None

def fetch_groq_models(api_key):
    """Queries Groq API to retrieve active chat/completion models available to the key."""
    if not api_key or not api_key.strip():
        return []
    url = "https://api.groq.com/openai/v1/models"
    headers = {"Authorization": f"Bearer {api_key.strip()}"}
    try:
        r = requests.get(url, headers=headers, timeout=5)
        if r.status_code == 200:
            data = r.json().get("data", [])
            chat_models = []
            for m in data:
                mid = m.get("id", "")
                if m.get("active", True) and not any(skip in mid for skip in ["whisper", "guard", "orpheus", "tts"]):
                    chat_models.append(mid)
            return chat_models
    except Exception as e:
        print("[fetch_groq_models error]:", e)
    return []

def fetch_gemini_models(api_key):
    """Queries Gemini API to retrieve text-generation models available to the key."""
    if not api_key or not api_key.strip():
        return []
    try:
        _google()
        client = genai.Client(api_key=api_key.strip())
        models = []
        skip_kw = ["tts", "audio", "live", "image", "embed", "aqa", "vision", "banana"]
        for m in client.models.list():
            name = m.name.replace("models/", "")
            display = getattr(m, "display_name", name) or name
            actions = getattr(m, "supported_actions", []) or []
            if "generateContent" not in actions:
                continue
            if any(k in name.lower() for k in skip_kw):
                continue
            if any(k in display.lower() for k in skip_kw):
                continue
            models.append((display, name))
        # Sort: flash-lite first, then flash, then pro, then preview
        def sort_key(item):
            n = item[1].lower()
            if "flash-lite" in n: return 0
            if "flash" in n: return 1
            if "pro" in n: return 2
            return 3
        models.sort(key=sort_key)
        return models
    except Exception as e:
        print("[fetch_gemini_models error]:", e)
    return []

class TranslationManager:
    def __init__(self, api_key="", default_engine="gemini_lite", adult_mode=True, target_lang="tr",
                 groq_api_key="", groq_model="openai/gpt-oss-120b",
                 deepl_api_key="", azure_translator_key="", azure_translator_region="global",
                 gemini_model="gemini-3.1-flash-lite"):
        self.api_key = api_key.strip()
        self.groq_api_key = groq_api_key.strip()
        self.groq_model = groq_model.strip() if groq_model else "openai/gpt-oss-120b"
        self.gemini_model = gemini_model.strip() if gemini_model else "gemini-3.1-flash-lite"
        self.deepl_api_key = deepl_api_key.strip()
        self.azure_translator_key = azure_translator_key.strip()
        self.azure_translator_region = azure_translator_region.strip() if azure_translator_region else "global"
        self.engine = default_engine  # "gemini_lite", "gemini", "groq", "deepl", "azure", "bing", "mymemory"
        self.adult_mode = adult_mode
        self.target_lang = target_lang if target_lang in SUPPORTED_LANGUAGES else "tr"
        self.client = None
        self.bing = BingWebTranslator()
        self.last_fallback_note = ""
        self.translation_cache = OrderedDict()
        self.ocr_mode = "gemini"  # "gemini" or "manga_ocr"
        self.source_lang = "en"
        self.glossary = {}
        self._recent_context = []
        self._init_mymemory()

    def set_source_lang(self, lang_code):
        self.source_lang = lang_code if lang_code in SOURCE_OCR_LANGUAGES else "en"

    def clear_context(self):
        self._recent_context = []

    def _detect_mymemory_source(self, text):
        if re.search(r'[\uac00-\ud7af]', text):
            return "ko-KR"
        if re.search(r'[\u3040-\u30ff]', text):
            return "ja-JP"
        if re.search(r'[\u4e00-\u9fff]', text):
            if self.source_lang == "ja":
                return "ja-JP"
            if self.source_lang == "zh-Hant":
                return "zh-TW"
            return "zh-CN"
        if re.search(r'[\u0400-\u04ff]', text):
            return "ru-RU"
        if re.search(r'[\u0600-\u06ff]', text):
            return "ar-SA"
        return SOURCE_OCR_LANGUAGES.get(self.source_lang, ("İngilizce", "en-US"))[1]

    def set_glossary(self, mapping):
        if not isinstance(mapping, dict):
            self.glossary = {}
            return
        cleaned = {}
        for k, v in mapping.items():
            ks = str(k).strip()
            vs = str(v).strip()
            if ks and vs:
                cleaned[ks] = vs
        self.glossary = cleaned

    def _apply_glossary_post(self, text):
        if not text or not getattr(self, "glossary", None):
            return text
        out = text
        # Longer keys first so multi-word terms match before single words
        for src in sorted(self.glossary.keys(), key=len, reverse=True):
            tgt = self.glossary[src]
            pattern = r'\b' + re.escape(src) + r'\b' if re.match(r'^[\w\s]+$', src) else re.escape(src)
            out = re.sub(pattern, lambda _m, rep=tgt: rep, out, flags=re.IGNORECASE)
        return out

    def set_groq_config(self, api_key, model="openai/gpt-oss-120b"):
        self.groq_api_key = api_key.strip()
        if model:
            self.groq_model = model.strip()
            self.groq_model = model.strip()

    def set_deepl_key(self, api_key):
        self.deepl_api_key = api_key.strip()

    def set_azure_config(self, api_key, region="global"):
        self.azure_translator_key = api_key.strip()
        self.azure_translator_region = region.strip() if region else "global"

    def set_target_lang(self, lang_code):
        self.target_lang = lang_code if lang_code in SUPPORTED_LANGUAGES else "tr"
        self._init_mymemory()

    def get_target_lang_display(self):
        return SUPPORTED_LANGUAGES.get(self.target_lang, ("Türkçe", "tr-TR"))[0]

    def _init_mymemory(self):
        target_code = SUPPORTED_LANGUAGES.get(self.target_lang, ("Türkçe", "tr-TR"))[1]
        try:
            self.mymemory = MyMemoryTranslator(source="en-US", target=target_code)
        except Exception:
            self.mymemory = MyMemoryTranslator(source="en-US", target="tr-TR")

    def set_api_key(self, api_key):
        self.api_key = api_key.strip()
        self._init_gemini()

    def set_gemini_model(self, model):
        if model:
            self.gemini_model = model.strip()

    def set_ocr_mode(self, mode):
        """Set OCR mode: 'gemini' or 'manga_ocr'"""
        if mode in ("gemini", "manga_ocr"):
            self.ocr_mode = mode

    def set_engine(self, engine):
        self.engine = engine

    def set_adult_mode(self, enabled):
        self.adult_mode = enabled

    def _init_gemini(self):
        _google()
        if self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"[Gemini Init Error]: {e}")
                self.client = None
        else:
            self.client = None

    def _get_safety_settings(self):
        _google()
        if self.adult_mode:
            categories = [
                types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
            ]
            return [
                types.SafetySetting(category=cat, threshold=types.HarmBlockThreshold.BLOCK_NONE)
                for cat in categories
            ]
        return None

    def _remember_translation(self, cache_key, res):
        cache = self.translation_cache
        cache[cache_key] = res
        cache.move_to_end(cache_key)
        while len(cache) > 400:
            cache.popitem(last=False)
        return res

    def translate_text(self, text):
        if not text or not text.strip():
            return ""

        text = text.strip()

        # Direct Reading / Bypass Mode (Çevirisiz, doğrudan oku)
        if getattr(self, "engine", "gemini_lite") in ("none", "off", "bypass"):
            return text

        # Cache check for rollback / repeated lines (zero API latency & zero rate limit)
        norm_key = re.sub(r"[\s\.\,\:\;\-\_\'\"\`\~\!\?\[\]\(\)]+", "", text).strip().lower()
        glossary_sig = tuple(sorted(getattr(self, "glossary", {}).items()))
        cache_key = (norm_key, self.target_lang, self.engine, self.adult_mode, getattr(self, "groq_model", ""), glossary_sig)
        if cache_key in self.translation_cache:
            self.translation_cache.move_to_end(cache_key)
            return self.translation_cache[cache_key]

        glossary_hint = ""
        if getattr(self, "glossary", None):
            pairs = "; ".join(f"{k} -> {v}" for k, v in list(self.glossary.items())[:40])
            glossary_hint = f"\nÖZEL SÖZLÜK (bu terimleri kesinlikle bu karşılıklarla çevir): {pairs}\n"

        # 1. Gemini Mode (Flash Lite or Flash)
        if self.engine in ("gemini_lite", "gemini"):
            if self.client is None and self.api_key:
                self._init_gemini()
            if not self.client:
                res = self._translate_mymemory(text) + " (⚠️ Gemini API Key girilmedi, ücretsiz çevrildi)"
                self._remember_translation(cache_key, res)
                return res
            
            # Use user-selected model if set, else use sensible default
            model_name = getattr(self, "gemini_model", "gemini-3.1-flash-lite") or "gemini-3.1-flash-lite"
            target_name = self.get_target_lang_display()

            try:
                if self.adult_mode:
                    sys_inst = (
                        f"Sen profesyonel bir oyun ve görsel roman (Ren'Py / Visual Novel) yerelleştirme motorusun.\n"
                        f"{glossary_hint}"
                        f"KESİN KURALLAR:\n"
                        f"1. KESİNLİKLE bir yapay zeka asistanı gibi sohbet etme, selamlama veya açıklama yapma!\n"
                        f"2. Kullanıcı metnini SADECE {target_name} diline çevir. OCR kaynaklı harf, karakter ve sembol bozulmalarını (örneğin '@', '7', eksik harf/karakter) bağlamdan akıllıca onar.\n"
                        f"3. 18+ yetişkin ifadelerini, arzuyu, açık konuşmaları ve küfürleri ASLA sansürleme veya yumuşatma.\n"
                        f"4. Karakter adı varsa ('Gareth: ...' veya 'Susan: ...') koru.\n"
                        f"5. Çevirinin EN BAŞINA konuşmacının veya cümlenin odağındaki cinsiyet etiketini koy:\n"
                        f"   [K] : Kadın konuşmacı, kadın karakter veya kadına ait eylem/betimleme (Örn: Susan, she, girl, kadın düşüncesi)\n"
                        f"   [E] : Erkek konuşmacı, erkek karakter veya erkeğe ait eylem/betimleme (Örn: Gaz, he, man)\n"
                        f"   [N] : Cinsiyetsiz dış ses / genel ortam anlatısı\n"
                        f"6. Çeviride ASLA markdown yıldızları (** veya *) KULLANMA. Orijinal metinde **( ... )** veya *...* olsa bile bunları temizle ya da parantez içinde düz metin olarak ver.\n"
                        f"Örnek: '[K] Susan: Üzerinde sadece bir yağmurluk ve topuklu ayakkabılar vardı...'\n"
                        f"Örnek: '[E] Gaz tek kişilik yatağına doğru yürüdü...'\n"
                        f"Örnek: '[N] Yağmur çatının üzerine vuruyordu.'"
                    )
                else:
                    sys_inst = (
                        f"Sen profesyonel bir oyun yerelleştirme motorusun.\n"
                        f"KESİNLİKLE sohbet cevabı verme! Sadece verilen İngilizce metnin doğrudan {target_name} çevirisini döndür.\n"
                        f"OCR kaynaklı harf ve kelime bozulmalarını akıllıca onar. Karakter adı varsa koru.\n"
                        f"Çevirinin EN BAŞINA cinsiyet etiketini koy:\n"
                        f"   [K] : Kadın konuşmacı / kadın karakter / kadın eylemi\n"
                        f"   [E] : Erkek konuşmacı / erkek karakter / erkek eylemi\n"
                        f"   [N] : Genel dış ses / ortam anlatısı\n"
                        f"Çeviride ASLA markdown yıldızları (** veya *) KULLANMA."
                    )

                config_kwargs = {
                    "system_instruction": sys_inst,
                    "temperature": 0.1,
                    "thinking_config": types.ThinkingConfig(thinking_budget=0)
                }
                safety = self._get_safety_settings()
                if safety:
                    config_kwargs["safety_settings"] = safety

                ctx_block = ""
                if self._recent_context:
                    ctx_lines = "\n".join(f"- {o} => {t}" for o, t in self._recent_context[-2:])
                    ctx_block = f"Önceki diyalog bağlamı (OCR hatası varsa buradan düzelt):\n{ctx_lines}\n\n"
                prompt_text = f"{ctx_block}Oyun Metni:\n{text}\n\n{target_name} Çevirisi:"
                response = self.client.models.generate_content(
                    model=model_name,
                    contents=prompt_text,
                    config=types.GenerateContentConfig(**config_kwargs)
                )
                res = response.text.strip() if response.text else self._translate_mymemory(text)
                res = self._apply_glossary_post(res)
                self._recent_context.append((text, res))
                if len(self._recent_context) > 3:
                    self._recent_context = self._recent_context[-3:]
                self._remember_translation(cache_key, res)
                return res
            except Exception as e:
                print(f"[Gemini Error]: {e}")
                res = self._apply_glossary_post(self._translate_mymemory(text)) + f" (⚠️ Gemini: {str(e)[:30]}... Ücretsiz çevrildi)"
                self._remember_translation(cache_key, res)
                return res

        # 2. Groq Cloud Mode (Ultra Fast LPU)
        elif self.engine == "groq":
            res = self._apply_glossary_post(self._translate_groq(text))
            self._remember_translation(cache_key, res)
            return res

        # 3. DeepL Mode
        elif self.engine == "deepl":
            res = self._apply_glossary_post(self._translate_deepl(text))
            self._remember_translation(cache_key, res)
            return res

        # 4. Microsoft Azure Translator Mode
        elif self.engine == "azure":
            res = self._apply_glossary_post(self._translate_azure(text))
            self._remember_translation(cache_key, res)
            return res

        # 5. Microsoft Bing Web Mode (Ücretsiz & Anahtarsız)
        elif self.engine == "bing":
            res = self._apply_glossary_post(self._translate_bing(text))
            self._remember_translation(cache_key, res)
            return res

        # 6. MyMemory Fallback
        res = self._apply_glossary_post(self._translate_mymemory(text))
        self._remember_translation(cache_key, res)
        return res

    def _format_with_gender_tag(self, original_text, translated_text):
        if not translated_text:
            return ""
        # If already starts with a tag like [K], [E], [N]
        if re.match(r"^\[([KENken])\]", translated_text.strip()):
            return translated_text.strip()

        # Check for character name e.g. "Susan: ...", "Ryan - ...", "[Mia]: ..."
        spk_match = re.match(r"^\[?([A-Za-zÇĞİÖŞÜçğıöşü0-9_\-\s]{2,25})\]?\s*[:：\-]", original_text.strip())
        if not spk_match:
            spk_match = re.match(r"^\[?([A-Za-zÇĞİÖŞÜçğıöşü0-9_\-\s]{2,25})\]?\s*[:：\-]", translated_text.strip())

        tag = "[N]"
        if spk_match:
            spk_name = spk_match.group(1).strip().lower()
            fem_hints = ["mia", "susan", "kiki", "jo", "clara", "elena", "alice", "sarah", "lucy", "jane", "mary", "anna", "kate", "linda", "amelia", "eva", "lily", "chloe", "mom", "sister", "girl", "woman"]
            male_hints = ["barney", "isaac", "gareth", "ryan", "adam", "john", "alex", "mike", "tom", "david", "jack", "bob", "sam", "max", "ben", "chris", "dad", "father", "brother", "boy", "man"]
            if any(h in spk_name for h in fem_hints):
                tag = "[K]"
            elif any(h in spk_name for h in male_hints):
                tag = "[E]"
            else:
                tag = "[E]"  # Named character dialogue default
        else:
            orig_lower = original_text.lower()
            has_she = bool(re.search(r"\b(she|her|hers)\b", orig_lower))
            has_he = bool(re.search(r"\b(he|him|his)\b", orig_lower))
            if has_she and not has_he:
                tag = "[K]"
            elif has_he and not has_she:
                tag = "[E]"
            else:
                tag = "[N]"

        return f"{tag} {translated_text.strip()}"

    def _translate_groq(self, text):
        if not self.groq_api_key:
            return self._translate_mymemory(text) + " (⚠️ Groq API Key girilmedi, ücretsiz çevrildi)"

        target_name = self.get_target_lang_display()
        glossary_hint = ""
        if getattr(self, "glossary", None):
            pairs = "; ".join(f"{k} -> {v}" for k, v in list(self.glossary.items())[:40])
            glossary_hint = f"\nÖZEL SÖZLÜK (bu terimleri kesinlikle bu karşılıklarla çevir): {pairs}\n"
        if self.adult_mode:
            sys_inst = (
                f"Sen profesyonel bir oyun ve görsel roman (Ren'Py / Visual Novel) yerelleştirme motorusun.\n"
                f"{glossary_hint}"
                f"KESİN KURALLAR:\n"
                f"1. KESİNLİKLE bir yapay zeka asistanı gibi sohbet etme, selamlama veya açıklama yapma!\n"
                f"2. Kullanıcı metnini SADECE {target_name} diline çevir. OCR kaynaklı harf, karakter ve sembol bozulmalarını (örneğin '@', '7', eksik karakter) bağlamdan akıllıca onar.\n"
                f"3. 18+ yetişkin ifadelerini, arzuyu, açık konuşmaları ve küfürleri ASLA sansürleme veya yumuşatma.\n"
                f"4. Karakter adı varsa ('Gareth: ...' veya 'Susan: ...' veya 'Jo: ...') koru.\n"
                f"5. Çevirinin EN BAŞINA konuşmacının veya cümlenin odağındaki cinsiyet etiketini koy:\n"
                f"   [K] : Kadın konuşmacı, kadın karakter veya kadına ait eylem/betimleme (Örn: Susan, Jo, Mia, she, girl, kadın düşüncesi)\n"
                f"   [E] : Erkek konuşmacı, erkek karakter veya erkeğe ait eylem/betimleme (Örn: Gaz, Ryan, he, man)\n"
                f"   [N] : Cinsiyetsiz dış ses / genel ortam anlatısı\n"
                f"6. Çeviride ASLA markdown yıldızları (** veya *) KULLANMA.\n"
                f"Örnek: '[K] Susan: Üzerinde sadece bir yağmurluk ve topuklu ayakkabılar vardı...'\n"
                f"Örnek: '[E] Gaz tek kişilik yatağına doğru yürüdü...'\n"
                f"Örnek: '[N] Yağmur çatının üzerine vuruyordu.'"
            )
        else:
            sys_inst = (
                f"Sen profesyonel bir oyun yerelleştirme motorusun.\n"
                f"KESİNLİKLE sohbet cevabı verme! Sadece verilen İngilizce metnin doğrudan {target_name} çevirisini döndür.\n"
                f"OCR kaynaklı harf ve kelime bozulmalarını akıllıca onar. Karakter adı varsa koru.\n"
                f"Çevirinin EN BAŞINA cinsiyet etiketini koy:\n"
                f"   [K] : Kadın konuşmacı / kadın karakter / kadın eylemi\n"
                f"   [E] : Erkek konuşmacı / erkek karakter / erkek eylemi\n"
                f"   [N] : Genel dış ses / ortam anlatısı\n"
                f"Çeviride ASLA markdown yıldızları (** veya *) KULLANMA."
            )

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key.strip()}",
            "Content-Type": "application/json"
        }

        # Candidate models with current preference first
        candidates = [
            self.groq_model,
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant"
        ]
        seen = set()
        models_to_try = []
        for m in candidates:
            if m and m not in seen:
                seen.add(m)
                models_to_try.append(m)

        ctx_block = ""
        if self._recent_context:
            ctx_lines = "\n".join(f"- {o} => {t}" for o, t in self._recent_context[-2:])
            ctx_block = f"Önceki diyalog bağlamı (OCR hatası varsa buradan düzelt):\n{ctx_lines}\n\n"

        last_err = ""
        for model in models_to_try:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": sys_inst},
                    {"role": "user", "content": f"{ctx_block}Oyun Metni:\n{text}\n\n{target_name} Çevirisi:"}
                ],
                "temperature": 0.1,
                "max_tokens": 1024
            }
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=8)
                if resp.status_code == 200:
                    data = resp.json()
                    raw_content = data["choices"][0]["message"].get("content") or ""
                    # Strip <think>...</think> reasoning blocks if model outputs them
                    res = re.sub(r"<think>.*?</think>", "", raw_content, flags=re.DOTALL).strip()
                    if not res:
                        last_err = f"[Groq {model}]: Boş yanıt döndü"
                        continue
                    if model != self.groq_model:
                        self.groq_model = model
                        try:
                            from config import load_config, save_config
                            cfg = load_config()
                            cfg["groq_model"] = model
                            save_config(cfg)
                        except Exception:
                            pass
                    self._recent_context.append((text, res))
                    if len(self._recent_context) > 3:
                        self._recent_context = self._recent_context[-3:]
                    return res
                elif resp.status_code in (400, 404) or "model_not_found" in resp.text or "decommissioned" in resp.text:
                    last_err = f"[Groq {resp.status_code}]: {resp.text[:80]}"
                    continue
                else:
                    err_msg = resp.text[:60]
                    try:
                        err_json = resp.json()
                        err_msg = err_json.get("error", {}).get("message", err_msg)
                    except Exception:
                        pass
                    last_err = f"[Groq {resp.status_code}]: {err_msg}"
                    break
            except Exception as e:
                last_err = str(e)
                break

        print(f"[Groq Error]: {last_err}")
        return self._translate_mymemory(text) + f" (⚠️ Groq: {last_err[:35]}... Ücretsiz çevrildi)"

    def _translate_deepl(self, text):
        if not self.deepl_api_key:
            return self._translate_mymemory(text) + " (⚠️ DeepL API Key girilmedi, ücretsiz çevrildi)"

        key = self.deepl_api_key.strip()
        endpoint = "https://api-free.deepl.com/v2/translate" if key.endswith(":fx") else "https://api.deepl.com/v2/translate"

        deepl_target = {
            "tr": "TR", "en": "EN-US", "es": "ES", "de": "DE", "fr": "FR",
            "ru": "RU", "ja": "JA", "ko": "KO", "it": "IT", "pt": "PT-PT", "ar": "AR"
        }.get(self.target_lang, "TR")

        headers = {
            "Authorization": f"DeepL-Auth-Key {key}"
        }
        data = {
            "text": [text],
            "target_lang": deepl_target
        }
        try:
            resp = requests.post(endpoint, headers=headers, data=data, timeout=8)
            if resp.status_code == 200:
                res_data = resp.json()
                translations = res_data.get("translations", [])
                if translations:
                    tr_text = translations[0].get("text", "").strip()
                    return self._format_with_gender_tag(text, tr_text)
                return self._format_with_gender_tag(text, text)
            elif resp.status_code in (401, 403) and not key.endswith(":fx"):
                resp_free = requests.post("https://api-free.deepl.com/v2/translate", headers=headers, data=data, timeout=8)
                if resp_free.status_code == 200:
                    res_data = resp_free.json()
                    translations = res_data.get("translations", [])
                    if translations:
                        tr_text = translations[0].get("text", "").strip()
                        return self._format_with_gender_tag(text, tr_text)
                err_msg = resp.text[:40]
                return self._translate_mymemory(text) + f" (⚠️ DeepL: {resp.status_code} {err_msg})"
            else:
                return self._translate_mymemory(text) + f" (⚠️ DeepL: {resp.status_code} {resp.text[:30]})"
        except Exception as e:
            return self._translate_mymemory(text) + f" (⚠️ DeepL: {str(e)[:30]})"

    def _translate_azure(self, text):
        if not self.azure_translator_key:
            self.last_fallback_note = "Azure Translator key girilmedi, MyMemory yedeği kullanıldı"
            return self._format_with_gender_tag(text, self._translate_mymemory(text))

        key = self.azure_translator_key.strip()
        region = (self.azure_translator_region or "global").strip()
        endpoint = f"https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&to={self.target_lang}"

        headers = {
            "Ocp-Apim-Subscription-Key": key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-Type": "application/json"
        }
        body = [{"text": text}]
        try:
            resp = requests.post(endpoint, headers=headers, json=body, timeout=8)
            if resp.status_code == 200:
                self.last_fallback_note = ""
                res_data = resp.json()
                if isinstance(res_data, list) and len(res_data) > 0:
                    translations = res_data[0].get("translations", [])
                    if translations:
                        tr_text = translations[0].get("text", "").strip()
                        return self._format_with_gender_tag(text, tr_text)
                return self._format_with_gender_tag(text, text)
            else:
                err_msg = resp.text[:120]
                append_log(f"[Azure Translator Error]: status={resp.status_code} body={err_msg}")
                self.last_fallback_note = f"Azure ({resp.status_code} Anahtar/Bölge Hatası), MyMemory yedeği kullanıldı"
                return self._format_with_gender_tag(text, self._translate_mymemory(text))
        except Exception as e:
            append_log(f"[Azure Translator Exception]: {e}")
            self.last_fallback_note = "Azure Translator bağlantı hatası, MyMemory yedeği kullanıldı"
            return self._format_with_gender_tag(text, self._translate_mymemory(text))

    def _translate_bing(self, text):
        try:
            bing_lang_map = {
                "tr": "tr", "en": "en", "es": "es", "de": "de", "fr": "fr",
                "ru": "ru", "ja": "ja", "ko": "ko", "it": "it", "pt": "pt", "ar": "ar"
            }
            to_l = bing_lang_map.get(self.target_lang, "tr")
            tr_res = self.bing.translate(text, to_lang=to_l)
            if tr_res:
                self.last_fallback_note = ""
                return self._format_with_gender_tag(text, tr_res)

            # Bing returned None even after fresh session retry -> seamless MyMemory fallback
            self.last_fallback_note = "Bing geçici meşguldü, MyMemory yedeği kullanıldı"
            fb = self._translate_mymemory(text)
            return self._format_with_gender_tag(text, fb)
        except Exception as e:
            append_log(f"[Bing Translate Exception]: {e}")
            self.last_fallback_note = "Bing geçici hata verdi, MyMemory yedeği kullanıldı"
            fb = self._translate_mymemory(text)
            return self._format_with_gender_tag(text, fb)

    def translate_image(self, pil_image):
        if self.client is None and self.api_key:
            self._init_gemini()
        if not self.client:
            return "⚠️ Gemini Vision için Ayarlar'dan API Key girin."

        try:
            if self.adult_mode:
                sys_inst = (
                    "Bu bir 18+ yetişkin oyunu/görsel roman altyazı sahnesidir.\n"
                    "Görseldeki İngilizce metni oku ve en doğal, cesur, sansürsüz Türkçe ile çevir.\n"
                    "Cinsel içerikleri ASLA sansürleme. Sadece Türkçe çeviriyi yaz, açıklama ekleme."
                )
            else:
                sys_inst = "Görseldeki İngilizce altyazıyı oku ve sadece doğal Türkçe çevirisini yaz."

            config_kwargs = {
                "system_instruction": sys_inst,
                "temperature": 0.2,
                "thinking_config": types.ThinkingConfig(thinking_budget=0)
            }
            safety = self._get_safety_settings()
            if safety:
                config_kwargs["safety_settings"] = safety

            # 3.1-flash-lite supports multimodal image vision as well
            response = self.client.models.generate_content(
                model="gemini-3.1-flash-lite",
                contents=[pil_image, "Sadece bu altyazının Türkçe çevirisini döndür."],
                config=types.GenerateContentConfig(**config_kwargs)
            )
            res = response.text.strip()
            return res if res else "⚠️ Altyazı okunamadı"
        except Exception as e:
            return f"⚠️ Vision Hatası: {str(e)[:40]}"

    def translate_image_bubbles(self, pil_image):
        """
        Sends the full image to Gemini Vision and asks it to:
          1. Detect every speech bubble / caption box / text region
          2. Return its position as a percentage of image size (x%, y%, w%, h%)
          3. Provide the source text and translated text for each bubble

        Returns a list of dicts:
            [{"box_px": [x, y, w, h], "orig": "...", "tr": "..."}, ...]
        or an empty list on failure.
        """
        if self.client is None and self.api_key:
            self._init_gemini()
        if not self.client:
            return []

        import json as _json
        import re as _re

        lang_name = SUPPORTED_LANGUAGES.get(self.target_lang, ("Türkçe", "tr-TR"))[0]
        w_img, h_img = pil_image.size

        # ── Gemini 2D Object Detection Prompt ────────────────────────────────
        # Gemini Vision uses [ymin, xmin, ymax, xmax] on a 0-1000 normalized scale.
        syspt = (
            "You are an expert manga, comic, and visual novel OCR detector and translator.\n"
            "Detect ALL speech bubbles, thought bubbles, narration boxes, sound effects, and text areas in the image.\n"
            "Return a JSON array of objects with the exact structure:\n"
            "[\n"
            '  {"box_2d": [ymin, xmin, ymax, xmax], "orig": "source text", "tr": "' + lang_name + ' translation"}\n'
            "]\n"
            "CRITICAL RULES:\n"
            "- Coordinates [ymin, xmin, ymax, xmax] MUST be normalized integers from 0 to 1000 (0=top/left, 1000=bottom/right).\n"
            "- ymin is top, xmin is left, ymax is bottom, xmax is right.\n"
            "- orig: exact transcribed original text.\n"
            "- tr: natural, fluent translation in " + lang_name + ".\n"
            "- Output ONLY valid JSON array. If no text exists, return [].\n"
        )
        if self.adult_mode:
            syspt += "- Content may be adult 18+. Translate ALL content faithfully without censorship.\n"

        def _log(msg):
            append_log(f"[BubbleTranslate] {msg}")

        try:
            config_kwargs = {
                "system_instruction": syspt,
                "temperature": 0.1,
                "thinking_config": types.ThinkingConfig(thinking_budget=0),
                "response_mime_type": "application/json"
            }
            safety = self._get_safety_settings()
            if safety:
                config_kwargs["safety_settings"] = safety

            response = self.client.models.generate_content(
                model="gemini-3.1-flash-lite",
                contents=[pil_image, "Find all speech bubbles and text regions, detect bounding boxes, and translate them."],
                config=types.GenerateContentConfig(**config_kwargs)
            )
            raw = response.text.strip() if response.text else ""
            if not raw:
                _log("Empty response from Gemini")
                return []
            _log(f"Raw response (first 300): {raw[:300]}")

            # Strip markdown fences if any
            if raw.startswith("```"):
                raw = _re.sub(r"^```(?:json)?\s*", "", raw)
                raw = _re.sub(r"\s*```$", "", raw)
            raw = raw.strip()

            parsed = _json.loads(raw)
            if isinstance(parsed, dict):
                # Handle possible top-level wrappers
                for key in ("bubbles", "result", "data", "items", "text_regions"):
                    if key in parsed and isinstance(parsed[key], list):
                        parsed = parsed[key]
                        break
                else:
                    if "box_2d" in parsed or "box" in parsed:
                        parsed = [parsed]
                    else:
                        _log(f"Unexpected dict response: {list(parsed.keys())}")
                        return []

            if not isinstance(parsed, list):
                _log(f"Not a list: {type(parsed)}")
                return []

            # ── Convert [ymin, xmin, ymax, xmax] → [px, py, pw, ph] ──────────
            result = []
            for b in parsed:
                if not isinstance(b, dict):
                    continue
                box = b.get("box_2d") or b.get("box") or b.get("bbox") or []
                orig = str(b.get("orig", "")).strip()
                tr   = str(b.get("tr", "")).strip()
                if len(box) == 4 and (orig or tr):
                    try:
                        v0, v1, v2, v3 = float(box[0]), float(box[1]), float(box[2]), float(box[3])

                        # Standard Gemini 2D format: [ymin, xmin, ymax, xmax]
                        ymin, xmin, ymax, xmax = v0, v1, v2, v3
                        if ymin > ymax:
                            ymin, ymax = ymax, ymin
                        if xmin > xmax:
                            xmin, xmax = xmax, xmin

                        # Detect scale: 0-1000 scale vs 0-100 scale
                        max_val = max(ymax, xmax)
                        denom = 1000.0 if max_val > 100.0 else 100.0

                        ymin_n = max(0.0, min(1.0, ymin / denom))
                        xmin_n = max(0.0, min(1.0, xmin / denom))
                        ymax_n = max(0.0, min(1.0, ymax / denom))
                        xmax_n = max(0.0, min(1.0, xmax / denom))

                        px = int(xmin_n * w_img)
                        py = int(ymin_n * h_img)
                        pw = max(24, int((xmax_n - xmin_n) * w_img))
                        ph = max(16, int((ymax_n - ymin_n) * h_img))

                        result.append({
                            "box_px": [px, py, pw, ph],
                            "orig": orig,
                            "tr": tr
                        })
                    except (ValueError, TypeError) as conv_err:
                        _log(f"Box conversion error: {conv_err} box={box}")
                        continue

            _log(f"Parsed {len(result)} bubbles from {len(parsed)} raw entries.")
            return result

        except _json.JSONDecodeError as je:
            _log(f"JSON parse error: {je}. Raw was: {raw[:200]}")
            return []
        except Exception as e:
            _log(f"Error: {type(e).__name__}: {e}")
            return []



    def preload_manga_ocr(self):
        """Call from a background thread to warm up manga-ocr model before first use."""
        get_manga_ocr()

    def translate_image_bubbles_manga_ocr(self, pil_image):
        """
        100% LOCAL, FREE alternative to Gemini Vision bubble pipeline.
        Steps:
          1. Multi-strategy OpenCV bubble detection (threshold A/B/C + dedup)
          2. manga-ocr reads text from each bubble
          3. Selected translation engine translates the text
        Returns: [{"box_px": [x,y,w,h], "orig": "...", "tr": "..."}, ...]
        """
        import numpy as np

        def _log(msg):
            append_log(f"[MangaOCR] {msg}")

        try:
            import cv2
        except ImportError:
            _log("opencv-python not installed")
            return []

        mocr = get_manga_ocr()
        if mocr is None:
            _log("MangaOcr model not ready")
            return []

        w_img, h_img = pil_image.size
        _log(f"Image size: {w_img}x{h_img}")

        img_rgb = np.array(pil_image.convert("RGB"))
        img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
        gray    = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

        kernel_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        kernel_open  = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

        MIN_AREA = max(350, int((w_img * h_img) * 0.0006))
        MAX_AREA = int((w_img * h_img) * 0.95)

        # Multi-strategy thresholding
        strategies = {
            "binary-215": cv2.threshold(gray, 215, 255, cv2.THRESH_BINARY)[1],
            "binary-185": cv2.threshold(gray, 185, 255, cv2.THRESH_BINARY)[1],
            "otsu":       cv2.threshold(gray, 0,   255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1],
            "otsu-inv":   cv2.threshold(gray, 0,   255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1],
            "adaptive":   cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 8),
        }

        all_candidates = []
        for label, thresh in strategies.items():
            closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel_close, iterations=3)
            opened = cv2.morphologyEx(closed,  cv2.MORPH_OPEN,  kernel_open,  iterations=2)
            contours, _ = cv2.findContours(opened, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            _log(f"Strategy {label}: {len(contours)} raw contours")
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < MIN_AREA or area > MAX_AREA:
                    continue
                x, y, bw, bh = cv2.boundingRect(cnt)
                aspect = bw / max(bh, 1)
                if aspect > 15 or aspect < 0.05:
                    continue
                roi_mean = float(gray[y:y+bh, x:x+bw].mean())
                if "inv" in label:
                    if roi_mean > 170:
                        continue
                else:
                    if roi_mean < 75:
                        continue
                all_candidates.append((x, y, bw, bh))

        _log(f"Total raw candidates: {len(all_candidates)}")

        # Deduplicate overlapping boxes
        def iou(a, b):
            ax1,ay1,ax2,ay2 = a[0],a[1],a[0]+a[2],a[1]+a[3]
            bx1,by1,bx2,by2 = b[0],b[1],b[0]+b[2],b[1]+b[3]
            ix1,iy1 = max(ax1,bx1), max(ay1,by1)
            ix2,iy2 = min(ax2,bx2), min(ay2,by2)
            inter = max(0,ix2-ix1)*max(0,iy2-iy1)
            union = a[2]*a[3]+b[2]*b[3]-inter
            return inter/max(union,1)

        all_candidates.sort(key=lambda b: b[2]*b[3], reverse=True)
        unique = []
        for cand in all_candidates:
            if not any(iou(cand, u) > 0.35 for u in unique):
                unique.append(cand)
        unique.sort(key=lambda b: (b[1]//80, b[0]))
        _log(f"After dedup: {len(unique)} bubbles")

        # OCR + translate
        import re as _re
        result = []
        for (x, y, bw, bh) in unique:
            pad = 8
            x1=max(0,x-pad); y1=max(0,y-pad)
            x2=min(w_img,x+bw+pad); y2=min(h_img,y+bh+pad)
            crop = pil_image.crop((x1, y1, x2, y2))
            try:
                orig = mocr(crop).strip()
            except Exception as e:
                _log(f"OCR error: {e}"); continue
            if not orig or len(orig) < 2:
                _log(f"Empty OCR at ({x},{y})")
                continue
            if _re.sub(r"[\s\u3002\u3001!?\uff01\uff1f\u2026\.\,]+","",orig) == "":
                continue
            _log(f"OCR: '{orig[:80]}'")
            try:
                tr = self.translate_text(orig)
                tr = _re.sub(r"^\[([KEkNn])\]\s*","",tr).strip()
            except Exception as e:
                _log(f"Translate error: {e}"); tr = orig
            if tr:
                result.append({"box_px":[x1,y1,x2-x1,y2-y1], "orig":orig, "tr":tr})

        # Fallback: if no contours or all crops produced empty text, try OCR on the full selected image
        if not result:
            _log("No bubbles found from contours, attempting full-image fallback OCR...")
            try:
                full_orig = mocr(pil_image).strip()
                if full_orig and len(full_orig) >= 2 and _re.sub(r"[\s\u3002\u3001!?\uff01\uff1f\u2026\.\,]+","",full_orig) != "":
                    _log(f"Full-image fallback OCR hit: '{full_orig[:80]}'")
                    tr = self.translate_text(full_orig)
                    tr = _re.sub(r"^\[([KEkNn])\]\s*","",tr).strip()
                    if tr:
                        result.append({"box_px":[0, 0, w_img, h_img], "orig":full_orig, "tr":tr})
            except Exception as e:
                _log(f"Full-image fallback error: {e}")

        _log(f"Returning {len(result)} translated bubbles")
        return result

    def _translate_mymemory(self, text):
        import html
        import re

        try:
            src_code = self._detect_mymemory_source(text)
            target_code = SUPPORTED_LANGUAGES.get(self.target_lang, ("Türkçe", "tr-TR"))[1]
            translator_obj = self.mymemory
            if getattr(self.mymemory, "source", "en-US") != src_code:
                translator_obj = MyMemoryTranslator(source=src_code, target=target_code)

            # 1. Speaker Isolation: Don't let MyMemory mangle character names
            spk_match = re.match(r"^(\[?[A-Za-zÇĞİÖŞÜçğıöşü0-9_\-\s\(\)\.]{2,35}\]?\s*[:：\-])\s*(.*)$", text, re.DOTALL)
            if spk_match:
                prefix = spk_match.group(1).strip()
                dialogue = spk_match.group(2).strip()
                # Localize common tags like (thinking)
                prefix = prefix.replace("(thinking)", "(düşüncesi)").replace("(whisper)", "(fısıltı)")
                res = translator_obj.translate(dialogue)
                res = f"{prefix} {res}"
            else:
                res = translator_obj.translate(text)

            if not res:
                return text

            # 2. Fix HTML entities returned by MyMemory
            res = html.unescape(res)

            # 3. Smart Visual Novel / 18+ Slang Polish
            if self.adult_mode:
                # Fix censored or robotic machine translations
                fixes = [
                    (r"\bf\*{2,4}k\b", "siktir"),
                    (r"\bc\*{2,3}m\b", "boşalma"),
                    (r"\bkahretsin\b", "lanet olsun"),
                    (r"\biçki için teşekkürler\b", "içki için sağ ol"),
                    (r"\byatağa gitmek\b", "yatmak"),
                ]
                for pat, rep in fixes:
                    res = re.sub(pat, rep, res, flags=re.IGNORECASE)

            return res
        except Exception as e:
            print(f"[MyMemory Error]: {e}")
            return f"[Çeviri]: {text}"
