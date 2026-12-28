"""Live, non-transmitting preview of the current theme at different panel sizes."""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from .themes import render
from .window_style import style_native

SIZES = ("1280 × 480", "1920 × 480", "1920 × 720", "480 × 1280",
         "1080 × 1920", "1920 × 1080", "3840 × 2160")


def preview_size(width, height):
    """Preserve aspect ratio while keeping the preview inexpensive."""
    if not (64 <= width <= 4096 and 64 <= height <= 4096):
        raise ValueError("Use dimensions between 64 and 4096 pixels.")
    scale = min(1., 960 / width, 540 / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


class SizePreview:
    def __init__(self, studio):
        self.studio = studio
        self.win = tk.Toplevel(studio.root)
        self.win.title("Screen Forge | Screen size preview")
        self.win.geometry("850x570")
        style_native(self.win)
        row = ttk.Frame(self.win, padding=10)
        row.pack(fill="x")
        ttk.Label(row, text="Preview size").pack(side="left")
        self.choice = tk.StringVar(value=SIZES[0])
        box = ttk.Combobox(row, textvariable=self.choice, values=SIZES, width=15)
        box.pack(side="left", padx=8)
        self.width = tk.StringVar(value="1280")
        self.height = tk.StringVar(value="480")
        box.bind("<<ComboboxSelected>>", self.select)
        ttk.Label(row, text="W").pack(side="left")
        ttk.Entry(row, textvariable=self.width, width=6).pack(side="left", padx=4)
        ttk.Label(row, text="H").pack(side="left")
        ttk.Entry(row, textvariable=self.height, width=6).pack(side="left", padx=4)
        ttk.Label(self.win, text="Live scaled preview · LCD output stays on its native resolution").pack()
        self.canvas = tk.Canvas(self.win, bg="#0c0b13", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=12)
        self.item = self.canvas.create_image(0, 0, anchor="center")
        self.status = ttk.Label(self.win, text="")
        self.status.pack(pady=(0,8))
        self.photo = None
        self.update()

    def select(self, event=None):
        w, h = self.choice.get().split(" × ")
        self.width.set(w)
        self.height.set(h)

    def update(self):
        if not self.win.winfo_exists():
            return
        try:
            w, h = int(self.width.get()), int(self.height.get())
            size = preview_size(w, h)
            inputs = getattr(self.studio, "preview_inputs", None)
            if inputs:
                samples, level, metrics, frames, media_frame = inputs
                image = render(self.studio.theme, samples, level, metrics, media=media_frame, size=size,
                               layer_frames=frames)
                max_w, max_h = max(1,self.canvas.winfo_width()-16), max(1,self.canvas.winfo_height()-16)
                image.thumbnail((max_w,max_h), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(image, master=self.win)
                self.canvas.itemconfigure(self.item, image=self.photo)
                self.canvas.coords(self.item, self.canvas.winfo_width()/2, self.canvas.winfo_height()/2)
            self.status.configure(text=f"{w} × {h} · preview render {size[0]} × {size[1]}")
        except (ValueError, tk.TclError):
            self.status.configure(text="Enter valid width and height in pixels.")
        self.win.after(500, self.update)
