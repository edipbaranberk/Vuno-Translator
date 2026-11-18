import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import time

class HistoryWindow:
    """
    Dialogue Backlog / History window for visual novels and games.
    Allows players to scroll back and review missed lines with search and export.
    """
    def __init__(self, master, on_replay_callback=None):
        self.master = master
        self.on_replay_callback = on_replay_callback
        self.window = None
        self.entries = []  # list of dicts: {"time": str, "orig": str, "trans": str}

    def add_entry(self, original, translated):
        timestamp = time.strftime("%H:%M:%S")
        entry = {
            "time": timestamp,
            "orig": original if original else "-",
            "trans": translated if translated else "-"
        }
        self.entries.append(entry)
        if len(self.entries) > 300:
            self.entries = self.entries[-300:]
        if self.window and self.window.winfo_exists():
            self._insert_entry_ui(entry)

    def show(self):
        if self.window and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            return

        self.window = tk.Toplevel(self.master)
        self.window.title("📜 Vuno Çeviri - Konuşma Geçmişi (Backlog)")
        self.window.geometry("620x500")
        self.window.configure(bg="#0f111a")
        self.window.attributes("-topmost", True)

        # Header
        header = tk.Frame(self.window, bg="#161926", height=45)
        header.pack(fill=tk.X, side=tk.TOP)

        tk.Label(
            header, text="📜 Konuşma Geçmişi (Diyalog Günlüğü)",
            bg="#161926", fg="#00E5FF", font=("Segoe UI", 12, "bold")
        ).pack(side=tk.LEFT, padx=14, pady=10)

        # Search Bar
        search_frame = tk.Frame(self.window, bg="#0f111a")
        search_frame.pack(fill=tk.X, padx=12, pady=(10, 6))

        tk.Label(
            search_frame, text="🔍 Ara:",
            bg="#0f111a", fg="#8892b0", font=("Segoe UI", 9)
        ).pack(side=tk.LEFT)

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._on_search)
        search_entry = tk.Entry(
            search_frame, textvariable=self.search_var,
            bg="#161926", fg="#FFFFFF", insertbackground="#00E5FF",
            font=("Segoe UI", 9), bd=1, relief=tk.SOLID
        )
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)

        # Text Display Area with Scrollbar
        content_frame = tk.Frame(self.window, bg="#0f111a")
        content_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)

        scrollbar = tk.Scrollbar(content_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.text_area = tk.Text(
            content_frame, bg="#161926", fg="#e6f1ff",
            font=("Segoe UI", 10), wrap=tk.WORD, bd=0,
            padx=12, pady=10, yscrollcommand=scrollbar.set
        )
        self.text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.text_area.yview)
        self.text_area.bind("<Double-Button-1>", lambda _e: self._replay_selected())

        # Configure Text Tags for Visual Novel aesthetic
        self.text_area.tag_configure("time", foreground="#5f6c80", font=("Segoe UI", 8))
        self.text_area.tag_configure("orig", foreground="#8892b0", font=("Segoe UI", 9, "italic"))
        self.text_area.tag_configure("trans", foreground="#00E5FF", font=("Segoe UI", 10, "bold"))
        self.text_area.tag_configure("sep", foreground="#233554")

        # Populate existing entries
        self._refresh_text_ui()

        # Bottom Action Bar
        bottom_bar = tk.Frame(self.window, bg="#161926", height=45)
        bottom_bar.pack(fill=tk.X, side=tk.BOTTOM, ipady=4)

        btn_copy = tk.Button(
            bottom_bar, text="📋 Tümünü Kopyala",
            bg="#233554", fg="#ccd6f6", bd=0, padx=10, pady=5,
            cursor="hand2", font=("Segoe UI", 8, "bold"),
            command=self._copy_all
        )
        btn_copy.pack(side=tk.LEFT, padx=12)

        btn_replay = tk.Button(
            bottom_bar, text="🔊 Seslendir",
            bg="#233554", fg="#10b981", bd=0, padx=10, pady=5,
            cursor="hand2", font=("Segoe UI", 8, "bold"),
            command=self._replay_selected
        )
        btn_replay.pack(side=tk.LEFT, padx=(0, 8))

        btn_export = tk.Button(
            bottom_bar, text="💾 Dışa Aktar (.txt)",
            bg="#233554", fg="#00E5FF", bd=0, padx=10, pady=5,
            cursor="hand2", font=("Segoe UI", 8, "bold"),
            command=self._export_txt
        )
        btn_export.pack(side=tk.LEFT)

        btn_clear = tk.Button(
            bottom_bar, text="🗑️ Temizle",
            bg="#233554", fg="#ff5555", bd=0, padx=10, pady=5,
            cursor="hand2", font=("Segoe UI", 8),
            command=self._clear_history
        )
        btn_clear.pack(side=tk.LEFT, padx=8)

        btn_close = tk.Button(
            bottom_bar, text="Kapat",
            bg="#161926", fg="#8892b0", bd=0, padx=12, pady=5,
            cursor="hand2", font=("Segoe UI", 8),
            command=self.window.destroy
        )
        btn_close.pack(side=tk.RIGHT, padx=12)

    def _insert_entry_ui(self, entry):
        self.text_area.config(state=tk.NORMAL)
        self.text_area.insert(tk.END, f"[{entry['time']}]\n", "time")
        if entry['orig'] and entry['orig'] != "-":
            self.text_area.insert(tk.END, f"EN: {entry['orig']}\n", "orig")
        self.text_area.insert(tk.END, f"TR: {entry['trans']}\n", "trans")
        self.text_area.insert(tk.END, "─" * 45 + "\n\n", "sep")
        self.text_area.see(tk.END)
        self.text_area.config(state=tk.DISABLED)

    def _refresh_text_ui(self, query=""):
        self.text_area.config(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)

        filtered = self.entries
        if query:
            q = query.lower()
            filtered = [
                e for e in self.entries
                if q in e['trans'].lower() or q in e['orig'].lower()
            ]

        for entry in filtered:
            self.text_area.insert(tk.END, f"[{entry['time']}]\n", "time")
            if entry['orig'] and entry['orig'] != "-":
                self.text_area.insert(tk.END, f"EN: {entry['orig']}\n", "orig")
            self.text_area.insert(tk.END, f"TR: {entry['trans']}\n", "trans")
            self.text_area.insert(tk.END, "─" * 45 + "\n\n", "sep")

        self.text_area.see(tk.END)
        self.text_area.config(state=tk.DISABLED)

    def _on_search(self, *args):
        query = self.search_var.get().strip()
        self._refresh_text_ui(query)

    def _copy_all(self):
        text = "\n".join([f"[{e['time']}] {e['orig']} -> {e['trans']}" for e in self.entries])
        self.master.clipboard_clear()
        self.master.clipboard_append(text)
        messagebox.showinfo("Kopyalandı", "Tüm konuşma geçmişi panoya kopyalandı!")

    def _export_txt(self):
        if not self.entries:
            messagebox.showwarning("Boş", "Dışa aktarılacak konuşma geçmişi yok.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text Dosyası", "*.txt")],
            title="Diyalog Geçmişini Kaydet"
        )
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write("=== VUNO ÇEVİRİ DİYALOG GÜNLÜĞÜ ===\n\n")
                    for e in self.entries:
                        f.write(f"[{e['time']}]\n")
                        f.write(f"EN: {e['orig']}\n")
                        f.write(f"TR: {e['trans']}\n")
                        f.write("-" * 40 + "\n")
                messagebox.showinfo("Başarılı", f"Geçmiş başarıyla kaydedildi:\n{path}")
            except Exception as ex:
                messagebox.showerror("Hata", f"Dosya kaydedilemedi: {ex}")

    def clear(self):
        self.entries.clear()
        if hasattr(self, "text_area") and self.text_area and self.text_area.winfo_exists():
            self._refresh_text_ui()

    def _clear_history(self):
        if messagebox.askyesno("Temizle", "Tüm konuşma geçmişini silmek istediğinize emin misiniz?"):
            self.clear()

    def _replay_selected(self):
        if not self.on_replay_callback or not hasattr(self, "text_area") or not self.text_area.winfo_exists():
            return
        try:
            idx = self.text_area.index(tk.INSERT)
            cur_line = int(idx.split(".")[0])
            total_lines = int(self.text_area.index("end-1c").split(".")[0])
            # Search nearby lines in the clicked block for "TR: ..."
            for offset in (0, 1, -1, 2, -2):
                ln = cur_line + offset
                if 1 <= ln <= total_lines:
                    line_txt = self.text_area.get(f"{ln}.0", f"{ln}.end").strip()
                    if line_txt.startswith("TR:"):
                        tr_text = line_txt[3:].strip()
                        if tr_text and tr_text != "-":
                            self.on_replay_callback(tr_text)
                        return
        except Exception:
            pass
