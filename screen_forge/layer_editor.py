"""Tk layer stack, inspector, and mouse positioning for the Custom canvas."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, colorchooser, messagebox
from .font_picker import FontPicker
from .fonts import name_display
from .wallpaper import FIT_MODES
from .layers import KINDS,EFFECTS,METRICS,DEVICES,FONTS,MAX_LAYERS,new_layer,validate_layer,preset,responsive_layer


class LayerEditor:
    def __init__(self,studio,parent):
        self.studio=studio;self.frame=ttk.Frame(parent);self.index=-1;self.busy=False;self.drag=None
        f=self.frame
        ttk.Label(f,text="Custom canvas",font=("Segoe UI",13,"bold")).pack(anchor="w")
        self.preset_var=tk.StringVar(value="Color Forge cards")
        ttk.Combobox(f,textvariable=self.preset_var,values=("Color Forge cards","DFUSE gauges","Music studio"),state="readonly").pack(fill="x",pady=(6,3))
        ttk.Button(f,text="Load canvas preset",command=self.load_preset).pack(fill="x")
        ttk.Label(f,text="Layers (top = foreground)").pack(anchor="w",pady=(9,3))
        self.list=tk.Listbox(f,height=5,bg="#222234",fg="#f3effa",selectbackground="#7847c3",selectforeground="white",exportselection=False,relief="flat",activestyle="none")
        self.list.pack(fill="x");self.list.bind("<<ListboxSelect>>",self.select)
        row=ttk.Frame(f);row.pack(fill="x",pady=3)
        for title,cmd in (("Up",lambda:self.move(1)),("Down",lambda:self.move(-1)),("Delete",self.remove)):
            ttk.Button(row,text=title,command=cmd).pack(side="left",fill="x",expand=True)
        self.kind=tk.StringVar(value="Color Forge card")
        ttk.Combobox(f,textvariable=self.kind,values=KINDS,state="readonly").pack(fill="x",pady=(4,2))
        ttk.Button(f,text="+ Add layer",command=self.add).pack(fill="x")
        self.props=ttk.Frame(f);self.props.pack(fill="x",pady=(9,0));self.vars={}
        def field(name,label,values=None):
            ttk.Label(self.props,text=label).pack(anchor="w",pady=(4,0));v=tk.StringVar();self.vars[name]=v
            w=ttk.Combobox(self.props,textvariable=v,values=values,state="readonly") if values else ttk.Entry(self.props,textvariable=v)
            w.pack(fill="x");w.bind("<<ComboboxSelected>>",self.apply);w.bind("<Return>",self.apply);w.bind("<FocusOut>",self.apply)
        field("label","Layer label")
        grid=ttk.Frame(self.props);grid.pack(fill="x",pady=5)
        for i,(name,label) in enumerate((("x","X %"),("y","Y %"),("w","Width %"),("h","Height %"))):
            cell=ttk.Frame(grid);cell.grid(row=i//2,column=i%2,sticky="ew",padx=2);grid.columnconfigure(i%2,weight=1)
            ttk.Label(cell,text=label).pack(anchor="w");v=tk.StringVar();self.vars[name]=v;e=ttk.Entry(cell,textvariable=v,width=8);e.pack(fill="x");e.bind("<Return>",self.apply);e.bind("<FocusOut>",self.apply)
        field("opacity","Opacity %")
        field("font","Font fallback",FONTS);field("font_scale","Text scale %")
        self.font_label=ttk.Label(self.props,text="Inherit theme font",wraplength=240);self.font_label.pack(anchor="w",pady=(3,0))
        ttk.Button(self.props,text="Choose layer font",command=self.pick_font).pack(fill="x",pady=2)
        ttk.Button(self.props,text="Inherit theme font",command=self.reset_font).pack(fill="x",pady=2)
        self.color=tk.Button(self.props,text="Layer color",command=self.pick_color,relief="flat");self.color.pack(fill="x",pady=5)
        field("effect","Animation",EFFECTS);field("metric","Gauge source",METRICS);field("device","Card hardware",DEVICES);field("source","Card source label")
        field("fit","Media fit",FIT_MODES)
        field("focus_x","Horizontal focus %")
        field("focus_y","Vertical focus %")
        self.media_label=ttk.Label(self.props,text="",wraplength=240);self.media_label.pack(anchor="w")
        ttk.Button(self.props,text="Choose layer image / GIF / video",command=self.pick_file).pack(fill="x",pady=2)
        for name,label in (("audio","Audio reactive"),("visible","Visible")):
            self.vars[name]=tk.BooleanVar();ttk.Checkbutton(self.props,text=label,variable=self.vars[name],command=self.apply).pack(anchor="w")
        ttk.Button(self.props,text="Apply layer settings",command=self.apply).pack(fill="x",pady=4)
        ttk.Label(f,text="Drag on the LCD preview to reposition. Card animations are local previews, not live RGB device control.",wraplength=245).pack(anchor="w",pady=5)
        studio.root.bind("<Escape>",self.deselect,add="+")
        studio.preview.bind("<Button-1>",self.press);studio.preview.bind("<B1-Motion>",self.motion);studio.preview.bind("<ButtonRelease-1>",self.release)

    @property
    def layers(self):return self.studio.theme.layers

    def current(self):return self.layers[self.index] if 0<=self.index<len(self.layers) else None

    def refresh(self,index=None):
        if index is not None:self.index=index
        self.index=min(self.index,len(self.layers)-1);self.busy=True
        self.list.delete(0,"end")
        for l in reversed(self.layers):self.list.insert("end",("" if l["visible"] else "[Hidden] ")+l["label"]+"  /  "+l["kind"])
        l=self.current()
        if l is not None:
            self.list.selection_set(len(self.layers)-1-self.index)
            for k,v in self.vars.items():v.set(round(l[k],2) if k in ("x","y","w","h","opacity","font_scale") else l[k])
            self.font_label.configure(text=name_display(l["font_name"],l["font_file"]) if l["font_file"] else ("Inherit theme font" if l["font"]=="Default" else l["font"]))
            self.color.configure(bg=l["color"],activebackground=l["color"]);self.media_label.configure(text=Path(l["path"]).name if l["path"] else "No layer media selected")
            self.props.pack(fill="x",pady=(9,0),before=self.frame.winfo_children()[-1])
        else:self.props.pack_forget()
        self.busy=False

    def select(self,event=None):
        if self.busy:return
        if self.list.curselection():self.refresh(len(self.layers)-1-self.list.curselection()[0])

    def apply(self,event=None):
        if self.busy or self.current() is None:return
        l=self.current();raw=dict(l)
        try:
            for name,v in self.vars.items():raw[name]=v.get()
            checked=validate_layer(raw)
            if any(checked[k]!=l[k] for k in ("x","y","w","h")):checked["layout_role"]=""
            if checked!=l:l.update(checked)
        except (ValueError,TypeError,tk.TclError):return
        self.refresh()

    def load_preset(self):
        if self.layers and not messagebox.askyesno("Load preset","Replace the current custom canvas? Save your theme first if needed.",parent=self.studio.root):return
        self.studio.theme.layers=preset(self.preset_var.get());self.refresh(len(self.layers)-1)

    def add(self):
        if len(self.layers)>=MAX_LAYERS:return
        kind=self.kind.get();p=""
        if kind=="Media":
            p=filedialog.askopenfilename(parent=self.studio.root,filetypes=[("Media","*.png *.jpg *.jpeg *.webp *.gif *.bmp *.mp4 *.mov *.mkv *.webm *.avi"),("All files","*.*")])
            if not p:return
        self.layers.append(new_layer(kind,self.studio.theme.primary,path=p,label=Path(p).stem if p else kind));self.refresh(len(self.layers)-1)

    def remove(self):
        if self.current() is not None:self.layers.pop(self.index);self.refresh(min(self.index,len(self.layers)-1))

    def move(self,delta):
        i=self.index;j=i+delta
        if 0<=i<len(self.layers) and 0<=j<len(self.layers):self.layers[i],self.layers[j]=self.layers[j],self.layers[i];self.refresh(j)

    def pick_font(self):
        l=self.current()
        if l is None:return
        # Capture the object so switching layers before applying doesn't change the target.
        index=self.index
        def selected(name,path):
            if index>=len(self.layers) or self.layers[index] is not l:
                messagebox.showinfo("Layer font","Layer changed. Select it again before choosing a font.",parent=self.studio.root);return
            l["font_file"]=path;l["font_name"]=name
            if not path:l["font"]="Default"
            self.refresh(index)
        FontPicker(self.studio.root,selected,l["font_name"],l["font_file"])

    def reset_font(self):
        l=self.current()
        if l is not None:
            l["font_file"]="";l["font_name"]="";l["font"]="Default";self.refresh()

    def pick_color(self):
        if self.current() is None:return
        _,c=colorchooser.askcolor(color=self.current()["color"],parent=self.studio.root)
        if c:self.current()["color"]=c;self.refresh()

    def pick_file(self):
        if self.current() is None or self.current()["kind"]!="Media":return
        p=filedialog.askopenfilename(parent=self.studio.root)
        if p:self.current()["path"]=p;self.refresh()

    def deselect(self,event=None):
        self.drag=None;self.refresh(-1)

    def coords(self,event):
        geom=getattr(self.studio,"preview_geometry",None)
        if not geom:return None
        x,y,w,h=geom
        if not w or not h:return None
        return (100*(event.x-x)/w,100*(event.y-y)/h)

    def press(self,event):
        if self.studio.theme.mode!="Custom":return
        p=self.coords(event)
        if not p:return
        x,y=p
        for i in range(len(self.layers)-1,-1,-1):
            l=self.layers[i]
            _,_,pw,ph=self.studio.preview_geometry
            shown=responsive_layer(l,pw,ph)
            if shown["visible"] and shown["x"]<=x<=shown["x"]+shown["w"] and shown["y"]<=y<=shown["y"]+shown["h"]:
                if shown is not l:
                    for k in ("x","y","w","h"):l[k]=shown[k]
                    l["layout_role"]=""
                self.refresh(i);self.drag=(x-l["x"],y-l["y"]);return
        self.deselect()

    def motion(self,event):
        if self.drag is None or self.studio.theme.mode!="Custom" or self.current() is None:return
        p=self.coords(event)
        if not p:return
        l=self.current();l["x"]=max(0,min(100-l["w"],p[0]-self.drag[0]));l["y"]=max(0,min(100-l["h"],p[1]-self.drag[1]));self.vars["x"].set(round(l["x"],2));self.vars["y"].set(round(l["y"],2))

    def release(self,event):self.drag=None
