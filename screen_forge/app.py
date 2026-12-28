"""Native, standalone Screen Forge interface. No Color Forge dependency."""
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk, colorchooser, filedialog, messagebox
from PIL import Image, ImageTk
from .themes import Theme, Media, render, MODES
from .audio import MusicMonitor
from .monitor import Metrics, AUTO_CPU
from .device import Output
from .layers import LayerMedia,preset,responsive_layer
from .size_preview import SizePreview
from .layer_editor import LayerEditor
from .factory import create_factory, set_wallpaper, recolor
from .gallery import Gallery
from .font_picker import FontPicker
from .fonts import name_display
from .window_style import style_native
from .session import Session, device_key
from .history import SensorHistory
from .tray import Tray

ROOT=Path(__file__).resolve().parents[1]
BG="#101019"; PANEL="#191925"; BORDER="#2f2d40"; TEXT="#f3effa"; MUTED="#aca6be"; ACC="#b46cff"

class Studio:
    def __init__(self,root,start_in_tray=False):
        self.root=root
        self.tray=Tray()
        self.start_in_tray=bool(start_in_tray and sys.platform=="win32")
        self.hidden_to_tray=self.start_in_tray
        if self.start_in_tray:root.withdraw()
        root.title("Screen Forge | LCD Studio")
        root.geometry("1120x760")
        root.minsize(900,660)
        root.configure(bg=BG)
        style_native(root)
        self.session=Session()
        self.theme=self.session.load()
        self.media=None
        self.auto_attempts=0
        self.next_session_save=0
        self.restore_notice=self.session.error
        if self.theme.mode=="Media" and self.theme.media:
            try:
                self.media=Media(self.theme.media)
                self.media.frame(0)
            except Exception as exc:
                if self.media:self.media.close()
                self.media=None
                self.restore_notice="Saved media unavailable: "+str(exc)
                self.theme.mode="Solid"
        self.layer_media=LayerMedia()
        self.preview_geometry=None
        self.output=None
        self.audio=MusicMonitor()
        self.metrics=Metrics()
        self.history=SensorHistory()
        self.history_source=None
        self.photo=None
        self.closing=False
        self.frame_time=0
        self.last_render=None
        self.last_error=""
        self.vars={}
        self.style()
        self.build()
        self.sync_from_theme()
        root.protocol("WM_DELETE_WINDOW",self.request_close)
        root.bind("<Unmap>",self.on_unmap,add="+")
        if self.tray.start():
            root.after(100,self.poll_tray)
            if self.start_in_tray:root.after(8000,self.tray_timeout)
        elif self.start_in_tray:self.show_editor()
        if self.restore_notice:self.status.configure(text=self.restore_notice)
        if self.session.audio:
            try:
                self.audio.start()
                self.audio_btn.configure(text="Disable playback audio")
            except Exception as exc:
                self.status.configure(text="Audio restore: "+str(exc))
        if self.session.auto_connect:
            self.auto_attempts=3
            root.after(1500,self.try_auto_connect)
        root.after(30,self.tick)

    def show_editor(self):
        self.hidden_to_tray=False
        self.root.deiconify()
        self.root.lift()
        self.frame_time=0

    def hide_editor(self):
        if not self.tray.ready.is_set():return False
        self.save_session()
        self.hidden_to_tray=True
        self.root.withdraw()
        return True

    def on_unmap(self,event):
        if event.widget is self.root and self.root.state()=="iconic" and not self.closing:
            self.root.after_idle(self.hide_if_minimized)

    def hide_if_minimized(self):
        if not self.closing and self.root.state()=="iconic":
            self.hide_editor()

    def request_close(self):
        if not self.hide_editor():self.close()

    def tray_timeout(self):
        if self.hidden_to_tray and not self.tray.ready.is_set() and not self.closing:
            self.show_editor()
            self.status.configure(text="Tray not available; showing editor.")

    def poll_tray(self):
        if self.closing:return
        for action,message in self.tray.drain():
            if action=="open":self.show_editor()
            elif action=="exit":
                self.close();return
            elif action=="error":
                if self.hidden_to_tray:self.show_editor()
                self.status.configure(text="Tray unavailable: "+message)
        self.root.after(100,self.poll_tray)

    def style(self):
        s=ttk.Style(self.root);s.theme_use("clam")
        s.configure(".",background=PANEL,foreground=TEXT,font=("Segoe UI",10),bordercolor=BORDER)
        s.configure("TFrame",background=PANEL)
        s.configure("TLabel",background=PANEL,foreground=TEXT)
        s.configure("TButton",background="#28263a",foreground=TEXT,borderwidth=0,padding=(10,8))
        s.map("TButton",background=[("active","#41385b"),("disabled","#23232c")],foreground=[("disabled","#686477")])
        s.configure("Primary.TButton",background="#7847c3",foreground="#fff")
        s.map("Primary.TButton",background=[("active","#9858e8"),("disabled","#40334b")])
        s.configure("TCombobox",fieldbackground="#222234",background="#302a43",foreground=TEXT,arrowcolor=TEXT)
        s.map("TCombobox",fieldbackground=[("readonly","#222234")],foreground=[("readonly",TEXT)])
        s.configure("TEntry",fieldbackground="#222234",foreground=TEXT,insertcolor=TEXT,padding=6)
        s.configure("TSpinbox",fieldbackground="#222234",foreground=TEXT,arrowcolor=TEXT)
        s.configure("TCheckbutton",background=PANEL,foreground=TEXT)
        s.map("TCheckbutton",background=[("active",PANEL)])
        s.configure("Horizontal.TScale",background=PANEL,troughcolor="#322b48")

    def label(self,parent,text,size=10,color=TEXT,bold=False,**kw):
        return tk.Label(parent,text=text,bg=kw.pop("bg",PANEL),fg=color,font=("Segoe UI",size,"bold" if bold else "normal"),**kw)

    def build(self):
        header=tk.Frame(self.root,bg=BG);header.pack(fill="x",padx=24,pady=(18,12))
        left=tk.Frame(header,bg=BG);left.pack(side="left")
        self.label(left,"SCREEN FORGE",23,TEXT,True,bg=BG).pack(anchor="w")
        self.label(left,"LCD Studio",10,MUTED,bg=BG).pack(anchor="w")
        self.conn_label=self.label(header,"●  PREVIEW",11,ACC,True,bg=BG);self.conn_label.pack(side="right",padx=8)
        body=tk.Frame(self.root,bg=BG);body.pack(fill="both",expand=True,padx=24)
        nav=tk.Frame(body,bg=PANEL,width=190,highlightbackground=BORDER,highlightthickness=1);nav.pack(side="left",fill="y",padx=(0,12));nav.pack_propagate(False)
        self.label(nav,"EFFECTS",10,MUTED,True).pack(anchor="w",padx=14,pady=(17,10))
        self.mode=tk.StringVar(value=self.theme.mode)
        self.mode_buttons={}
        for name in MODES:
            btn=ttk.Button(nav,text=name,command=lambda n=name:self.select_mode(n))
            btn.pack(fill="x",padx=10,pady=1);self.mode_buttons[name]=btn
        ttk.Button(nav,text="Color Forge cards",command=self.open_card_preset).pack(fill="x",padx=10,pady=2)
        ttk.Separator(nav).pack(fill="x",padx=12,pady=8)
        self.label(nav,"THEMES",10,MUTED,True).pack(anchor="w",padx=14,pady=(0,8))
        ttk.Button(nav,text="Open theme",command=self.load_theme).pack(fill="x",padx=10,pady=3)
        ttk.Button(nav,text="Save theme",command=self.save_theme).pack(fill="x",padx=10,pady=3)
        ttk.Button(nav,text="Export PNG",command=self.export_png).pack(fill="x",padx=10,pady=3)

        center=tk.Frame(body,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);center.pack(side="left",fill="both",expand=True,padx=(0,12))
        top=tk.Frame(center,bg=PANEL);top.pack(fill="x",padx=16,pady=14)
        self.label(top,"Live canvas",13,TEXT,True).pack(side="left")
        self.res_text=self.label(top,"320 × 240",10,MUTED);self.res_text.pack(side="right")
        ttk.Button(top,text="Theme gallery",style="Primary.TButton",command=lambda:Gallery(self)).pack(side="right",padx=10)
        ttk.Button(top,text="Size preview",command=lambda:SizePreview(self)).pack(side="right")
        surround=tk.Frame(center,bg="#0c0b13");surround.pack(fill="both",expand=True,padx=16,pady=(0,12))
        self.preview=tk.Canvas(surround,bg="#0c0b13",highlightthickness=0)
        self.preview.pack(fill="both",expand=True,padx=8,pady=8)
        self.show_outline=tk.BooleanVar(value=False)
        self.preview_item=self.preview.create_image(0,0,anchor="center")
        self.selection_box=self.preview.create_rectangle(0,0,0,0,outline=ACC,width=1,dash=(4,3),state="hidden")
        self.sensor_label=self.label(center,"Waiting for sensors...",9,MUTED)
        self.sensor_label.pack(anchor="w",padx=16,pady=(0,4))
        self.audio_label=self.label(center,"Audio capture is off",10,MUTED);self.audio_label.pack(anchor="w",padx=16,pady=(0,8))
        self.audio_btn=ttk.Button(center,text="Enable playback audio",command=self.toggle_audio)
        self.audio_btn.pack(anchor="w",padx=16,pady=(0,6))
        ttk.Checkbutton(center,text="Show layer editing outline",variable=self.show_outline).pack(anchor="w",padx=16,pady=(0,10))

        right=tk.Frame(body,bg=PANEL,width=300,highlightbackground=BORDER,highlightthickness=1);right.pack(side="right",fill="y");right.pack_propagate(False)
        settings_canvas=tk.Canvas(right,bg=PANEL,highlightthickness=0)
        settings_scroll=ttk.Scrollbar(right,orient="vertical",command=settings_canvas.yview)
        settings_scroll.pack(side="right",fill="y")
        settings_canvas.pack(side="left",fill="both",expand=True)
        settings_canvas.configure(yscrollcommand=settings_scroll.set)
        controls=tk.Frame(settings_canvas,bg=PANEL,padx=15,pady=13)
        controls_window=settings_canvas.create_window(0,0,window=controls,anchor="nw")
        controls.bind("<Configure>",lambda e:settings_canvas.configure(scrollregion=settings_canvas.bbox("all")))
        settings_canvas.bind("<Configure>",lambda e:settings_canvas.itemconfigure(controls_window,width=e.width))
        settings_canvas.bind("<MouseWheel>",lambda e:settings_canvas.yview_scroll(-int(e.delta/120),"units"))
        self.layer_editor=LayerEditor(self,controls)
        self.label(controls,"Theme font",10,MUTED,True).pack(anchor="w")
        self.theme_font_label=self.label(controls,"Default (system)",9,MUTED,wraplength=250,justify="left")
        self.theme_font_label.pack(anchor="w",pady=(1,3))
        ttk.Button(controls,text="Choose theme font",command=self.choose_theme_font).pack(fill="x",pady=(0,9))
        self.settings_title=self.label(controls,"Theme settings",13,TEXT,True)
        self.settings_title.pack(anchor="w",pady=(0,8))
        self.vars["title"]=tk.StringVar()
        self.field(controls,"Display text",ttk.Entry(controls,textvariable=self.vars["title"]))
        self.gauge_fields=tk.Frame(controls,bg=PANEL)
        self.gauge_fields.pack(fill="x")
        for name,label in (("cpu_label","CPU gauge label"),("gpu_label","GPU gauge label"),("ram_label","RAM gauge label")):
            self.vars[name]=tk.StringVar()
            self.field(self.gauge_fields,label,ttk.Entry(self.gauge_fields,textvariable=self.vars[name]))
        self.vars["cpu_temp_source"]=tk.StringVar()
        self.cpu_source_box=ttk.Combobox(controls,textvariable=self.vars["cpu_temp_source"],
            state="readonly",values=(AUTO_CPU,))
        self.field(controls,"CPU temperature source",self.cpu_source_box)
        self.cpu_source_status=self.label(controls,"Waiting for temperature sensors...",9,MUTED,wraplength=250,justify="left")
        self.cpu_source_status.pack(anchor="w",pady=(0,4))
        self.color_row=tk.Frame(controls,bg=PANEL);self.color_row.pack(fill="x",pady=(6,8))
        self.color_buttons={}
        for name,label in (("primary","Primary"),("secondary","Accent"),("background","Background")):
            column=tk.Frame(self.color_row,bg=PANEL);column.pack(side="left",expand=True,fill="x",padx=(0,4))
            self.label(column,label,9,MUTED).pack(anchor="w")
            b=tk.Button(column,text=" ",relief="flat",command=lambda n=name:self.choose_color(n),cursor="hand2")
            b.pack(fill="x",pady=4);self.color_buttons[name]=b
        self.slider(controls,"Brightness","brightness",0,100)
        self.slider(controls,"Audio sensitivity","sensitivity",.25,5)
        self.slider(controls,"Text size","font_size",8,32)
        opts=tk.Frame(controls,bg=PANEL);opts.pack(fill="x",pady=(6,6))
        for name,label in (("fps","FPS"),("rotation","Rotate")):
            f=tk.Frame(opts,bg=PANEL);f.pack(side="left",expand=True,fill="x",padx=(0,6))
            self.label(f,label,9,MUTED).pack(anchor="w")
            self.vars[name]=tk.StringVar()
            vals=("5","10","15") if name=="fps" else ("0","90","180","270")
            ttk.Combobox(f,values=vals,textvariable=self.vars[name],state="readonly",width=8).pack(fill="x")
        row=tk.Frame(controls,bg=PANEL);row.pack(fill="x",pady=2)
        for name,label in (("show_title","Text"),("show_stats","Stats overlay")):
            self.vars[name]=tk.BooleanVar()
            ttk.Checkbutton(row,text=label,variable=self.vars[name]).pack(side="left",padx=(0,7))
        ttk.Button(controls,text="Choose image / GIF / video",command=self.pick_media).pack(fill="x",pady=(5,3))
        ttk.Button(controls,text="Set custom theme wallpaper",command=self.pick_wallpaper).pack(fill="x",pady=(3,3))
        self.media_label=self.label(controls,"No media selected",9,MUTED,wraplength=255,justify="left");self.media_label.pack(anchor="w")
        self.vars["fit"]=tk.StringVar()
        ttk.Combobox(controls,textvariable=self.vars["fit"],values=("cover","contain"),state="readonly").pack(fill="x",pady=(2,8))
        ttk.Separator(controls).pack(fill="x",pady=6)
        self.label(controls,"Physical display",12,TEXT,True).pack(anchor="w",pady=(2,6))
        self.key=tk.StringVar(value=self.session.key)
        self.field(controls,"Device key",ttk.Entry(controls,textvariable=self.key))
        self.auto_connect=tk.BooleanVar(value=self.session.auto_connect)
        ttk.Checkbutton(controls,text="Connect LCD on startup",variable=self.auto_connect,
                        command=self.toggle_auto_connect).pack(anchor="w",pady=4)
        actions=tk.Frame(controls,bg=PANEL);actions.pack(fill="x",pady=5)
        self.connect_btn=ttk.Button(actions,text="Connect LCD",style="Primary.TButton",command=self.connect)
        self.connect_btn.pack(side="left",expand=True,fill="x",padx=(0,5))
        self.stop_btn=ttk.Button(actions,text="Stop",command=self.stop_output,state="disabled");self.stop_btn.pack(side="left")
        self.status=self.label(self.root,"Ready — local preview only",10,MUTED,bg=BG,anchor="w",wraplength=1060)
        self.status.pack(fill="x",padx=24,pady=12)

    def field(self,parent,name,widget):
        self.label(parent,name,9,MUTED).pack(anchor="w",pady=(2,2));widget.pack(fill="x",pady=(0,4))

    def slider(self,parent,label,name,low,high):
        row=tk.Frame(parent,bg=PANEL);row.pack(fill="x")
        self.label(row,label,9,MUTED).pack(side="left")
        val=self.label(row,"",9,MUTED);val.pack(side="right")
        self.vars[name]=tk.DoubleVar()
        def changed(*_):
            v=self.vars[name].get()
            val.configure(text=f"{v:.1f}" if name=="sensitivity" else str(round(v)))
        self.vars[name].trace_add("write",changed)
        ttk.Scale(parent,from_=low,to=high,variable=self.vars[name]).pack(fill="x",pady=(1,7))

    def sync_from_theme(self):
        for name,var in self.vars.items():
            var.set(getattr(self.theme,name))
        self.select_mode(self.theme.mode)
        for name,b in self.color_buttons.items():
            b.configure(bg=getattr(self.theme,name),activebackground=getattr(self.theme,name))
        self.media_label.configure(text=Path(self.theme.media).name if self.theme.media else "No media selected")
        self.theme_font_label.configure(text=name_display(self.theme.font_name,self.theme.font_file))

    def sync_to_theme(self):
        for name,var in self.vars.items():
            v=var.get()
            if name in ("rotation","fps","brightness","font_size"):v=round(float(v))
            if name=="title":
                v=str(v)[:60]
                old=self.theme.title
                if old!=v and self.theme.mode=="Custom":
                    # Update the template title, but respect separately edited text layers.
                    for l in self.theme.layers:
                        if l["kind"]=="Text" and l["label"] in (old,old+" / COLOR FORGE"):
                            l["label"]=v+(" / COLOR FORGE" if l["label"].endswith(" / COLOR FORGE") else "")
                    self.layer_editor.refresh()
            if name in ("cpu_label","gpu_label","ram_label"):v=str(v)[:36]
            setattr(self.theme,name,v)
        self.theme.mode=self.mode.get()

    def select_mode(self,name):
        self.theme.mode=name;self.mode.set(name)
        if name=="Custom":
            self.layer_editor.frame.pack(fill="x",pady=(0,10),before=self.settings_title)
            self.layer_editor.refresh(0 if self.layer_editor.index<0 else None)
        else:
            self.layer_editor.frame.pack_forget()
            self.layer_media.close()
        if name=="Gauges":
            self.gauge_fields.pack(fill="x",before=self.color_row)
        else:
            self.gauge_fields.pack_forget()
        for n,button in self.mode_buttons.items():
            button.configure(style="Primary.TButton" if n==name else "TButton")

    def open_card_preset(self):
        if self.theme.layers and not messagebox.askyesno("Color Forge cards","Replace the current custom layout with Color Forge cards? Save your current theme first if needed.",parent=self.root):return
        self.theme.layers=preset("Color Forge cards")
        self.theme.width,self.theme.height=1280,480
        self.select_mode("Custom")
        self.layer_editor.refresh(1)

    def apply_factory(self,name):
        if self.theme.layers and not messagebox.askyesno("Theme gallery","Replace this custom layout? Save it first if you want to keep it.",parent=self.root):return False
        self.sync_to_theme()
        self.theme=create_factory(name,self.theme)
        self.theme.width,self.theme.height=(self.output.size if self.output and self.output.size else (1280,480))
        if self.media:self.media.close();self.media=None
        self.layer_media.close()
        self.layer_editor.index=-1
        self.sync_from_theme()
        self.layer_editor.refresh(-1)
        self.status.configure(text="Factory theme: "+name)
        return True

    def pick_wallpaper(self):
        if self.theme.mode!="Custom":
            messagebox.showinfo("Wallpaper","Choose a factory theme or Custom canvas first.",parent=self.root);return
        path=filedialog.askopenfilename(parent=self.root,filetypes=[("Media","*.png *.jpg *.jpeg *.webp *.bmp *.gif *.mp4 *.mkv *.mov *.webm *.avi")])
        if path:
            try:
                set_wallpaper(self.theme,path)
                self.layer_media.close();self.layer_editor.refresh(0)
                self.status.configure(text="Wallpaper: "+Path(path).name)
            except Exception as exc:messagebox.showerror("Wallpaper",str(exc),parent=self.root)

    def choose_theme_font(self):
        FontPicker(self.root,self.set_theme_font,self.theme.font_name,self.theme.font_file)

    def set_theme_font(self,name,path):
        self.theme.font_name=name;self.theme.font_file=path
        self.theme_font_label.configure(text=name_display(name,path))
        if self.theme.mode=="Custom":self.layer_editor.refresh()
        self.status.configure(text="Theme font: "+name_display(name,path))

    def choose_color(self,name):
        _,color=colorchooser.askcolor(color=getattr(self.theme,name),parent=self.root)
        if color:
            old=getattr(self.theme,name)
            setattr(self.theme,name,color)
            if name in ("primary","secondary") and self.theme.mode=="Custom":
                recolor(self.theme,old,color);self.layer_editor.refresh()
            self.color_buttons[name].configure(bg=color,activebackground=color)

    def toggle_audio(self):
        if self.audio.thread and self.audio.thread.is_alive():
            self.audio.close()
            self.audio_btn.configure(text="Enable playback audio")
        else:
            try:self.audio.start()
            except Exception as exc:
                messagebox.showerror("Playback audio",str(exc),parent=self.root);return
            self.audio_btn.configure(text="Disable playback audio")

    def pick_media(self):
        path=filedialog.askopenfilename(filetypes=[("Media","*.png *.jpg *.jpeg *.webp *.bmp *.gif *.mp4 *.mkv *.mov *.webm *.avi"),("All files","*.*")])
        if path:
            try:self.open_media(path)
            except Exception as exc:messagebox.showerror("Media",str(exc),parent=self.root)

    def open_media(self,path):
        new=Media(path)
        try:new.frame(0)
        except Exception:
            new.close();raise
        if self.media:self.media.close()
        self.media=new
        self.theme.media=path
        self.media_label.configure(text=Path(path).name)
        self.select_mode("Media")

    def load_theme(self):
        path=filedialog.askopenfilename(filetypes=[("Screen Forge theme","*.json")])
        if path:self.load_theme_path(path)

    def load_theme_path(self,path):
        try:
            t=Theme.load(path)
            if t.media and t.mode=="Media":self.open_media(t.media)
            else:
                if self.media:self.media.close()
                self.media=None
            self.layer_media.close()
            self.theme=t;self.sync_from_theme()
            self.status.configure(text="Theme loaded: "+Path(path).name)
            return True
        except Exception as exc:
            messagebox.showerror("Theme",str(exc),parent=self.root);return False

    def save_theme(self):
        path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Screen Forge theme","*.json")])
        if path:
            try:self.sync_to_theme();self.theme.save(path);self.status.configure(text="Theme saved: "+Path(path).name)
            except Exception as exc:messagebox.showerror("Theme",str(exc),parent=self.root)

    def export_png(self):
        if self.last_render is None:return
        path=filedialog.asksaveasfilename(defaultextension=".png",filetypes=[("PNG image","*.png")])
        if path:
            try:self.last_render.rotate(self.theme.rotation,expand=True).save(path);self.status.configure(text="Exported: "+Path(path).name)
            except Exception as exc:messagebox.showerror("Export",str(exc),parent=self.root)

    def save_session(self):
        try:
            self.sync_to_theme()
            self.session.save(self.theme,self.key.get(),self.auto_connect.get(),
                              bool(self.audio.thread and self.audio.thread.is_alive()))
        except Exception as exc:
            self.status.configure(text="Session save: "+str(exc))

    def toggle_auto_connect(self):
        if self.auto_connect.get():
            if not messagebox.askyesno("Automatic LCD connection",
                    "Screen Forge will connect to this LCD when it opens. "
                    "Disable official Thermalright TRCC startup and close TRCC before using this option. "
                    "Screen Forge will not close other apps. Enable automatic connection?",parent=self.root):
                self.auto_connect.set(False)
            elif self.output is None:
                self.auto_attempts=3
                self.try_auto_connect()
        else:
            self.auto_attempts=0
        self.save_session()

    def try_auto_connect(self):
        if self.closing or self.output or not self.auto_connect.get() or not self.auto_attempts:return
        if device_key(self.key.get())!=self.key.get():
            self.auto_attempts=0
            self.status.configure(text="Invalid LCD device key; automatic connection skipped.")
            return
        self.auto_attempts-=1
        self.start_output()

    def connect(self):
        if self.output:return
        if not messagebox.askyesno("Connect LCD","Close the official Thermalright TRCC application (including tray) before continuing. Screen Forge will temporarily take over the LCD. No firmware flashing or driver changes. Continue?",parent=self.root):return
        self.auto_attempts=0
        self.start_output()

    def start_output(self):
        if self.output or self.closing:return
        self.save_session()
        self.output=Output(ROOT,self.key.get())
        self.connect_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.conn_label.configure(text="●  CONNECTING",fg="#f4c66d")

    def stop_output(self):
        self.auto_attempts=0
        if self.output:
            self.output.stop.set()
            self.stop_btn.configure(state="disabled")
            self.status.configure(text="Stopping LCD output...")

    def tick(self):
        if self.output:
            while not self.output.events.empty():
                state,msg=self.output.events.get_nowait()
                self.status.configure(text=msg)
                if state=="connected":
                    self.auto_attempts=0
                    self.conn_label.configure(text="●  LCD CONNECTED",fg="#57eac0")
                if state=="error":self.conn_label.configure(text="●  LCD ERROR",fg="#ff817b")
                if state=="stopped":
                    self.conn_label.configure(text="●  PREVIEW",fg=ACC)
                    self.connect_btn.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
            if not self.output.thread.is_alive():
                self.output=None
                if self.auto_attempts and not self.closing and self.auto_connect.get():
                    self.status.configure(text=f"LCD unavailable; retrying in 5s ({self.auto_attempts} attempts left)")
                    self.root.after(5000,self.try_auto_connect)
        if self.closing:
            if self.output is None:
                self.audio.close();self.metrics.close()
                if self.media:self.media.close()
                self.layer_media.close()
                self.tray.stop()
                self.root.destroy();return
            self.root.after(50,self.tick);return
        try:
            self.sync_to_theme()
            if time.monotonic()>=self.next_session_save:
                self.save_session()
                self.next_session_save=time.monotonic()+2
            samples,level=self.audio.visual_snapshot()
            state=self.audio.status()
            self.audio_label.configure(text=state.get("error") or ("Playback: "+str(state.get("source") or "connecting") if state["active"] else "Audio capture is off"))
            size=(self.output.size if self.output and self.output.size else (self.theme.width,self.theme.height))
            self.res_text.configure(text=f"{size[0]} × {size[1]}")
            now=time.monotonic()
            if now-self.frame_time >= 1/max(1,self.theme.fps):
                media_frame=self.media.frame() if self.media and self.theme.mode=="Media" else None
                selection=self.theme.cpu_temp_source or AUTO_CPU
                candidates=self.metrics.temperature_sources()
                options=[AUTO_CPU]+list(candidates)
                if selection not in options:options.append(selection)
                if tuple(self.cpu_source_box["values"])!=tuple(options):
                    self.cpu_source_box.configure(values=options)
                valid_count=sum(1 for x in candidates.values() if x.get("value") is not None)
                selected=candidates.get(selection,{}).get("value")
                if selection!=AUTO_CPU:
                    detail=f"Selected: {selected:.0f}°C" if selected is not None else "Selected: unavailable"
                else:
                    detail="Automatic CPU package/die selection"
                self.cpu_source_status.configure(text=f"{detail} · {valid_count}/{len(candidates)} readable")
                metrics=self.metrics.snapshot(selection)
                if selection!=self.history_source:
                    self.history.reset();self.history_source=selection
                self.history.sample(metrics,now)
                metrics["history"]=self.history.snapshot()
                metrics["history_capacity"]=self.history.capacity
                self.sensor_label.configure(text=self.metrics.status(selection))
                layer_frames=self.layer_media.frames(self.theme.layers) if self.theme.mode=="Custom" else None
                self.preview_inputs=(samples,level,metrics,layer_frames,media_frame)
                self.last_render=render(self.theme,samples,level,metrics,media_frame,size,layer_frames=layer_frames,animation_time=now)
                if self.output and self.output.size:self.output.offer(self.last_render)
                if not self.hidden_to_tray:
                    max_w=max(1,self.preview.winfo_width()-24);max_h=max(1,self.preview.winfo_height()-24)
                    display=self.last_render.rotate(self.theme.rotation,expand=True);display.thumbnail((max_w,max_h),Image.Resampling.LANCZOS)
                    # Scale a small panel for a usable, pixel-accurate aspect preview.
                    factor=min(max_w/display.width,max_h/display.height)
                    if factor>1:display=display.resize((round(display.width*factor),round(display.height*factor)),Image.Resampling.NEAREST)
                    self.preview_geometry=((self.preview.winfo_width()-display.width)/2,(self.preview.winfo_height()-display.height)/2,display.width,display.height)
                    self.photo=ImageTk.PhotoImage(display)
                    self.preview.coords(self.preview_item,self.preview.winfo_width()/2,self.preview.winfo_height()/2)
                    self.preview.itemconfigure(self.preview_item,image=self.photo)
                    chosen=self.layer_editor.current() if self.theme.mode=="Custom" else None
                    if chosen and chosen["visible"] and (self.show_outline.get() or self.layer_editor.drag is not None):
                        px,py,pw,ph=self.preview_geometry
                        chosen=responsive_layer(chosen,pw,ph)
                        self.preview.coords(self.selection_box,px+pw*chosen["x"]/100,py+ph*chosen["y"]/100,px+pw*(chosen["x"]+chosen["w"])/100,py+ph*(chosen["y"]+chosen["h"])/100)
                        self.preview.itemconfigure(self.selection_box,state="normal")
                    else:self.preview.itemconfigure(self.selection_box,state="hidden")
                self.frame_time=now;self.last_error=""
        except Exception as exc:
            if self.last_error!=str(exc):self.last_error=str(exc);self.status.configure(text="Preview error: "+str(exc))
        self.root.after(30,self.tick)

    def close(self):
        if self.closing:return
        self.save_session()
        self.closing=True
        self.stop_output()

def main():
    handle=None
    if sys.platform=="win32":
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.CreateMutexW.argtypes=(ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR)
        kernel.CreateMutexW.restype=wintypes.HANDLE
        kernel.CloseHandle.argtypes=(wintypes.HANDLE,)
        kernel.CloseHandle.restype=wintypes.BOOL
        handle=kernel.CreateMutexW(None,False,r"Local\ScreenForgeLCDStudio")
        if not handle:raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error()==183:
            kernel.CloseHandle(handle)
            return
    try:
        root=tk.Tk();Studio(root,start_in_tray="--tray" in sys.argv[1:]);root.mainloop()
    finally:
        if handle:kernel.CloseHandle(handle)

