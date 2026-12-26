"""Windows notification-area integration. UI calls stay on Tk's own thread."""
from queue import Empty, Queue
from threading import Event, Thread
from PIL import Image, ImageDraw
import sys

def icon_image():
    im=Image.new("RGBA",(64,64),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((3,3,60,60),radius=12,fill="#141420",outline="#7260a4",width=2)
    d.rounded_rectangle((10,15,53,46),radius=5,fill="#0a0c16",outline="#b46cff",width=2)
    for x,h,c in ((16,12,"#b46cff"),(24,19,"#a980ff"),(32,25,"#828fff"),(40,16,"#4bc6ff"),(48,9,"#39d8ff")):
        d.rounded_rectangle((x-2,31-h//2,x+2,31+h//2),radius=2,fill=c)
    d.rectangle((27,47,36,52),fill="#a980ff")
    d.rounded_rectangle((22,51,41,55),radius=2,fill="#a980ff")
    return im

class Tray:
    def __init__(self):
        self.events=Queue()
        self.ready=Event()
        self.stopping=Event()
        self.icon=None
        self.thread=None

    def start(self):
        if sys.platform!="win32":return False
        self.thread=Thread(target=self._run,name="ScreenForgeTray",daemon=True)
        self.thread.start()
        return True

    def _run(self):
        try:
            import pystray
            if self.stopping.is_set():return
            def action(name):
                def enqueue(icon,item):self.events.put((name,""))
                return enqueue
            self.icon=pystray.Icon("ScreenForge",icon_image(),"Screen Forge",
                pystray.Menu(
                    pystray.MenuItem("Open Screen Forge",action("open"),default=True),
                    pystray.MenuItem("Exit Screen Forge",action("exit"))))
            def setup(icon):
                try:
                    if self.stopping.is_set():
                        icon.stop();return
                    icon.visible=True
                    self.ready.set()
                    self.events.put(("ready",""))
                except Exception as exc:
                    self.events.put(("error",str(exc)))
                    icon.stop()
            self.icon.run(setup=setup)
        except Exception as exc:
            self.events.put(("error",str(exc)))
        finally:
            self.ready.clear()
            if not self.stopping.is_set():
                self.events.put(("error","Tray icon stopped."))

    def drain(self):
        while True:
            try:yield self.events.get_nowait()
            except Empty:return

    def stop(self):
        self.stopping.set()
        if self.icon is not None and self.ready.is_set():
            try:self.icon.stop()
            except Exception:pass
