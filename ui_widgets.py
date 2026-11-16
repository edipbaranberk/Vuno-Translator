"""Vuno Çeviri — tema paletleri, CustomTkinter widget sarmalayıcıları ve Win32 pencere yardımcıları."""

import ctypes
import os
import sys
import tkinter as tk
import customtkinter as ctk


def resource_path(rel_path):
    """PyInstaller paketinde (onefile/onedir) ve normal çalıştırmada dosya yolunu bulur."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


APP_BASE_THEMES = {
    "dark": {
        "name": "Koyu Tema (Windows 11)",
        "bg_win": "#1b1b1b",
        "bg_card": "#262626",
        "bg_card_sub": "#2e2e2e",
        "bg_input": "#1a1a1a",
        "border": "#3d3d3d",
        "text_primary": "#f3f3f3",
        "text_secondary": "#a6a6a6",
        "text_muted": "#7a7a7a",
        "tab_active_bg": "#2e2e2e",
        "tab_inactive_bg": "#262626",
        "tab_inactive_fg": "#a6a6a6",
        "success": "#10b981",
        "warning": "#f59e0b",
        "danger": "#ef4444",
        "btn_sec_bg": "#333333",
        "btn_sec_fg": "#ececec",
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


def _lift_hex(color, amount=24):
    if not isinstance(color, str) or not color.startswith("#") or len(color) != 7:
        return color
    try:
        r = min(255, int(color[1:3], 16) + amount)
        g = min(255, int(color[3:5], 16) + amount)
        b = min(255, int(color[5:7], 16) + amount)
        return f"#{r:02x}{g:02x}{b:02x}"
    except ValueError:
        return color


class WFrame(ctk.CTkFrame):
    """Rounded surface. Accepts the old tk bg/bd/relief options."""

    def __init__(self, master, card=False, **kwargs):
        bg = kwargs.pop("bg", kwargs.pop("background", kwargs.pop("fg_color", None)))
        kwargs.pop("bd", None)
        kwargs.pop("relief", None)
        kwargs.pop("highlightthickness", None)
        kwargs.pop("fg", None)
        height = kwargs.pop("height", 0) or 0
        radius = kwargs.pop("corner_radius", 12 if card else 0)
        frame_kwargs = dict(
            fg_color=bg or "transparent",
            corner_radius=radius,
            border_width=1 if card else 0,
            border_color="#3d3d3d",
        )
        if height:
            frame_kwargs["height"] = height
        super().__init__(master, **frame_kwargs)
        self._card = card
        self._vuno_flat_frame = (not card and radius == 0)

    def _draw(self, no_color_updates=False):
        if getattr(self, "_vuno_flat_frame", False):
            if self._canvas.winfo_exists():
                self._canvas.delete("inner_parts", "border_parts", "background_parts")
                if not no_color_updates:
                    color = self._bg_color if self._fg_color == "transparent" else self._fg_color
                    self._canvas.configure(bg=self._apply_appearance_mode(color))
            return
        super()._draw(no_color_updates)

    def configure(self, **kwargs):
        mapped = {}
        bg = kwargs.pop("bg", kwargs.pop("background", None))
        border = kwargs.pop("border_color", None)
        for key in ("fg", "foreground", "bd", "relief", "highlightthickness"):
            kwargs.pop(key, None)
        if bg is not None:
            mapped["fg_color"] = bg
        if border is not None:
            mapped["border_color"] = border
        mapped.update(kwargs)
        return super().configure(**mapped)

    config = configure


class WLabel(ctk.CTkLabel):
    """Text that blends into its parent. `bar=True` paints its own background."""

    def __init__(self, master, bar=False, **kwargs):
        self._bar = bar
        text = kwargs.pop("text", "")
        bg = kwargs.pop("bg", kwargs.pop("background", None))
        fg = kwargs.pop("fg", kwargs.pop("foreground", None))
        font = kwargs.pop("font", ("Segoe UI", 12))
        anchor = kwargs.pop("anchor", "w")
        for key in ("highlightthickness", "bd", "relief", "padx", "pady", "width", "cursor"):
            kwargs.pop(key, None)
        super().__init__(
            master,
            text=text,
            font=font,
            text_color=fg or "#f3f3f3",
            fg_color=(bg or "#262626") if bar else "transparent",
            anchor=anchor,
        )

    def configure(self, **kwargs):
        mapped = {}
        if "text" in kwargs:
            mapped["text"] = kwargs.pop("text")
        fg = kwargs.pop("fg", kwargs.pop("foreground", None))
        bg = kwargs.pop("bg", kwargs.pop("background", None))
        if "font" in kwargs:
            mapped["font"] = kwargs.pop("font")
        if "anchor" in kwargs:
            mapped["anchor"] = kwargs.pop("anchor")
        if fg is not None:
            mapped["text_color"] = fg
        if bg is not None and self._bar:
            mapped["fg_color"] = bg
        for key in ("highlightthickness", "bd", "relief", "padx", "pady", "width", "cursor"):
            kwargs.pop(key, None)
        mapped.update(kwargs)
        return super().configure(**mapped)

    config = configure


class WButton(ctk.CTkButton):
    """Rounded button that still accepts tk's bg/fg/activebackground."""

    def __init__(self, master, **kwargs):
        text = kwargs.pop("text", "")
        command = kwargs.pop("command", None)
        bg = kwargs.pop("bg", kwargs.pop("background", None)) or "#333333"
        fg = kwargs.pop("fg", kwargs.pop("foreground", None)) or "#f3f3f3"
        hover = kwargs.pop("activebackground", None) or _lift_hex(bg)
        font = kwargs.pop("font", ("Segoe UI", 12))
        state = kwargs.pop("state", "normal")
        image = kwargs.pop("image", None)
        for key in ("activeforeground", "bd", "relief", "padx", "pady", "cursor",
                    "highlightthickness", "width", "height", "overrelief"):
            kwargs.pop(key, None)
        super().__init__(
            master,
            text=text,
            command=command,
            font=font,
            fg_color=bg,
            hover_color=hover,
            text_color=fg,
            corner_radius=8,
            height=30,
            border_width=0,
            state=state,
        )
        if image is not None:
            self.configure(image=image)

    def configure(self, **kwargs):
        mapped = {}
        if "text" in kwargs:
            mapped["text"] = kwargs.pop("text")
        if "command" in kwargs:
            mapped["command"] = kwargs.pop("command")
        if "state" in kwargs:
            mapped["state"] = kwargs.pop("state")
        if "font" in kwargs:
            mapped["font"] = kwargs.pop("font")
        bg = kwargs.pop("bg", kwargs.pop("background", None))
        fg = kwargs.pop("fg", kwargs.pop("foreground", None))
        hover = kwargs.pop("activebackground", None)
        for key in ("activeforeground", "bd", "relief", "padx", "pady", "cursor",
                    "highlightthickness", "width", "height"):
            kwargs.pop(key, None)
        if bg is not None:
            mapped["fg_color"] = bg
            if hover is None:
                mapped["hover_color"] = _lift_hex(bg)
        if hover is not None:
            mapped["hover_color"] = hover
        if fg is not None:
            mapped["text_color"] = fg
        mapped.update(kwargs)
        return super().configure(**mapped)

    config = configure


class WCheck(ctk.CTkCheckBox):
    def __init__(self, master, **kwargs):
        text = kwargs.pop("text", "")
        variable = kwargs.pop("variable", None)
        command = kwargs.pop("command", None)
        font = kwargs.pop("font", ("Segoe UI", 12))
        fg = kwargs.pop("fg", kwargs.pop("foreground", None))
        for key in ("bg", "background", "selectcolor", "activebackground", "activeforeground",
                    "cursor", "bd", "relief", "highlightthickness", "padx", "pady"):
            kwargs.pop(key, None)
        super().__init__(
            master,
            text=text,
            variable=variable,
            command=command,
            font=font,
            text_color=fg or "#d0d0d0",
            fg_color="#4cc2ff",
            hover_color="#7ad2ff",
            border_color="#5a5a5a",
            checkmark_color="#1b1b1b",
            checkbox_width=16,
            checkbox_height=16,
            corner_radius=4,
        )

    def configure(self, **kwargs):
        mapped = {}
        if "text" in kwargs:
            mapped["text"] = kwargs.pop("text")
        fg = kwargs.pop("fg", kwargs.pop("foreground", None))
        if fg is not None:
            mapped["text_color"] = fg
        for key in ("bg", "background", "selectcolor", "activebackground", "activeforeground",
                    "cursor", "bd", "relief", "font"):
            kwargs.pop(key, None)
        mapped.update(kwargs)
        return super().configure(**mapped)

    config = configure


class WCard(WFrame):
    """Rounded settings card. Accepts the old LabelFrame options."""

    def __init__(self, master, text="", **kwargs):
        fg = kwargs.pop("fg", kwargs.pop("foreground", "#4ade80"))
        for key in ("font", "bd", "relief", "labelanchor", "highlightthickness", "padx", "pady"):
            kwargs.pop(key, None)
        kwargs["card"] = True
        super().__init__(master, **kwargs)
        title = str(text).strip()
        if title:
            WLabel(self, text=title, fg=fg, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=(10, 2))


class WEntry(ctk.CTkEntry):
    def __init__(self, master, **kwargs):
        bg = kwargs.pop("bg", kwargs.pop("background", None)) or "#1a1a1a"
        fg = kwargs.pop("fg", kwargs.pop("foreground", None)) or "#f3f3f3"
        font = kwargs.pop("font", ("Segoe UI", 12))
        width = kwargs.pop("width", None)
        show = kwargs.pop("show", "")
        for key in ("insertbackground", "bd", "relief", "highlightthickness", "cursor"):
            kwargs.pop(key, None)
        px = 140
        if isinstance(width, int):
            px = max(72, width * 9)
        super().__init__(
            master,
            fg_color=bg,
            text_color=fg,
            border_color="#3d3d3d",
            font=font,
            corner_radius=8,
            height=32,
            border_width=1,
            width=px,
            show=show,
        )


class WCombo(ctk.CTkComboBox):
    """Dark dropdown that still accepts ttk Combobox calls."""

    def __init__(self, master, **kwargs):
        variable = kwargs.pop("textvariable", kwargs.pop("variable", None))
        values = list(kwargs.pop("values", []) or [])
        width = kwargs.pop("width", 220)
        command = kwargs.pop("command", None)
        kwargs.pop("state", None)
        kwargs.pop("font", None)
        if isinstance(width, int) and width < 90:
            width = max(120, width * 8)
        self._handlers = []
        if command:
            self._handlers.append(command)
        super().__init__(
            master,
            variable=variable,
            values=values,
            width=width,
            height=30,
            corner_radius=8,
            border_width=1,
            font=("Segoe UI", 12),
            dropdown_font=("Segoe UI", 12),
            fg_color="#1a1a1a",
            border_color="#3d3d3d",
            button_color="#333333",
            button_hover_color="#454545",
            dropdown_fg_color="#2a2a2a",
            dropdown_text_color="#f3f3f3",
            dropdown_hover_color="#3a3a3a",
            text_color="#f3f3f3",
            command=self._dispatch,
            state="readonly",
        )

    def _dispatch(self, _value):
        for fn in list(self._handlers):
            try:
                fn(None)
            except TypeError:
                fn()

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<<ComboboxSelected>>" and func is not None:
            self._handlers.append(func)
            return "wcombo"
        return super().bind(sequence, func, add)

    def __setitem__(self, key, value):
        if key == "values":
            self.configure(values=list(value))
            return None
        raise KeyError(key)


def apply_dark_titlebar(window, _retry=True):
    """Windows light mode paints Toplevel title bars white. Force the dark caption.

    Tk's winfo_id() is the client area. DWM ignores it (E_HANDLE). The caption
    belongs to the frame from GetAncestor(GA_ROOT). After the color is set,
    the frame has to be redrawn or the white bar stays on screen.
    """
    try:
        user32 = ctypes.windll.user32
        dwm = ctypes.windll.dwmapi
        user32.GetParent.argtypes = [ctypes.c_void_p]
        user32.GetParent.restype = ctypes.c_void_p
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.GetAncestor.restype = ctypes.c_void_p
        user32.SetWindowPos.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
        ]
        dwm.DwmSetWindowAttribute.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint,
        ]
        dwm.DwmSetWindowAttribute.restype = ctypes.c_long

        client = int(window.winfo_id() or 0)
        if client:
            frame = user32.GetAncestor(client, 2) or user32.GetParent(client) or client
            use_dark = ctypes.c_int(1)
            caption = ctypes.c_int(0x001B1B1B)
            text = ctypes.c_int(0x00F3F3F3)
            for attr in (20, 19):
                dwm.DwmSetWindowAttribute(frame, attr, ctypes.byref(use_dark), ctypes.sizeof(use_dark))
            dwm.DwmSetWindowAttribute(frame, 34, ctypes.byref(caption), ctypes.sizeof(caption))
            dwm.DwmSetWindowAttribute(frame, 35, ctypes.byref(caption), ctypes.sizeof(caption))
            dwm.DwmSetWindowAttribute(frame, 36, ctypes.byref(text), ctypes.sizeof(text))
            user32.SetWindowPos(frame, None, 0, 0, 0, 0, 0x0037)
    except Exception:
        pass


_orig_toplevel_init = tk.Toplevel.__init__


def _dark_toplevel_init(self, *args, **kwargs):
    _orig_toplevel_init(self, *args, **kwargs)
    try:
        self.configure(bg="#1b1b1b")
    except Exception:
        pass
    try:
        if not self.overrideredirect():
            self.withdraw()
            apply_dark_titlebar(self, _retry=False)
            self.after_idle(lambda w=self: _reveal_dark_toplevel(w))
        else:
            apply_dark_titlebar(self, _retry=False)
    except Exception:
        apply_dark_titlebar(self, _retry=False)


def hide_from_taskbar(window):
    """Altyazı gibi yardımcı pencereler görev çubuğunda ikinci simge olmasın."""
    try:
        user32 = ctypes.windll.user32
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.GetAncestor.restype = ctypes.c_void_p
        user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        hwnd = user32.GetAncestor(int(window.winfo_id()), 2) or int(window.winfo_id())
        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_APPWINDOW = 0x00040000
        style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style)
    except Exception:
        pass


def _reveal_dark_toplevel(window):
    try:
        if not window.winfo_exists() or getattr(window, "_vuno_stay_hidden", False):
            return
        apply_dark_titlebar(window, _retry=False)
        window.deiconify()
    except Exception:
        pass


def install_dark_toplevel_hook():
    """Tüm tk.Toplevel pencerelerine varsayılan koyu başlık çubuğu uygular."""
    tk.Toplevel.__init__ = _dark_toplevel_init


def apply_app_icon(window):
    """Window and taskbar icon. PNG keeps the transparent corners."""
    ico = resource_path(os.path.join("assets", "app_icon_ceviri.ico"))
    png = resource_path(os.path.join("assets", "app_icon_ceviri.png"))
    try:
        window.iconbitmap(ico)
    except Exception:
        pass
    try:
        photo = tk.PhotoImage(file=png)
        window.iconphoto(False, photo)
        window._vuno_icon_photo = photo
    except Exception:
        pass
    try:
        hwnd = int(window.winfo_id())
        root_hwnd = ctypes.windll.user32.GetAncestor(hwnd, 2) or hwnd
        big = ctypes.windll.user32.LoadImageW(None, ico, 1, 32, 32, 0x0010)
        small = ctypes.windll.user32.LoadImageW(None, ico, 1, 16, 16, 0x0010)
        if big:
            ctypes.windll.user32.SendMessageW(root_hwnd, 0x0080, 1, big)
        if small:
            ctypes.windll.user32.SendMessageW(root_hwnd, 0x0080, 0, small)
    except Exception:
        pass


def _combo(master, variable, values, width, command):
    return ctk.CTkComboBox(
        master,
        variable=variable,
        values=values,
        width=width,
        height=30,
        corner_radius=8,
        border_width=1,
        font=("Segoe UI", 12),
        dropdown_font=("Segoe UI", 12),
        fg_color="#1a1a1a",
        border_color="#3d3d3d",
        button_color="#333333",
        button_hover_color="#454545",
        dropdown_fg_color="#2a2a2a",
        dropdown_text_color="#f3f3f3",
        dropdown_hover_color="#3a3a3a",
        text_color="#f3f3f3",
        command=lambda _value: command(None),
        state="readonly",
    )
