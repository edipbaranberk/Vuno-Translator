"""
bubble_overlay.py
=================
Şeffaf, her zaman en üstte (topmost) kalan Tkinter canvas penceresi.
Manga / çizgi roman / oyun ekranlarındaki konuşma balonlarının tam üstüne,
orijinal balon konumuna Türkçe çevirisini yazar.
Metinler balondan ASLA taşmaz; kutucuk boyutları ve yazı tipi otomatik uyarlanır.
"""

import tkinter as tk
import ctypes

user32 = ctypes.windll.user32
GWL_EXSTYLE        = -20
WS_EX_LAYERED      = 0x00080000
WS_EX_TRANSPARENT  = 0x00000020
HWND_TOPMOST       = -1
SWP_NOMOVE         = 0x0002
SWP_NOSIZE         = 0x0001
SWP_NOACTIVATE     = 0x0010


class BubbleOverlay:
    """
    Şeffaf Toplevel penceresi + Canvas.
    `show_bubbles` çağrısında canvas temizlenir ve konuşma balonları çizilir.
    Pencere transparan arka planlıdır; sadece beyaz çeviri balonları görünür.
    """

    CHROMA       = "#010203"      # Şeffaf renk anahtarı
    BG_BUBBLE    = "#FFFFFF"      # Balon arka plan rengi (net beyaz)
    BORDER_COLOR = "#0f172a"      # Koyu net kenarlık
    TEXT_COLOR   = "#000000"      # Simsiyah, okunaklı metin
    FONT_FAMILY  = "Segoe UI"
    MIN_FONT     = 8
    MAX_FONT     = 15

    def __init__(self, master):
        self.master = master
        self._bubbles = []
        self._is_visible = False

        self.window = tk.Toplevel(master)
        self.window.title("Vuno Bubble Overlay")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.attributes("-transparentcolor", self.CHROMA)
        self.window.attributes("-alpha", 1.0)
        self.window.configure(bg=self.CHROMA)

        self.canvas = tk.Canvas(
            self.window,
            bg=self.CHROMA,
            highlightthickness=0,
            bd=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.window._vuno_stay_hidden = True
        self.window.withdraw()
        self._is_visible = False

    def _ensure_topmost_and_clickthrough(self):
        """Top-level OS HWND'ye WS_EX_TOPMOST ve click-through uygular."""
        try:
            self.window.attributes("-topmost", True)
            self.window.update_idletasks()
            inner_hwnd = self.window.winfo_id()
            os_hwnd = user32.GetParent(inner_hwnd)
            if not os_hwnd:
                os_hwnd = inner_hwnd

            style = user32.GetWindowLongW(os_hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(os_hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT)
            user32.SetWindowPos(os_hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        except Exception:
            pass

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    def show_bubbles(self, screen_x, screen_y, region_w, region_h, bubbles):
        """
        Overlay penceresini ekranda `screen_x, screen_y` konumuna yerleştirir
        ve tespit edilen balonların üzerine çeviri kutucuklarını çizer.
        """
        if not bubbles:
            self.clear()
            return

        geom = f"{region_w}x{region_h}+{screen_x}+{screen_y}"
        self.window.geometry(geom)
        self.canvas.config(width=region_w, height=region_h)
        self.canvas.delete("all")

        valid_count = 0
        for bub in bubbles:
            box = bub.get("box_px", [0, 0, 0, 0])
            if len(box) != 4:
                continue
            bx, by, bw, bh = box
            text = bub.get("tr", "").strip()
            if not text or bw < 10 or bh < 10:
                continue
            self._draw_bubble(bx, by, bw, bh, text)
            valid_count += 1

        if valid_count == 0:
            self.clear()
            return

        if not self._is_visible:
            self.window._vuno_stay_hidden = False
            self.window.deiconify()
            self._is_visible = True

        self.window.lift()
        self._ensure_topmost_and_clickthrough()

    def clear(self):
        """Tüm balonları temizle ve pencereyi gizle."""
        try:
            self.canvas.delete("all")
            if self._is_visible:
                self.window._vuno_stay_hidden = True
                self.window.withdraw()
                self._is_visible = False
        except Exception:
            pass

    def destroy(self):
        try:
            self.window.destroy()
        except Exception:
            pass

    # ──────────────────────────────────────────────────────────────────────────
    # Drawing with Auto-Fit & Anti-Overflow Protection
    # ──────────────────────────────────────────────────────────────────────────

    def _draw_bubble(self, bx, by, bw, bh, text):
        """
        Konuşma balonunu çizer.
        Metin ASLA kutunun dışına taşmaz:
          1. Metin genişliğe göre sarılır.
          2. Yükseklik sığmazsa font boyutu kademeli olarak küçültülür.
          3. En küçük fontta dahi kutu boyutu metne göre genişletilerek tam oturması sağlanır.
        """
        pad_x = 6
        pad_y = 5
        cx = bx + bw // 2
        cy = by + bh // 2

        # Metin sarma genişliği (balon genişliğinin içine sığacak şekilde)
        wrap_width = max(35, bw - pad_x * 2)

        # Başlangıç font boyutu
        font_size = max(self.MIN_FONT, min(self.MAX_FONT, int(bh / 3.2)))
        if len(text) > 35:
            font_size = max(self.MIN_FONT, font_size - 1)
        if len(text) > 60:
            font_size = max(self.MIN_FONT, font_size - 1)

        # Önce metin öğesini oluştur (sarılmış genişlik ile)
        txt_id = self.canvas.create_text(
            cx, cy,
            text=text,
            font=(self.FONT_FAMILY, font_size, "bold"),
            fill=self.TEXT_COLOR,
            justify=tk.CENTER,
            width=wrap_width
        )

        # Yükseklik kutudan taşıyorsa, sığana kadar fontu küçült
        target_max_h = max(20, bh - pad_y * 2)
        for test_fs in range(font_size - 1, self.MIN_FONT - 1, -1):
            bbox = self.canvas.bbox(txt_id)
            if not bbox:
                break
            text_h = bbox[3] - bbox[1]
            if text_h <= target_max_h:
                break
            self.canvas.itemconfig(txt_id, font=(self.FONT_FAMILY, test_fs, "bold"))

        # Gerçek piksel sınırlarını al
        bbox = self.canvas.bbox(txt_id)
        if not bbox:
            return

        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        # Kutunun boyutlarını metne göre ayarla (Metin asla dışarı taşamaz)
        final_w = max(bw, text_w + pad_x * 2 + 4)
        final_h = max(bh, text_h + pad_y * 2 + 4)

        x1 = cx - final_w // 2
        y1 = cy - final_h // 2
        x2 = cx + final_w // 2
        y2 = cy + final_h // 2

        # Yuvarlak köşe yarıçapı
        radius = max(4, min(14, final_w // 5, final_h // 4))

        # Beyaz arka plan gövdesini oluştur ve metnin arkasına indir
        pts = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        bg_id = self.canvas.create_polygon(
            pts, smooth=True,
            fill=self.BG_BUBBLE,
            outline=self.BORDER_COLOR,
            width=2
        )
        # Arka planı metnin altına indir
        self.canvas.tag_lower(bg_id, txt_id)
