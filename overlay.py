import ctypes
import tkinter as tk

class SubtitleOverlay:
    """
    Floating, translucent subtitle overlay that displays the translated text
    directly on top of the game or video.
    Supports both 'cinema' (Film Altyazısı - Transparan + Konturlu) and 'card' (Kutulu) styles.
    """
    CHROMA_KEY = "#010101"

    def __init__(self, master, style="cinema", font_size=18, text_color="#FFE600", on_close=None, on_font_change=None, bg_shadow=False, locked=False):
        self.master = master
        self.on_close = on_close
        self.on_font_change = on_font_change
        self.bg_shadow = bg_shadow
        self.locked = bool(locked)
        self.style = style
        self.font_size = font_size
        self.text_color = text_color
        self.font_family = "Segoe UI"
        self.alpha = 0.95

        self.last_text = ""
        self.last_orig = ""
        self.show_original = False

        self.window = tk.Toplevel(master)
        self.window.title("Vuno Subtitle Overlay")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)

        # Drag state
        self._drag_data = {"x": 0, "y": 0}
        self.is_visible = False

        self.setup_ui()
        self._apply_clickthrough()
        self.hide()

    def _apply_clickthrough(self):
        """Windows üzerinde kilitliyken altyazıyı tıklama geçirgen (WS_EX_TRANSPARENT) yapar."""
        try:
            user32 = ctypes.windll.user32
            self.window.update_idletasks()
            inner_hwnd = self.window.winfo_id()
            os_hwnd = user32.GetParent(inner_hwnd) or inner_hwnd
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020
            style = user32.GetWindowLongW(os_hwnd, GWL_EXSTYLE)
            if self.locked:
                style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT
            else:
                style = style & ~WS_EX_TRANSPARENT
            user32.SetWindowLongW(os_hwnd, GWL_EXSTYLE, style)
        except Exception:
            pass

    def set_locked(self, locked):
        self.locked = bool(locked)
        self._apply_clickthrough()

    def set_bg_shadow(self, enabled):
        self.bg_shadow = enabled
        self.render_content()

    def set_style(self, style, text_color="#FFE600"):
        self.style = style
        self.text_color = text_color
        self.setup_ui()
        self._apply_clickthrough()
        self.render_content()

    def _on_mousewheel(self, event):
        delta = 2 if event.delta > 0 else -2
        if self.on_font_change:
            self.on_font_change(delta)
        else:
            self.set_font_size(self.font_size + delta)

    def setup_ui(self):
        for child in self.window.winfo_children():
            child.destroy()

        if self.style == "cinema":
            self.window.attributes("-transparentcolor", self.CHROMA_KEY)
            self.window.attributes("-alpha", 1.0)
            self.window.config(bg=self.CHROMA_KEY)

            self.canvas = tk.Canvas(
                self.window, bg=self.CHROMA_KEY,
                highlightthickness=0, bd=0
            )
            self.canvas.pack(fill=tk.BOTH, expand=True)

            self.canvas.bind("<ButtonPress-1>", self.start_drag)
            self.canvas.bind("<B1-Motion>", self.do_drag)
            self.canvas.bind("<Button-3>", lambda e: self.hide())
            self.canvas.bind("<MouseWheel>", self._on_mousewheel)
            self.window.bind("<MouseWheel>", self._on_mousewheel)
        else:
            try:
                self.window.attributes("-transparentcolor", "")
            except Exception:
                pass
            self.window.attributes("-alpha", self.alpha)
            self.window.config(bg="#12141a")

            self.container = tk.Frame(
                self.window, bg="#12141a",
                highlightbackground="#2e3440", highlightthickness=1
            )
            self.container.pack(fill=tk.BOTH, expand=True)

            self.header = tk.Frame(self.container, bg="#1b1e28", height=22)
            self.header.pack(fill=tk.X, side=tk.TOP)

            self.title_lbl = tk.Label(
                self.header, text="✦ VUNO ALTYAZI",
                bg="#1b1e28", fg="#00E5FF",
                font=(self.font_family, 8, "bold")
            )
            self.title_lbl.pack(side=tk.LEFT, padx=8)

            self.close_btn = tk.Button(
                self.header, text="✕", bg="#1b1e28", fg="#ff5555",
                bd=0, activebackground="#ff5555", activeforeground="#ffffff",
                font=(self.font_family, 8, "bold"), cursor="hand2",
                command=self.hide
            )
            self.close_btn.pack(side=tk.RIGHT, padx=4)

            self.orig_label = tk.Label(
                self.container, text="",
                bg="#12141a", fg="#9AA0A6",
                font=(self.font_family, 10, "italic"),
                wraplength=650, justify=tk.CENTER
            )

            self.trans_label = tk.Label(
                self.container, text="",
                bg="#12141a", fg="#FFFFFF",
                font=(self.font_family, self.font_size, "bold"),
                wraplength=650, justify=tk.CENTER
            )
            self.trans_label.pack(fill=tk.BOTH, expand=True, padx=14, pady=8)

            for w in [self.window, self.header, self.title_lbl, self.container, self.trans_label]:
                w.bind("<ButtonPress-1>", self.start_drag)
                w.bind("<B1-Motion>", self.do_drag)
                w.bind("<Button-3>", lambda e: self.hide())
                w.bind("<MouseWheel>", self._on_mousewheel)

    def start_drag(self, event):
        if self.locked:
            return
        self._drag_data["x"] = event.x_root - self.window.winfo_x()
        self._drag_data["y"] = event.y_root - self.window.winfo_y()

    def do_drag(self, event):
        if self.locked:
            return
        x = event.x_root - self._drag_data["x"]
        y = event.y_root - self._drag_data["y"]
        self.window.geometry(f"+{x}+{y}")

    def update_text(self, translated_text, original_text=None, show_original=False, color=None):
        if not translated_text:
            self.clear()
            return

        if color:
            self.text_color = color

        self.last_text = translated_text
        self.last_orig = original_text if original_text else ""
        self.show_original = show_original
        self.render_content()

        if not self.window.winfo_viewable():
            self.window.deiconify()
            self.window.attributes("-topmost", True)
            self._apply_clickthrough()

    def clear(self):
        self.last_text = ""
        self.last_orig = ""
        if self.style == "cinema":
            if hasattr(self, "canvas") and self.canvas.winfo_exists():
                self.canvas.delete("all")
                self.canvas.update_idletasks()
        else:
            if hasattr(self, "trans_label") and self.trans_label.winfo_exists():
                self.trans_label.config(text="")
            if hasattr(self, "orig_label") and self.orig_label.winfo_exists():
                self.orig_label.config(text="")
                self.orig_label.pack_forget()
        self.window.update_idletasks()

    def render_content(self):
        if not self.last_text:
            if self.style == "cinema" and hasattr(self, "canvas") and self.canvas.winfo_exists():
                self.canvas.delete("all")
            elif hasattr(self, "trans_label") and self.trans_label.winfo_exists():
                self.trans_label.config(text="")
            return

        if self.style == "cinema":
            if not hasattr(self, "canvas") or not self.canvas.winfo_exists():
                return
            self.canvas.delete("all")

            text_to_show = self.last_text
            if self.show_original and self.last_orig:
                text_to_show = f"{self.last_text}\n({self.last_orig})"

            w = getattr(self, "cur_w", self.window.winfo_width())
            if w <= 50:
                w = 950

            wrap_width = w - 60

            # 1. Accurate text measurement before drawing
            dummy_id = self.canvas.create_text(
                w // 2, 200,
                text=text_to_show,
                font=(self.font_family, self.font_size, "bold"),
                width=wrap_width,
                justify=tk.CENTER
            )
            bbox = self.canvas.bbox(dummy_id)
            self.canvas.delete(dummy_id)

            text_w = (bbox[2] - bbox[0]) if bbox else 300
            text_h = (bbox[3] - bbox[1]) if bbox else 40

            # Dynamic height: ensure plenty of room for all lines + padding
            needed_h = max(115, text_h + 48)
            cur_h = self.window.winfo_height()

            # Dynamically expand window height if text requires it
            if abs(needed_h - cur_h) > 6:
                screen_h = self.window.winfo_screenheight()
                win_x = self.window.winfo_x()
                win_y = self.window.winfo_y()
                # If expanding downwards overflows screen, shift upwards
                if win_y + needed_h > screen_h - 10:
                    win_y = max(10, screen_h - needed_h - 10)
                self.window.geometry(f"{w}x{needed_h}+{win_x}+{win_y}")
                self.cur_h = needed_h
                h = needed_h
            else:
                h = cur_h if cur_h > 20 else needed_h

            cx = w // 2
            cy = h // 2

            # 2. Dark backing shadow/capsule if enabled (borderless, perfectly wraps all lines)
            if getattr(self, "bg_shadow", False) and text_w > 0 and text_h > 0:
                pad_x = 24
                pad_y = 12
                bx1 = cx - text_w // 2 - pad_x
                bx2 = cx + text_w // 2 + pad_x
                by1 = cy - text_h // 2 - pad_y
                by2 = cy + text_h // 2 + pad_y
                self.canvas.create_rectangle(
                    max(6, bx1), max(4, by1),
                    min(w - 6, bx2), min(h - 4, by2),
                    fill="#0b0d14", outline="", width=0
                )

            # 3. Crisp 8-way black outline stroke + drop shadow (9 layers instead of 23 for fast redraws)
            stroke_offsets = [
                (-2, 0), (2, 0), (0, -2), (0, 2),
                (-2, -2), (2, -2), (-2, 2), (2, 2),
                (0, 4)  # Natural bottom drop shadow
            ]
            for ox, oy in stroke_offsets:
                self.canvas.create_text(
                    cx + ox, cy + oy,
                    text=text_to_show,
                    fill="#000000",
                    font=(self.font_family, self.font_size, "bold"),
                    width=wrap_width,
                    justify=tk.CENTER
                )

            # 4. Main crisp cinema subtitle text
            self.canvas.create_text(
                cx, cy,
                text=text_to_show,
                fill=self.text_color,
                font=(self.font_family, self.font_size, "bold"),
                width=wrap_width,
                justify=tk.CENTER
            )
        else:
            if hasattr(self, "trans_label") and self.trans_label.winfo_exists():
                self.trans_label.config(text=self.last_text, fg=self.text_color)
                if self.show_original and self.last_orig:
                    self.orig_label.config(text=self.last_orig)
                    self.orig_label.pack(fill=tk.X, padx=12, pady=(4, 0))
                else:
                    self.orig_label.pack_forget()

    def set_font_size(self, size):
        self.font_size = max(12, min(42, int(size)))
        if self.style == "card" and hasattr(self, "trans_label") and self.trans_label.winfo_exists():
            self.trans_label.config(font=(self.font_family, self.font_size, "bold"))
        self.render_content()

    def set_alpha(self, alpha):
        self.alpha = alpha
        if self.style == "card":
            self.window.attributes("-alpha", alpha)

    def place_near_region(self, x, y, w, h, redraw=True):
        screen_w = self.window.winfo_screenwidth()
        screen_h = self.window.winfo_screenheight()

        # Generous width matching dialogue box (min 750, up to 1350)
        self.cur_w = max(750, min(1350, max(w + 100, 950)))
        overlay_x = max(10, min(screen_w - self.cur_w - 10, x + (w - self.cur_w) // 2))

        if redraw or not getattr(self, "cur_h", 0):
            self.cur_h = max(120, int(self.font_size * 5.5))

        if y + h + self.cur_h + 10 < screen_h:
            overlay_y = y + h + 10
        elif y - self.cur_h - 10 > 10:
            overlay_y = y - self.cur_h - 10
        else:
            overlay_y = max(10, screen_h - self.cur_h - 15)

        if redraw:
            self.window.geometry(f"{self.cur_w}x{self.cur_h}+{overlay_x}+{overlay_y}")
            self.window.update_idletasks()
            self.render_content()
        else:
            self.window.geometry(f"+{overlay_x}+{overlay_y}")

    def show(self):
        self.is_visible = True
        self.window._vuno_stay_hidden = False
        self.window.deiconify()
        self.window.attributes("-topmost", True)
        self.render_content()

    def hide(self):
        self.is_visible = False
        self.clear()
        self.window._vuno_stay_hidden = True
        self.window.withdraw()
        self.window.update_idletasks()
