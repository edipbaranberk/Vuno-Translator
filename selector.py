import ctypes
import tkinter as tk


def _virtual_screen_bounds(toplevel):
    """Returns (virt_x, virt_y, virt_w, virt_h) spanning all monitors on Windows."""
    try:
        user32 = ctypes.windll.user32
        vx = int(user32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
        vy = int(user32.GetSystemMetrics(77))  # SM_YVIRTUALSCREEN
        vw = int(user32.GetSystemMetrics(78))  # SM_CXVIRTUALSCREEN
        vh = int(user32.GetSystemMetrics(79))  # SM_CYVIRTUALSCREEN
        if vw > 0 and vh > 0:
            return vx, vy, vw, vh
    except Exception:
        pass
    return 0, 0, toplevel.winfo_screenwidth(), toplevel.winfo_screenheight()


class RegionSelector:
    """
    Snipping Tool style screen region selector.
    Opens a dimmed, full-screen canvas allowing the user to drag a rectangle.
    """
    def __init__(self, parent, on_selected_callback):
        self.parent = parent
        self.on_selected_callback = on_selected_callback
        self.top = None
        self.canvas = None
        self.start_x = None
        self.start_y = None
        self.rect_id = None
        self.text_id = None

    def start(self):
        if self.top is not None:
            return

        self.top = tk.Toplevel(self.parent)
        self.virt_x, self.virt_y, virt_w, virt_h = _virtual_screen_bounds(self.top)
        primary_w = self.top.winfo_screenwidth()

        self.top.overrideredirect(True)
        self.top.geometry(f"{virt_w}x{virt_h}+{self.virt_x}+{self.virt_y}")
        self.top.attributes("-alpha", 0.3)
        self.top.attributes("-topmost", True)
        self.top.config(cursor="cross")

        self.canvas = tk.Canvas(self.top, width=virt_w, height=virt_h, bg="#111111", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Instructions text centered on primary monitor
        center_x = max(200, (-self.virt_x) + primary_w // 2)
        self.canvas.create_text(
            center_x, max(60, (-self.virt_y) + 60),
            text="🎯 Çevirmek istediğiniz altyazı veya diyalog alanını fare ile kare içine alın (İptal için ESC)",
            fill="#FFFFFF",
            font=("Segoe UI", 16, "bold")
        )

        self.top.bind("<ButtonPress-1>", self.on_press)
        self.top.bind("<B1-Motion>", self.on_drag)
        self.top.bind("<ButtonRelease-1>", self.on_release)
        self.top.bind("<Escape>", lambda e: self.close())
        self.top.focus_force()

    def on_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        if self.text_id:
            self.canvas.delete(self.text_id)

        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, self.start_x, self.start_y,
            outline="#00E5FF", width=2, fill="#00E5FF", stipple="gray25"
        )
        self.text_id = self.canvas.create_text(
            self.start_x, self.start_y - 15,
            text="", fill="#00E5FF", font=("Segoe UI", 10, "bold")
        )

    def on_drag(self, event):
        cur_x, cur_y = event.x, event.y
        self.canvas.coords(self.rect_id, self.start_x, self.start_y, cur_x, cur_y)
        w = abs(cur_x - self.start_x)
        h = abs(cur_y - self.start_y)
        self.canvas.coords(self.text_id, min(self.start_x, cur_x) + 40, max(15, min(self.start_y, cur_y) - 12))
        self.canvas.itemconfig(self.text_id, text=f"{w} x {h} px")

    def on_release(self, event):
        end_x, end_y = event.x, event.y
        x1 = min(self.start_x, end_x)
        y1 = min(self.start_y, end_y)
        x2 = max(self.start_x, end_x)
        y2 = max(self.start_y, end_y)
        w = x2 - x1
        h = y2 - y1

        self.close()

        if w > 20 and h > 15:
            # Convert canvas coordinates to virtual desktop screen coordinates
            sx = x1 + getattr(self, "virt_x", 0)
            sy = y1 + getattr(self, "virt_y", 0)
            if self.on_selected_callback:
                self.on_selected_callback(sx, sy, w, h)

    def close(self):
        if self.top:
            self.top.destroy()
            self.top = None


class WindowSelector:
    """
    Snipping Tool style click-to-pick window selector.
    Opens a dimmed transparent overlay; user clicks any window to lock onto it.
    """
    def __init__(self, parent, on_window_selected_callback):
        self.parent = parent
        self.callback = on_window_selected_callback
        self.top = None

    def start(self):
        if self.top is not None:
            return

        self.top = tk.Toplevel(self.parent)
        virt_x, virt_y, virt_w, virt_h = _virtual_screen_bounds(self.top)
        primary_w = self.top.winfo_screenwidth()

        self.top.overrideredirect(True)
        self.top.geometry(f"{virt_w}x{virt_h}+{virt_x}+{virt_y}")
        self.top.attributes("-alpha", 0.25)
        self.top.attributes("-topmost", True)
        self.top.config(cursor="hand2")

        canvas = tk.Canvas(self.top, width=virt_w, height=virt_h, bg="#000000", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)

        center_x = max(200, (-virt_x) + primary_w // 2)
        canvas.create_text(
            center_x, max(70, (-virt_y) + 70),
            text="🧲 Kilitlemek istediğiniz oyun veya video penceresine tıklayın (İptal için ESC)",
            fill="#00E5FF",
            font=("Segoe UI", 16, "bold")
        )

        def on_click(event):
            x, y = event.x_root, event.y_root
            self.close()
            if self.callback:
                self.callback(x, y)

        self.top.bind("<ButtonRelease-1>", on_click)
        self.top.bind("<Escape>", lambda e: self.close())
        self.top.focus_force()

    def close(self):
        if self.top:
            self.top.destroy()
            self.top = None

