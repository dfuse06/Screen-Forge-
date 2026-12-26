"""Searchable local font picker; preview is drawn by the actual LCD renderer font."""
import tkinter as tk
from threading import Thread
from queue import Queue,Empty
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageDraw,ImageTk,ImageFont
from .fonts import installed_faces,read_face,name_display,load_font
from .window_style import style_native

class FontPicker:
    def __init__(self,parent,callback,name="",path=""):
        self.callback=callback;self.selected_path=path;self.selected_name=name
        self.win=tk.Toplevel(parent);self.win.title("Screen Forge | LCD Fonts")
        self.win.geometry("740x510");self.win.minsize(520,390);self.win.transient(parent)
        self.win.configure(bg="#191925");style_native(self.win)
        shell=ttk.Frame(self.win,padding=14);shell.pack(fill="both",expand=True)
        ttk.Label(shell,text="LCD fonts",font=("Segoe UI",18,"bold")).pack(anchor="w")
        ttk.Label(shell,text="Choose an installed font face or open your own TTF / OTF file.").pack(anchor="w",pady=(0,8))
        self.query=tk.StringVar()
        entry=ttk.Entry(shell,textvariable=self.query);entry.pack(fill="x")
        body=ttk.Frame(shell);body.pack(fill="both",expand=True,pady=8)
        left=ttk.Frame(body);left.pack(side="left",fill="both",expand=True)
        scrollbar=ttk.Scrollbar(left);scrollbar.pack(side="right",fill="y")
        self.list=tk.Listbox(left,bg="#222234",fg="#f3effa",selectbackground="#7847c3",exportselection=False,yscrollcommand=scrollbar.set,relief="flat",font=("Segoe UI",10))
        self.list.pack(fill="both",expand=True);scrollbar.configure(command=self.list.yview)
        self.list.bind("<<ListboxSelect>>",self.select);self.list.bind("<Double-1>",lambda e:self.apply())
        right=ttk.Frame(body,width=315);right.pack(side="left",fill="both",padx=(12,0));right.pack_propagate(False)
        self.status=ttk.Label(right,text="",wraplength=300);self.status.pack(fill="x",pady=4)
        self.preview=tk.Label(right,bg="#080712",bd=0);self.preview.pack(fill="x",pady=5)
        ttk.Label(right,text="Sample appears on the LCD using this exact font face.",wraplength=290).pack(anchor="w",pady=3)
        ttk.Button(right,text="Open TTF / OTF file",command=self.browse).pack(fill="x",pady=4)
        ttk.Button(right,text="Use default",command=self.default).pack(fill="x",pady=4)
        actions=ttk.Frame(shell);actions.pack(fill="x")
        ttk.Button(actions,text="Cancel",command=self.win.destroy).pack(side="right")
        ttk.Button(actions,text="Apply font",style="Primary.TButton",command=self.apply).pack(side="right",padx=6)
        self.faces=();self.matches=[];self.queue=Queue()
        self.query.trace_add("write",lambda *_:self.refresh())
        self.refresh();self.draw_preview();entry.focus_set()
        self.status.configure(text="Finding local fonts…")
        def scan():
            try:self.queue.put(installed_faces())
            except Exception:self.queue.put(())
        Thread(target=scan,daemon=True).start()
        self.win.after(80,self.finish_scan)

    def finish_scan(self):
        try:self.faces=self.queue.get_nowait()
        except Empty:self.win.after(80,self.finish_scan);return
        self.refresh();self.draw_preview()

    def refresh(self):
        q=self.query.get().casefold().strip()
        self.matches=[x for x in self.faces if q in x.label.casefold()]
        self.list.delete(0,"end")
        for f in self.matches:self.list.insert("end",f.label)
        for i,f in enumerate(self.matches):
            if f.path==self.selected_path:self.list.selection_set(i);self.list.see(i);break

    def select(self,event=None):
        sel=self.list.curselection()
        if sel:
            f=self.matches[sel[0]];self.selected_name=f.label;self.selected_path=f.path
            self.draw_preview()

    def browse(self):
        path=filedialog.askopenfilename(parent=self.win,filetypes=[("Font files","*.ttf *.otf")])
        if not path:return
        try:f=read_face(path)
        except (ValueError,OSError) as exc:messagebox.showerror("Font",str(exc),parent=self.win);return
        self.selected_name=f.label;self.selected_path=f.path;self.list.selection_clear(0,"end");self.draw_preview()

    def default(self):
        self.selected_name="";self.selected_path="";self.list.selection_clear(0,"end");self.draw_preview()

    def draw_preview(self):
        from .themes import _font
        im=Image.new("RGB",(310,155),"#080712");d=ImageDraw.Draw(im)
        for text,size,y,color in (("Screen Forge",35,40,"#f5f1ff"),("58°C   1280 × 480",25,88,"#b46cff"),("Aa Bb 012345",20,128,"#4bc6ff")):
            font=load_font(self.selected_path,size) or _font(size)
            while size>8 and d.textlength(text,font=font)>286:
                size-=1;font=load_font(self.selected_path,size) or _font(size)
            d.text((155,y),text,font=font,fill=color,anchor="mm")
        self.photo=ImageTk.PhotoImage(im,master=self.win);self.preview.configure(image=self.photo)
        self.status.configure(text=name_display(self.selected_name,self.selected_path))

    def apply(self):
        self.callback(self.selected_name,self.selected_path);self.win.destroy()
