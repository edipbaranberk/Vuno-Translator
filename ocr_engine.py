import re
import threading
import zlib
import numpy as np
from PIL import Image, ImageEnhance, ImageGrab, ImageOps, ImageDraw
import mss
try:
    import onnxruntime  # noqa: F401 - must load before WinRT (winocr) to prevent DLL/COM clash
except Exception:
    pass
import winocr

# Sentinel: capture succeeded but pixels match the previous frame.
UNCHANGED_FRAME = object()

_RAPIDOCR_LOCK = threading.Lock()
_RAPIDOCR_INSTANCE = None
_WINOCR_LANG_CACHE = {}


def _has_winocr_lang(lang):
    if lang in _WINOCR_LANG_CACHE:
        return _WINOCR_LANG_CACHE[lang]
    try:
        winocr.recognize_pil_sync(Image.new("RGB", (32, 32), (255, 255, 255)), lang)
        _WINOCR_LANG_CACHE[lang] = True
    except Exception:
        _WINOCR_LANG_CACHE[lang] = False
    return _WINOCR_LANG_CACHE[lang]


def is_rapidocr_available():
    import importlib.util
    return importlib.util.find_spec("rapidocr_onnxruntime") is not None


def _get_rapidocr():
    global _RAPIDOCR_INSTANCE
    if _RAPIDOCR_INSTANCE is not None:
        return _RAPIDOCR_INSTANCE
    with _RAPIDOCR_LOCK:
        if _RAPIDOCR_INSTANCE is not None:
            return _RAPIDOCR_INSTANCE
        from rapidocr_onnxruntime import RapidOCR
        _RAPIDOCR_INSTANCE = RapidOCR()
        return _RAPIDOCR_INSTANCE

_PLAYER_TIMECODE_RE = re.compile(
    r'\b\d{1,2}[\:\.]\d{2}(?:[\:\.]\d{2})?\s*(?:[\/\-\|\\]\s*\d{1,2}[\:\.]\d{2}(?:[\:\.]\d{2})?)?\b'
)
_PLAYER_NOISE_RES = tuple(re.compile(p, re.IGNORECASE) for p in (
    r'^\s*Trk[gcç]e\s*[:：]?\s*',
    r'\bTrk[gcç]e\b\s*[:：]?',
    r'\[?\b(?:Türkçe|Turkce|Trkge|Trkçe)\s*(?:Altyazı(?:lı)?|Altyazi(?:li)?|Dublaj)?\b\]?\s*[:：]?',
    r'\[?\b(?:Orijinal|Orijınal|Orjinal)\s*(?:\(?\s*Altyazısız\s*\)?|\(?\s*Altyazisiz\s*\)?)\b\]?',
    r'\(?\b(?:Altyazısız|Altyazisiz)\b\)?',
    r'\(?\b(?:Altyazılı|Altyazili|Altyazı|Altyazi)\b\)?',
    r'\(?\b(?:Dublajlı|Dublajli|Dublaj)\b\)?',
    r'\b(?:10|15|30)\s*(?:sn|s|sec)?\b',
    r'\[?\b(?:CC|HD|HQ|1080p|720p|4K)\b\]?',
    r'\[?\b(?:Bölüm|Sezon)\s*\d*\b\]?',
))
_EMPTY_BRACKETS_RE = re.compile(r'\[\s*\]|\(\s*\)')
_SLASH_NOISE_RE = re.compile(r'[\/\\\|\_]+')
_SPACE_RE = re.compile(r'\s+')
_PURE_TIMECODE_RE = re.compile(r'^(?:[\d\:\.\-\s\/\\\|]+|If\.[^\s]*|\.?10|\.?15|\.?30)+$')
_CLOCK_RE = re.compile(r'\d{1,2}[:\.]\d{2}')
_LETTERS_RE = re.compile(r'[a-zA-ZçğıöşüÇĞİÖŞÜ\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff]')
_CJK_RE = re.compile(r'[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]')

class OCREngine:
    def __init__(self):
        self.last_text = ""
        self._sct = None
        self._sct_tid = None
        self._last_frame_sig = None

    def reset_frame_signature(self):
        """Force the next capture to be treated as new (loop start / region change)."""
        self._last_frame_sig = None

    def is_unchanged(self, img):
        return img is UNCHANGED_FRAME

    def _close_sct(self):
        sct = self._sct
        self._sct = None
        self._sct_tid = None
        if sct is not None:
            try:
                sct.close()
            except Exception:
                pass

    def _grab_mss(self, monitor):
        """Reuse one mss context per worker thread. mss is not safe across threads."""
        tid = threading.get_ident()
        if self._sct is None or self._sct_tid != tid:
            self._close_sct()
            self._sct = mss.mss()
            self._sct_tid = tid
        try:
            return self._sct.grab(monitor)
        except Exception:
            self._close_sct()
            self._sct = mss.mss()
            self._sct_tid = tid
            return self._sct.grab(monitor)

    def _image_or_unchanged(self, img, skip_unchanged):
        raw = img.tobytes()
        sig = (img.size[0], img.size[1], zlib.adler32(raw))
        if skip_unchanged and sig == self._last_frame_sig:
            return UNCHANGED_FRAME
        self._last_frame_sig = sig
        return img

    def capture_region(self, region, skip_unchanged=False, add_nameplate_margin=True):
        x, y, w, h = region
        if w <= 10 or h <= 10:
            return None
        
        # Add slight upward margin (up to 35px) to safely capture character nameplates in visual novels
        margin_top = min(35, int(y)) if add_nameplate_margin else 0
        grab_x = int(x)
        grab_y = max(0, int(y) - margin_top)
        grab_w = int(w)
        grab_h = int(h) + margin_top

        # 1. Try mss (context stays open for the capture thread)
        try:
            monitor = {"left": grab_x, "top": grab_y, "width": grab_w, "height": grab_h}
            sct_img = self._grab_mss(monitor)
            raw = sct_img.bgra
            sig = (sct_img.size[0], sct_img.size[1], zlib.adler32(raw))
            if skip_unchanged and sig == self._last_frame_sig:
                return UNCHANGED_FRAME
            self._last_frame_sig = sig
            return Image.frombytes("RGB", sct_img.size, raw, "raw", "BGRX")
        except Exception as e1:
            print(f"[MSS Error]: {e1}")
            self._close_sct()

        # 2. Fallback to PIL ImageGrab
        try:
            bbox = (grab_x, grab_y, grab_x + grab_w, grab_y + grab_h)
            img = ImageGrab.grab(bbox=bbox, all_screens=True).convert("RGB")
            return self._image_or_unchanged(img, skip_unchanged)
        except Exception as e2:
            print(f"[ImageGrab Error]: {e2}")
            return None

    def preprocess_for_ocr(self, img):
        """
        Enhance readability of text for OCR.
        """
        w, h = img.size
        # Upscale if height is under 260px to make game letters crisp.
        # Bilinear is enough for OCR and much cheaper than Lanczos every frame.
        if h < 260:
            factor = max(2, int(300 / h))
            img = img.resize((w * factor, h * factor), Image.Resampling.BILINEAR)
        
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.4)
        return img

    KNOWN_CHARACTERS = {
        "ethan", "diana", "baran", "lena", "harold", "evan", "susan", "gareth",
        "mia", "barney", "isaac", "kiki", "adam", "jo", "ryan", "let", "kapat"
    }

    COMMON_NON_NAME_WORDS = {
        "would", "you", "i", "we", "he", "she", "it", "they", "there", "here",
        "come", "on", "well", "no", "yes", "ice", "and", "why", "how", "what",
        "is", "are", "was", "were", "do", "did", "have", "has", "had", "can",
        "could", "will", "this", "that", "the", "my", "your", "our", "their",
        "for", "with", "about", "just", "very", "please", "some", "time", "try",
        "bir", "bu", "şu", "o", "ben", "sen", "biz", "siz", "onlar", "evet",
        "hayır", "tamam", "hadi", "bak", "bakın", "gel", "git", "ne", "nasıl",
        "neden", "kim", "için", "ile", "ve", "de", "da", "ama", "fakat", "çünkü"
    }

    @classmethod
    def normalize_renpy_name(cls, cand):
        c = cand.lower().strip(".,!?:;'\"")
        c = re.sub(r'[^a-zA-Z]+', '', c)
        if not c or len(c) < 2 or len(c) > 15:
            return ""
        # Ren'Py gothic/stylized font typo corrections
        if c.endswith(('than', 'han', 'echan')) or c in ('lhan', 'elhan', 'erhan', 'etham', 'ethdn', 'ethan', 'athan'):
            return "Ethan"
        if c.endswith(('diana', 'iana')) or c in ('piana', 'ibiana', 'olana', 'diana', 'djana'):
            return "Diana"
        if c.endswith(('baran', 'aran')) or c in ('baran', 'baron', 'batan'):
            return "Baran"
        if c.endswith(('lena', 'ena')) or c in ('lena', 'leha', 'lona'):
            return "Lena"
        if c.endswith(('harold', 'arold')) or c in ('harold', 'elarld', 'harld'):
            return "Harold"
        if c.endswith(('evan', 'xvan')) or c in ('evan', 'exvan', 'efan'):
            return "Evan"

        # Check against known character dictionary
        if c in cls.KNOWN_CHARACTERS:
            return c.capitalize()

        # Reject obvious OCR gibberish (e.g. "Wisihiftiftfo", "Iffisiim", "Ilt")
        # Must have reasonable vowel ratio and no 3 identical consecutive characters
        vowels = len(re.findall(r'[aeiouy]', c))
        if vowels == 0 or (len(c) >= 5 and vowels / len(c) < 0.20):
            return ""
        if re.search(r'(.)\1\1', c):
            return ""

        # Valid name candidate
        if 3 <= len(c) <= 10 and cand[0].isupper():
            return c.capitalize()
        return ""

    def detect_nameplate(self, img):
        """
        Specialized detector for visual novel character nameplates.
        Only runs when colored text (purple, pink, cyan, gold) is detected in the top-left area.
        Does NOT run plain grayscale on arbitrary movie/video footage.
        """
        w, h = img.size
        if w < 40 or h < 30:
            return ""

        crop = img.crop((0, 0, min(w, int(w * 0.50)), min(h, int(h * 0.65))))
        arr = np.array(crop.convert('RGB'), dtype=np.float32)
        if arr.size == 0:
            return ""

        gray_mean = arr.mean(axis=2, keepdims=True)
        color_diff = np.abs(arr - gray_mean).max(axis=2)
        # Colored letter detection (e.g. purple, pink, cyan, orange, gold)
        is_colored = (color_diff > 8) | ((arr[:,:,2] - arr[:,:,0] > 4) & (arr[:,:,2] - arr[:,:,1] > 4))
        is_text_color = is_colored & (arr.mean(axis=2) < 175) & (arr.mean(axis=2) > 40)

        # Require a solid cluster of colored pixels to avoid false triggers on video footage
        if is_text_color.sum() < 35:
            return ""

        mask = np.full(arr.shape[:2], 255, dtype=np.uint8)
        mask[is_text_color] = 0
        im_col = Image.fromarray(mask)
        up = im_col.resize((im_col.width * 3, im_col.height * 3), Image.Resampling.NEAREST)
        padded = ImageOps.expand(up, border=35, fill=255)
        d = ImageDraw.Draw(padded)
        d.text((padded.width - 25, padded.height // 2 - 10), ":", fill=0)

        try:
            res = winocr.recognize_pil_sync(padded, 'en')
            t = res.get('text', '').replace(':', '').strip()
            words = [w.strip(".,!?:;'\"") for w in t.split() if len(w.strip(".,!?:;'\"")) >= 2]
            if words:
                norm = self.normalize_renpy_name(words[0])
                if norm:
                    return norm
        except Exception:
            pass

        return ""

    @staticmethod
    def clean_video_player_ui_noise(text):
        if not text:
            return ""
        # Strip player timecodes e.g. 28:46 / 1:58:44 or 00:15 / 02:30 or 28:46
        cleaned = _PLAYER_TIMECODE_RE.sub('', text)

        for cre in _PLAYER_NOISE_RES:
            cleaned = cre.sub('', cleaned)

        cleaned = _EMPTY_BRACKETS_RE.sub('', cleaned)
        cleaned = _SLASH_NOISE_RE.sub(' ', cleaned)
        cleaned = _SPACE_RE.sub(' ', cleaned).strip()
        return cleaned

    @classmethod
    def is_player_control_line(cls, text):
        if not text:
            return True
        t = text.strip()
        # Pure timecodes / seek controls e.g. "20:26 / 1:57:46", ".10: 20.229 If.9-.e", "08:42"
        if _PURE_TIMECODE_RE.match(t):
            return True
        # Timecode present and fewer than 4 letters
        letters = _LETTERS_RE.findall(t)
        if len(letters) < 4 and _CLOCK_RE.search(t):
            return True

        # Check against clean_video_player_ui_noise
        cleaned = cls.clean_video_player_ui_noise(t)
        if _CJK_RE.search(cleaned):
            if len(_CJK_RE.findall(cleaned)) < 1:
                return True
        else:
            chars_only = re.sub(r'[^a-zA-ZçğıöşüÇĞİÖŞÜ\u0400-\u04ff\u0600-\u06ff0-9]', '', cleaned)
            if len(chars_only) < 3:
                return True

        # Known player control button labels
        lower = t.lower().strip(" .,!?:;'\"")
        ui_keywords = [
            "click to download", "1080p", "720p", "480p", "360p", "fullscreen",
            "türkçe altyazılı", "türkçe altyazı", "turkce altyazili", "turkce altyazi",
            "türkçe dublaj", "turkce dublaj", "orijinal (altyazısız)", "orijinal altyazısız",
            "orjinal altyazisiz", "altyazısız", "altyazisiz", "ses ve altyazı", "seslendirme",
            "oynat", "duraklat", "tam ekran", "bölüm listesi", "sonraki bölüm"
        ]
        if any(lower == kw or lower.startswith(kw) for kw in ui_keywords):
            return True
        return False

    @staticmethod
    def fix_turkish_ocr_typos(text):
        if not text:
            return ""
        # Common OCR misrecognitions on Turkish subtitle characters
        replaces = [
            ("ä", "ğ"),
            ("Ä", "Ğ"),
            ("ð", "ğ"),
            ("Ð", "Ğ"),
            ("þ", "ş"),
            ("Þ", "Ş"),
            ("ý", "ı"),
            ("Ý", "İ"),
            ("ß", "ss"),
        ]
        for old, new in replaces:
            text = text.replace(old, new)
        return text

    def clean_dialogue_text(self, text, lang="en"):
        if not text:
            return ""

        # Filter out web video player control overlays (e.g. Türkçe Dublaj, Türkçe Altyazılı)
        text = self.clean_video_player_ui_noise(text)
        if not text or self.is_player_control_line(text):
            return ""

        if lang.startswith("tr"):
            text = self.fix_turkish_ocr_typos(text)

        # Collapse multiple spaces and remove spurious spaces between CJK characters
        text = " ".join(text.split()).strip()
        text = re.sub(r'(?<=[\u4e00-\u9fff\u3040-\u30ff])\s+(?=[\u4e00-\u9fff\u3040-\u30ff])', '', text)

        # 1. Strip leading seek / player buttons: e.g. ".10: ", "10: ", "10 ", ".10 "
        text = re.sub(r'^(?:[\[\(\{]?\s*(?:\.?10|\.?15|\.?30|[0-9]{1,2})\s*[\]\)\}]?\s*[:：\.\•\-\_\|]+\s*)+', '', text)
        text = re.sub(r'^[0-9]{1,2}\s*[:：]\s*', '', text)

        # 2. Strip leading timecode noise e.g. ".10: 20.229 If.9-.e Idon't..."
        text = re.sub(r'^(?:[\d\:\.\-\s\/\\\|]+|If\.[^\s]*|\.10[:\s]*)+', '', text)

        # 3. Strip trailing timecode and control bar artifacts e.g. "20:27 1 1:57:\"", "20.249 If.9-.e .10", "20:26 / 1:57:46"
        text = re.sub(r'\s*\b\d{1,2}[\:\.]\d{2,3}(?:\s*[\/\\\|1lI]\s*\d{1,2}[\:\.]\d{2}(?:[\:\.]\d{2})?)?.*$', '', text)
        text = re.sub(r'\s*\b\d{1,2}[\:\.]\d{2,3}.*$', '', text)
        text = re.sub(r'\s*(?:If\.[^\s]*|[\.0-9\:\-\s\/\\\|]+)$', '', text)

        # Clean stray bullet points, unicode decorations and OCR bullets
        text = re.sub(r'[•▪▫◆◇●○*~`#^<>{}\[\]\(\)\|\\\/_+=—–―]+', ' ', text)

        # Fix intra-word hyphens from OCR e.g. and-lemoh -> and lemoh, the-home -> the home, for -me -> for me
        text = re.sub(r'(\b[a-zA-ZçğıöşüÇĞİÖŞÜ]+)-([a-zA-ZçğıöşüÇĞİÖŞÜ]+\b)', r'\1 \2', text)
        text = re.sub(r'\s*-\s*', ' ', text)

        # Strip trailing em-dashes, hyphens, colons from end of words/dialogue (e.g. "wee—" -> "wee", "today—" -> "today")
        text = re.sub(r'[—–―\-\:\;\,\.\s]+$', '', text)

        # 4. Reject strings with barely any alphabet letters (pure numbers, symbols, stray characters)
        has_cjk = bool(_CJK_RE.search(text))
        if has_cjk:
            if len(_CJK_RE.findall(text)) < 1:
                return ""
        else:
            letters = _LETTERS_RE.findall(text)
            if len(letters) < 3:
                return ""

            # Reject single-word OCR garbage fragments (e.g. 'fuony', 'itd', 'K', 'y,gry')
            words = text.split()
            if len(words) == 1:
                w_clean = re.sub(r'[^a-zA-ZçğıöşüÇĞİÖŞÜ\u0400-\u04ff\u0600-\u06ff]+', '', words[0]).lower()
                if len(w_clean) < 4 and w_clean not in {"yes", "no", "ok", "hi", "hey", "bye", "who", "why", "how", "what"}:
                    return ""

        # 5. Reject video player buttons / UI labels that might get captured
        lower_clean = text.lower().strip(" .,!?:;'\"")
        ui_keywords = [
            "click to download", "download", "1080p", "720p", "480p", "360p",
            "fullscreen", "settings", "playback speed", "quality", "auto",
            "subscribe", "pip", "picture-in-picture", "volume", "mute",
            "bestjavporn", "stream tape", "doodstream", "mixdrop", "filelions"
        ]
        if any(lower_clean == kw or lower_clean.startswith(kw) for kw in ui_keywords):
            return ""

        # Fix common OCR misrecognitions at start of English dialogue (e.g. "30h;" or "3Oh," -> "Oh,")
        text = re.sub(r':\s*30h\b', ': Oh', text, flags=re.IGNORECASE)
        text = re.sub(r':\s*3Oh\b', ': Oh', text)
        text = re.sub(r':\s*[0-9]+(?=[A-Za-z])', ': ', text)

        # Remove OCR tokens fusing numbers with letters (e.g. '19GalY', 'm19galy')
        cleaned_tokens = []
        for tok in text.split():
            if re.search(r'[a-zA-Z]', tok) and re.search(r'\d', tok):
                continue
            cleaned_tokens.append(tok)
        text = " ".join(cleaned_tokens).strip()

        # If text contains a speaker colon e.g. "Diana: ..."
        if ":" in text:
            m = re.match(r'^([A-Za-zçğıöşüÇĞİÖŞÜ0-9_\s]{2,20})\s*:\s*(.*)$', text, re.DOTALL)
            if m:
                spk = m.group(1).strip()
                body = m.group(2).strip()

                # Strip duplicate mentions of the speaker name or decorations at the start of body
                spk_re = re.escape(spk)
                body = re.sub(r'^(?:[Iil\•\.\s\:\-\_]*\b' + spk_re + r'\b[\s\:\.\•\-\_]*)+', '', body, flags=re.IGNORECASE).strip()
                body = re.sub(r'^[:：\s\.\•\-\_]+', '', body).strip()

                # Reconstruct cleaned text
                text = f"{spk}: {body}" if body else spk

        # Check if the dialogue body is empty or just the speaker's own name repeated
        if ":" in text:
            spk, body = text.split(":", 1)
            body_clean = re.sub(r'[^a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+', '', body).strip().lower()
            spk_clean = re.sub(r'[^a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+', '', spk).strip().lower()
            if not body_clean or body_clean == spk_clean or len(body_clean) <= 1:
                return ""
        else:
            clean_word = re.sub(r'[^a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+', '', text).strip()
            if len(clean_word.split()) == 1 and len(clean_word) <= 12 and clean_word.istitle():
                return ""

        return text.strip()

    def _extract_with_rapidocr(self, img):
        """Fallback local ONNX OCR for CJK / multi-language text when Windows language pack is not installed."""
        ocr = _get_rapidocr()
        rgb = img.convert("RGB") if img.mode != "RGB" else img
        w, h = rgb.size
        if h < 60:
            rgb = rgb.resize((w * 2, h * 2), Image.Resampling.BICUBIC)
        rgb = ImageOps.expand(rgb, border=12, fill=(0, 0, 0))
        res, _ = ocr(np.array(rgb), use_cls=False)
        if not res:
            return []
        lines = []
        for item in res:
            if not item or len(item) < 2:
                continue
            txt = str(item[1]).strip()
            # Collapse spaces inserted by OCR between CJK characters (e.g. '誰 要 便 當' -> '誰要便當')
            txt = re.sub(r'(?<=[\u4e00-\u9fff\u3040-\u30ff])\s+(?=[\u4e00-\u9fff\u3040-\u30ff])', '', txt)
            if not txt:
                continue
            try:
                conf = float(item[2]) if len(item) >= 3 else 1.0
                if conf < 0.45:
                    continue
            except Exception:
                pass
            lines.append({"text": txt})
        return lines

    def extract_text(self, img, lang="en", is_dubbing=False):
        """
        Extract text from PIL Image using fast Windows native OCR (~45ms), with automatic RapidOCR (ONNX)
        fallback ONLY when the requested Windows OCR language pack is not installed.
        """
        if img is None:
            return ""

        try:
            lines_data = []
            used_rapidocr = False
            has_winocr = _has_winocr_lang(lang)

            if has_winocr:
                # For CJK video subtitles, clean RGB preserves thin strokes much better than harsh grayscale contrast
                ocr_img = img if lang in ("zh-Hans", "zh-Hant", "ja", "ko") else self.preprocess_for_ocr(img)
                try:
                    res = winocr.recognize_pil_sync(ocr_img, lang)
                except Exception:
                    res = None
                if isinstance(res, dict):
                    lines_data = res.get("lines", [])
                elif res is not None:
                    raw_fallback = getattr(res, "text", str(res)).strip()
                    lines_data = [{"text": raw_fallback}] if raw_fallback else []
            elif is_rapidocr_available():
                lines_data = self._extract_with_rapidocr(img)
                used_rapidocr = True

            if isinstance(lines_data, list):
                # Filter out any player control lines (timecode, seek buttons) from lines_data
                valid_line_objs = [l for l in lines_data if l.get("text", "").strip() and not self.is_player_control_line(l.get("text", ""))]
                sep = "" if (used_rapidocr and lang in ("zh-Hans", "zh-Hant", "ja")) else " "
                if valid_line_objs and len(valid_line_objs) >= 2:
                    # In film/dizi dubbing mode, multiple lines are dialogue wraps or multi-speaker turns; NEVER insert colons!
                    if is_dubbing or lang in ("zh-Hans", "zh-Hant", "ja", "ko"):
                        raw_text = sep.join([l.get("text", "").strip() for l in valid_line_objs])
                    else:
                        # Visual novel character nameplate check: must be a proper name, not regular dialogue!
                        line1 = valid_line_objs[0].get("text", "").strip()
                        words1 = line1.split()
                        is_likely_nameplate = (
                            1 <= len(words1) <= 2
                            and len(line1) <= 20
                            and words1[0][0].isupper()
                            and not line1.startswith(('-', '—', '--', '–'))
                            and not line1.endswith(('.', '!', '?', ','))
                            and not any(re.sub(r'[^a-zA-ZçğıöşüÇĞİÖŞÜ]+', '', w).lower() in self.COMMON_NON_NAME_WORDS for w in words1)
                        )
                        if is_likely_nameplate:
                            norm_line1 = re.sub(r'[^a-zA-Z0-9]+', '', line1).lower()
                            filtered_dlg = []
                            for l in valid_line_objs[1:]:
                                lt = l.get("text", "").strip()
                                if not lt:
                                    continue
                                norm_lt = re.sub(r'[^a-zA-Z0-9]+', '', lt).lower()
                                if norm_lt == norm_line1 or (len(norm_lt) <= len(norm_line1) + 2 and norm_line1 in norm_lt):
                                    continue
                                filtered_dlg.append(lt)
                            line2 = " ".join(filtered_dlg)
                            raw_text = f"{line1}: {line2}" if line2 else line1
                        else:
                            raw_text = " ".join([l.get("text", "").strip() for l in valid_line_objs])
                elif valid_line_objs:
                    raw_text = valid_line_objs[0].get("text", "").strip()
                else:
                    raw_text = ""

            # Clean up whitespace
            cleaned = " ".join(raw_text.split()).strip()

            # If no character nameplate was found in main pass and NOT in dubbing mode, check nameplate detector!
            if not is_dubbing:
                has_speaker = bool(re.match(r'^[A-Za-zçğıöşüÇĞİÖŞÜ0-9\s]{2,18}\s*:', cleaned))
                if not has_speaker and cleaned:
                    name = self.detect_nameplate(img)
                    if name:
                        if cleaned.lower().startswith(name.lower()):
                            cleaned = re.sub(r'^' + re.escape(name) + r'[\s\:\.\•\-]*', f'{name}: ', cleaned, flags=re.IGNORECASE)
                        else:
                            clean_dlg = re.sub(r'^[\:\_\.\-\s]+', '', cleaned)
                            cleaned = f"{name}: {clean_dlg}"

            return self.clean_dialogue_text(cleaned, lang=lang)
        except Exception as e:
            print(f"[OCR Error]: {e}")
            return ""
