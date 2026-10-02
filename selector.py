import tkinter as tk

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
        self.top.attributes("-fullscreen", True)
        self.top.attributes("-alpha", 0.3)
        self.top.attributes("-topmost", True)
        self.top.config(cursor="cross")
        self.top.overrideredirect(True)

        screen_w = self.top.winfo_screenwidth()
        screen_h = self.top.winfo_screenheight()

        self.canvas = tk.Canvas(self.top, width=screen_w, height=screen_h, bg="#111111", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Instructions text on screen
        self.canvas.create_text(
            screen_w // 2, 60,
            text="🎯 Çevirmek istediğiniz altyazı veya diyalog alanını fare ile kare içine alın (İptal için ESC)",
            fill="#FFFFFF",
            font=("Segoe UI", 16, "bold")
        )

        self.top.bind("<ButtonPress-1>", self.on_press)
        self.top.bind("<B1-Motion>", self.on_drag)
        self.top.bind("<ButtonRelease-1>", self.on_release)
        self.top.bind("<Escape>", lambda e: self.close())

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
            # Valid region
            if self.on_selected_callback:
                self.on_selected_callback(x1, y1, w, h)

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
        self.top.attributes("-fullscreen", True)
        self.top.attributes("-alpha", 0.25)
        self.top.attributes("-topmost", True)
        self.top.config(cursor="hand2")
        self.top.overrideredirect(True)

        screen_w = self.top.winfo_screenwidth()
        screen_h = self.top.winfo_screenheight()

        canvas = tk.Canvas(self.top, width=screen_w, height=screen_h, bg="#000000", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)

        canvas.create_text(
            screen_w // 2, 70,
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

    def close(self):
        if self.top:
            self.top.destroy()
            self.top = None

