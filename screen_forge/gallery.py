"""Local theme browser; thumbnails use clearly identified sample data."""
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from .factory import THEME_CATEGORIES, factory_themes, create_factory, personal_dir
from .themes import Theme, render
from .layers import LayerMedia
from .window_style import style_native

SAMPLE={"cpu":24,"gpu":37,"ram":34,"cpu_temp":58,"gpu_temp":41,"history_capacity":60,
        "fps":165,"gpu_fan":1350,"frame_ms":6.1,"host_ping":24,"gpu_hotspot":68,"vram":63,"gpu_power":215,
        "history":{"cpu_temp":[58+9*math.sin(i*.31)+4*math.cos(i*.67) for i in range(60)],
                   "gpu_temp":[41+5*math.sin(i*.27+1) for i in range(60)]}}
WAVE=[(.12+.45*math.sin(i*.031)**2)*math.sin(i*.15) for i in range(320)]

class Gallery:
    def __init__(self,studio):
        self.studio=studio
        self.win=tk.Toplevel(studio.root);self.win.title("Screen Forge | Theme Gallery")
        self.win.geometry("980x650");self.win.minsize(620,480)
        self.win.transient(studio.root);style_native(self.win)
        self.photos={};self.cards={};self.columns=2
        header=ttk.Frame(self.win,padding=(16,12));header.pack(fill="x")
        ttk.Label(header,text="Theme gallery",font=("Segoe UI",18,"bold")).pack(side="left")
        ttk.Label(header,text="Thumbnails use sample readings").pack(side="right")
        tabs=ttk.Notebook(self.win);tabs.pack(fill="both",expand=True,padx=14,pady=(0,14))
        factory=ttk.Frame(tabs);mine=ttk.Frame(tabs);tabs.add(factory,text="Factory themes");tabs.add(mine,text="My Themes")
        sidebar=ttk.Frame(factory,padding=(12,12));sidebar.pack(side="left",fill="y")
        ttk.Label(sidebar,text="Categories",font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(0,8))
        self.category=tk.StringVar(master=self.win,value="All themes")
        for category in ("All themes",*THEME_CATEGORIES):
            ttk.Radiobutton(sidebar,text=category,value=category,variable=self.category,
                            command=self.filter_themes).pack(anchor="w",fill="x",pady=5)
        ttk.Separator(factory,orient="vertical").pack(side="left",fill="y")
        content=ttk.Frame(factory);content.pack(side="left",fill="both",expand=True)
        host=tk.Canvas(content,bg="#14141e",highlightthickness=0)
        self.host=host
        scroll=ttk.Scrollbar(content,orient="vertical",command=host.yview);scroll.pack(side="right",fill="y")
        host.pack(fill="both",expand=True);host.configure(yscrollcommand=scroll.set)
        grid=ttk.Frame(host,padding=8);window=host.create_window(0,0,window=grid,anchor="nw")
        self.grid=grid
        grid.bind("<Configure>",lambda e:host.configure(scrollregion=host.bbox("all")))
        def resize(e):
            host.itemconfigure(window,width=e.width)
            columns=2 if e.width>=680 else 1
            if columns!=self.columns:
                self.columns=columns
                self.layout_cards()
        host.bind("<Configure>",resize)
        def scrollwheel(e):
            if host.winfo_ismapped():host.yview_scroll(-1 if e.delta>0 else 1,"units")
        self.win.bind("<MouseWheel>",scrollwheel)
        self.filter_themes()
        self.list=tk.Listbox(mine,bg="#222234",fg="#f3effa",selectbackground="#7847c3",font=("Segoe UI",11))
        self.list.pack(fill="both",expand=True,padx=12,pady=12)
        self.list.bind("<Double-1>",lambda e:self.load_saved())
        row=ttk.Frame(mine,padding=10);row.pack(fill="x")
        ttk.Button(row,text="Save current to My Themes",command=self.save_current).pack(side="left",padx=4)
        ttk.Button(row,text="Load selected",command=self.load_saved).pack(side="left",padx=4)
        ttk.Button(row,text="Refresh",command=self.refresh).pack(side="left",padx=4)
        self.refresh()

    def filter_themes(self):
        for p in factory_themes(self.category.get()):
            if p.name in self.cards:continue
            card=ttk.Frame(self.grid,padding=8)
            t=create_factory(p.name,Theme(title="SCREEN FORGE",width=1280,height=480))
            media=LayerMedia()
            try:
                im=render(t,WAVE,.65,SAMPLE,size=(640,240),animation_time=1.2,layer_frames=media.frames(t.layers))
            finally:media.close()
            im.thumbnail((300,113),Image.Resampling.LANCZOS)
            photo=ImageTk.PhotoImage(im,master=self.win);self.photos[p.name]=photo
            ttk.Button(card,image=photo,command=lambda name=p.name:self.apply(name)).pack(fill="x")
            ttk.Label(card,text=p.name,font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(5,1))
            ttk.Label(card,text=p.description,wraplength=295).pack(anchor="w")
            ttk.Button(card,text="Use theme",command=lambda name=p.name:self.apply(name)).pack(fill="x",pady=(4,2))
            self.cards[p.name]=card
        self.layout_cards()
        self.host.yview_moveto(0)

    def layout_cards(self):
        for card in self.cards.values():card.grid_remove()
        for col in range(2):
            self.grid.columnconfigure(col,weight=1 if col<self.columns else 0,
                                      uniform="themes" if col<self.columns else "")
        for i,p in enumerate(factory_themes(self.category.get())):
            if p.name in self.cards:
                self.cards[p.name].grid(row=i//self.columns,column=i%self.columns,
                                        sticky="nsew",padx=5,pady=5)

    def apply(self,name):
        if self.studio.apply_factory(name):self.win.destroy()

    def refresh(self):
        self.paths=sorted(personal_dir().glob("*.json"),key=lambda p:p.name.lower())
        self.list.delete(0,"end")
        for p in self.paths:self.list.insert("end",p.stem)

    def save_current(self):
        root=personal_dir()
        try:root.mkdir(parents=True,exist_ok=True)
        except OSError as exc:messagebox.showerror("My Themes",str(exc),parent=self.win);return
        p=filedialog.asksaveasfilename(parent=self.win,initialdir=str(root),defaultextension=".json",filetypes=[("Screen Forge theme","*.json")])
        if not p:return
        try:
            self.studio.sync_to_theme();self.studio.theme.save(p);self.refresh()
        except Exception as exc:messagebox.showerror("My Themes",str(exc),parent=self.win)

    def load_saved(self):
        selected=self.list.curselection()
        if selected and self.studio.load_theme_path(self.paths[selected[0]]):self.win.destroy()
