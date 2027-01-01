"""Screen Forge's independent client for the separately installed TRCC helper."""
import json
from io import BytesIO
from pathlib import Path
from queue import Queue, Empty, Full
from threading import Event, Thread, Lock
import subprocess
import sys
import time
import urllib.request
from urllib.parse import quote
from uuid import uuid4
import re

PORT=8474
ALLOWED={"0402:3922","87cd:70db","0416:5302","0416:5406","0418:5303","0418:5304",
         "87ad:70db","0416:5408","0416:5409"}
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def request(path, data=None, headers=None, timeout=4):
    req=urllib.request.Request(f"http://127.0.0.1:{PORT}{path}",data=data,headers=headers or {})
    with OPENER.open(req,timeout=timeout) as resp:
        return json.loads(resp.read())

def checked(result):
    if not result.get("ok",False):
        raise RuntimeError(result.get("message") or "LCD request failed")
    return result

class LCD:
    def __init__(self,key):
        key=key.strip().lower()
        if key.split("@")[0] not in ALLOWED or not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}(?:@[a-z0-9._:-]+)?",key):
            raise ValueError("Unknown LCD USB device key")
        self.path="/devices/"+quote(key,safe="")

    def connect(self):
        checked(request(self.path+"/connect",b"",timeout=20))
        state=checked(request(self.path+"/state"))
        size=state.get("resolution")
        if (not state.get("connected") or state.get("is_led") or
            not isinstance(size,(tuple,list)) or len(size)!=2 or
            not all(type(x) is int for x in size) or not 64<=size[0]<=4096 or not 64<=size[1]<=4096):
            raise RuntimeError("No verified display resolution")
        return tuple(size)

    def send(self,image):
        out=BytesIO();image.save(out,"PNG",compress_level=1)
        boundary=uuid4().hex
        data=(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="frame.png"\r\nContent-Type: image/png\r\n\r\n').encode()
        data+=out.getvalue()+f"\r\n--{boundary}--\r\n".encode()
        checked(request(self.path+"/display/send-image",data,{"Content-Type":f"multipart/form-data; boundary={boundary}"}))

    def restore(self):
        checked(request(self.path+"/display/restore-theme",b"",timeout=8))

    def disconnect(self):
        checked(request(self.path+"/disconnect",b"",timeout=8))


class Output:
    """Serial, bounded queue: latest frame wins, never block the editor."""
    def __init__(self,root,key,backend="legacy"):
        self.root=Path(root)
        self.key=key
        self.backend=backend
        self.queue=Queue(maxsize=1)
        self.events=Queue()
        self.stop=Event()
        self.size=None
        self.thread=Thread(target=self.run,daemon=True,name="ScreenForgeDisplay")
        self.thread.start()

    def emit(self,status,message):
        self.events.put((status,message))

    def offer(self,image):
        if self.stop.is_set() or self.size is None:return
        try:self.queue.put_nowait(image.copy())
        except Full:
            try:self.queue.get_nowait()
            except Empty:pass
            try:self.queue.put_nowait(image.copy())
            except Full:pass

    def run(self):
        if self.backend=="native":
            self.run_native()
            return
        helper=None
        log=None
        lcd=None
        connected=False
        failure=None
        try:
            exe=self.root/".trcc-venv"/("Scripts/trcc.exe" if sys.platform=="win32" else "bin/trcc")
            # Verify the installed helper version before activating the image upload API.
            helper_python=self.root/".trcc-venv"/("Scripts/python.exe" if sys.platform=="win32" else "bin/python")
            if not exe.exists() or not helper_python.exists():
                raise RuntimeError("Install the optional LCD helper using Setup-LCD.cmd first.")
            flags=0x08000000 if sys.platform=="win32" else 0
            result=subprocess.run([str(helper_python),"-c","from importlib.metadata import version; print(version('trcc-linux'))"],capture_output=True,text=True,timeout=5,creationflags=flags)
            version=re.match(r"^(\d+)\.(\d+)",result.stdout.strip())
            if result.returncode or not version or tuple(map(int,version.groups()))<(9,12):
                raise RuntimeError("The LCD helper requires TRCC 9.12 or newer.")
            try:request("/health",timeout=.5)
            except Exception:pass
            else:raise RuntimeError("Port 8474 is occupied. Close the previous Screen Forge helper.")
            log=open(self.root/"lcd-helper.log","w",encoding="utf-8")
            env=dict(__import__("os").environ)
            env["TRCC_DAEMON"]="0"  # keep ownership in this helper process; no persistent daemon
            helper=subprocess.Popen([str(exe),"api","--host","127.0.0.1","--port",str(PORT)],
                                    cwd=str(self.root),stdout=log,stderr=subprocess.STDOUT,
                                    env=env,creationflags=flags)
            self.emit("connecting","Starting local LCD service...")
            for _ in range(80):
                if self.stop.wait(.25):return
                if helper.poll() is not None:raise RuntimeError("LCD helper exited; check lcd-helper.log.")
                try:request("/health",timeout=.5);break
                except Exception:continue
            else:raise RuntimeError("LCD helper did not start; check lcd-helper.log.")
            if self.stop.is_set():return
            lcd=LCD(self.key)
            self.emit("connecting","Negotiating panel geometry...")
            self.size=lcd.connect()
            connected=True
            self.emit("connected",f"LCD connected · {self.size[0]} × {self.size[1]}")
            while not self.stop.is_set():
                try:frame=self.queue.get(timeout=.25)
                except Empty:continue
                if not self.stop.is_set():lcd.send(frame)
        except Exception as exc:
            failure=str(exc)
            self.emit("error",failure)
        finally:
            self.size=None
            if connected:
                try:lcd.restore()
                except Exception as exc:
                    failure=f"Restore failed: {exc}"
                    self.emit("error",failure)
                try:lcd.disconnect()
                except Exception as exc:
                    failure=f"Disconnect failed: {exc}"
                    self.emit("error",failure)
            if helper is not None:
                try:
                    helper.terminate();helper.wait(timeout=4)
                except (OSError,subprocess.TimeoutExpired):
                    try:helper.kill();helper.wait(timeout=2)
                    except (OSError,subprocess.TimeoutExpired):pass
            if log:log.close()
            self.emit("stopped",failure or "LCD disconnected")

    def run_native(self):
        from .native_lcd import NativeLCD
        lcd=None
        failure=None
        try:
            # Do not take over a panel already controlled by our legacy helper.
            try:request("/health",timeout=.5)
            except Exception:pass
            else:raise RuntimeError("Close the active LCD helper before using native USB.")
            if self.stop.is_set():return
            self.emit("connecting","Opening direct USB LCD...")
            lcd=NativeLCD(self.key)
            self.size=lcd.connect()
            self.emit("connected",f"Native USB connected — {self.size[0]} x {self.size[1]}")
            started=time.monotonic()
            frames=0
            while not self.stop.is_set():
                try:frame=self.queue.get(timeout=.25)
                except Empty:continue
                if not self.stop.is_set():
                    lcd.send(frame)
                    frames+=1
                    now=time.monotonic()
                    if now-started>=2:
                        self.emit("throughput",f"Native USB • {self.size[0]} x {self.size[1]} • {frames/(now-started):.1f} frames/s transferred")
                        started=now
                        frames=0
        except Exception as exc:
            failure=str(exc)
            self.emit("error",failure)
        finally:
            self.size=None
            if lcd is not None:
                try:lcd.disconnect()
                except Exception as exc:
                    failure=f"Native USB release failed: {exc}"
                    self.emit("error",failure)
            self.emit("stopped",failure or "Native USB disconnected (last frame may remain on panel)")
