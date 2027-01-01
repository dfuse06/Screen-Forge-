"""Read-only gaming telemetry using an installed PresentMon console executable.

Only runs while gaming telemetry is requested. No game injection, driver tuning,
external download, or guessed game-server latency.
"""
import csv
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time

import psutil

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_GAME=""
DEFAULT_PING_HOST="1.1.1.1"
GAMING_LCD_FPS=5
NON_GAME_PROCESSES=frozenset(("explorer.exe","dwm.exe","searchhost.exe","startmenuexperiencehost.exe",
    "shellexperiencehost.exe","applicationframehost.exe","taskmgr.exe","lockapp.exe",
    "chrome.exe","msedge.exe","firefox.exe","brave.exe","opera.exe","vivaldi.exe",
    "steam.exe","steamwebhelper.exe","epicgameslauncher.exe","battle.net.exe","eadesktop.exe",
    "discord.exe","spotify.exe","obs64.exe","code.exe","codex.exe","chatgpt.exe",
    "python.exe","pythonw.exe","powershell.exe","pwsh.exe","windowsterminal.exe",
    "radeonsoftware.exe","notepad.exe","vlc.exe","mpv.exe"))


def experimental_fps_enabled():
    """Avoid starting any ETW session during normal operation until validated."""
    return os.environ.get("SCREEN_FORGE_EXPERIMENTAL_FPS","")=="1"


def lcd_frame_rate(requested, gaming_active):
    return min(requested,GAMING_LCD_FPS) if gaming_active else requested


def presentmon_path():
    candidates=(os.environ.get("SCREEN_FORGE_PRESENTMON"),
                str(Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"AMD/CNext/CNext/PresentMon-x64.exe"),
                str(ROOT/"vendor/presentmon/PresentMon-x64.exe"),
                shutil.which("PresentMon.exe"),shutil.which("PresentMon-x64.exe"))
    return next((str(Path(p)) for p in candidates if p and Path(p).is_file()),None)


def frame_metrics(output, pid):
    """Use one swap chain, not aggregate presents across menus/overlays."""
    rows={}
    header=None
    for line in io.StringIO(output):
        try:parts=next(csv.reader([line]))
        except (csv.Error,StopIteration):continue
        if "ProcessID" in parts and "MsBetweenPresents" in parts:
            header=parts;continue
        if not header or len(parts)!=len(header):continue
        row=dict(zip(header,parts))
        try:
            if int(row["ProcessID"])!=pid:continue
            ms=float(row["MsBetweenPresents"])
        except (KeyError,ValueError,TypeError):continue
        if not math.isfinite(ms) or not 0<ms<=5000:continue
        chain=row.get("SwapChainAddress")
        if not chain:continue
        rows.setdefault(chain,[]).append(ms)
    samples=max(rows.values(),key=len,default=[])
    if len(samples)<5:return {}
    mean=sum(samples)/len(samples)
    result={"fps":1000/mean,"frame_ms":mean}
    if len(samples)>=100:
        count=math.ceil(len(samples)*.01)
        slowest=sorted(samples,reverse=True)[:count]
        result["fps_low"]=1000/(sum(slowest)/count)
    return result


def command(exe,pid,seconds=3):
    target=["--process_id",str(pid)] if pid is not None else []
    return [exe,*target,"--output_stdout","--no_console_stats",
            "--v1_metrics","--no_track_input","--timed",str(seconds),"--terminate_after_timed",
            "--session_name",f"ScreenForge-{os.getpid()}"]


def find_game(name):
    for proc in psutil.process_iter(["pid","name"]):
        try:
            if (proc.info["name"] or "").casefold()==name.casefold():return proc.info["pid"]
        except (psutil.Error,KeyError):continue
    return None


def game_window(name, client, monitor, path="", borderless=False):
    """Identify likely game windows, including borderless and known library installs."""
    if not name or name.casefold() in NON_GAME_PROCESSES:return False
    x1,y1,x2,y2=client;mx1,my1,mx2,my2=monitor
    if x2-x1<320 or y2-y1<200:return False
    path=path.replace("\\","/").casefold()
    if any(part in path for part in ("/steamapps/common/","/xboxgames/","/epic games/")):
        return True
    width,height=mx2-mx1,my2-my1
    if width<=0 or height<=0:return False
    # Allow a visible taskbar when a borderless game is behind another window.
    coverage=.94 if borderless else .98
    return (min(x2,mx2)-max(x1,mx1)>=width*coverage and
            min(y2,my2)-max(y1,my1)>=height*coverage)


def window_game(foreground_only):
    if sys.platform!="win32":return None
    import ctypes
    from ctypes import wintypes as w
    class MonitorInfo(ctypes.Structure):
        _fields_=[("cbSize",w.DWORD),("rcMonitor",w.RECT),("rcWork",w.RECT),("dwFlags",w.DWORD)]
    user=ctypes.windll.user32
    user.GetForegroundWindow.restype=w.HWND
    user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
    user.GetClientRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
    user.ClientToScreen.argtypes=[w.HWND,ctypes.POINTER(w.POINT)]
    user.MonitorFromWindow.argtypes=[w.HWND,w.DWORD]
    user.MonitorFromWindow.restype=w.HMONITOR
    user.GetMonitorInfoW.argtypes=[w.HMONITOR,ctypes.POINTER(MonitorInfo)]
    user.IsWindowVisible.argtypes=[w.HWND]
    user.IsIconic.argtypes=[w.HWND]
    user.GetWindowLongW.argtypes=[w.HWND,ctypes.c_int]
    user.GetWindowLongW.restype=w.LONG

    def inspect(hwnd):
        if not hwnd or not user.IsWindowVisible(hwnd) or user.IsIconic(hwnd):return None
        pid=w.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if not pid.value or pid.value==os.getpid():return None
        try:
            proc=psutil.Process(pid.value);name=proc.name()
            try:path=proc.exe()
            except psutil.Error:path=""
        except psutil.Error:return None
        if not name or name.casefold() in NON_GAME_PROCESSES:return None
        rect=w.RECT();pt=w.POINT(0,0)
        info=MonitorInfo();info.cbSize=ctypes.sizeof(info)
        monitor=user.MonitorFromWindow(hwnd,2)
        if not (user.GetClientRect(hwnd,ctypes.byref(rect)) and
                user.ClientToScreen(hwnd,ctypes.byref(pt)) and monitor and
                user.GetMonitorInfoW(monitor,ctypes.byref(info))):return None
        m=info.rcMonitor
        borderless=not bool(user.GetWindowLongW(hwnd,-16)&0x00C00000)
        if game_window(name,(pt.x,pt.y,pt.x+rect.right,pt.y+rect.bottom),
                       (m.left,m.top,m.right,m.bottom),path,borderless):return pid.value,name
        return None

    if foreground_only:return inspect(user.GetForegroundWindow())
    result=[]
    callback_type=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    @callback_type
    def visit(hwnd,_):
        target=inspect(hwnd)
        if target:result.append(target);return False
        return True
    user.EnumWindows.argtypes=[callback_type,w.LPARAM]
    user.EnumWindows.restype=w.BOOL
    user.EnumWindows(visit,0)
    return result[0] if result else None


def foreground_game():return window_game(True)


def background_game():return window_game(False)


def target_alive(target):
    if not target:return False
    pid,name=target
    try:return psutil.Process(pid).name().casefold()==name.casefold()
    except psutil.Error:return False


def game_target(name, previous=None):
    if not name:
        target=foreground_game()
        if target:return target
        if target_alive(previous):return previous
        return background_game()
    pid=find_game(name)
    return (pid,name) if pid else None


def capture_error(code, stderr):
    if "access denied" in stderr.casefold() or code==6:
        return "FPS requires ETW permission (Performance Log Users or administrator)"
    return f"PresentMon exit {code}"


def present_counts(output):
    """Summarize the raw capture by executable and PID for troubleshooting."""
    header=None;counts={}
    for line in io.StringIO(output):
        try:parts=next(csv.reader([line]))
        except (csv.Error,StopIteration):continue
        if "ProcessID" in parts and "Application" in parts:
            header=parts;continue
        if not header or len(parts)!=len(header):continue
        row=dict(zip(header,parts))
        try:key=(int(row["ProcessID"]),row["Application"])
        except (KeyError,ValueError):continue
        counts[key]=counts.get(key,0)+1
    return sorted(counts.items(),key=lambda item:item[1],reverse=True)


def diagnose():
    """One short, unfiltered ETW capture, run manually in the interactive session."""
    if sys.platform!="win32":print("Windows required");return 1
    import ctypes
    print("Administrator:",bool(ctypes.windll.shell32.IsUserAnAdmin()),flush=True)
    print("Detected game:",game_target(""),flush=True)
    exe=presentmon_path()
    print("PresentMon:",exe,flush=True)
    if not exe:return 1
    print("Switch to your game now. Capturing in 4 seconds, then recording for 8 seconds...",flush=True)
    time.sleep(4)
    target=game_target("")
    print("Game at capture:",target,flush=True)
    try:
        result=subprocess.run(command(exe,None,8),capture_output=True,text=True,encoding="utf-8",
                              errors="replace",creationflags=0x08000000,timeout=18)
    except (OSError,subprocess.TimeoutExpired) as exc:
        print("Capture failed:",exc,flush=True);return 1
    print("PresentMon exit:",result.returncode)
    if result.stderr.strip():print("PresentMon messages:\n"+result.stderr.strip()[:2000])
    lines=[line for line in result.stdout.splitlines() if line.strip()]
    print("Output lines:",len(lines))
    if lines:print("First output line:",lines[0][:1000])
    counts=present_counts(result.stdout)
    print("Captured processes:",len(counts))
    for (pid,name),count in counts[:10]:
        metrics=frame_metrics(result.stdout,pid)
        print(f"  {name} (PID {pid}): {count} rows; {metrics or 'no usable frame intervals'}")
    if target:
        print("Detected game metrics:",frame_metrics(result.stdout,target[0]) or "no usable frame intervals")
    return result.returncode


def host_ping(host):
    # This is ICMP RTT to a known endpoint, not game telemetry.
    if not host or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]{0,252}",host):return None
    try:
        p=subprocess.run(["ping.exe","-n","1","-w","800",host],capture_output=True,
                         text=True,errors="replace",timeout=2,creationflags=0x08000000)
        m=re.search(r"\btime\s*([=<])\s*(\d+)\s*ms",p.stdout,re.IGNORECASE)
        if m and p.returncode==0:return 0.0 if m[1]=="<" else float(m[2])
    except (OSError,subprocess.TimeoutExpired):pass
    return None


class GamingMonitor:
    def __init__(self):
        self.enabled=threading.Event();self.stop=threading.Event();self.lock=threading.Lock()
        self.data={};self.updated=0.;self.process=None
        self.ping_value=None;self.ping_updated=0.
        self.target=None
        self.frame_capture=experimental_fps_enabled()
        self.state="FPS idle"
        self.name=os.environ.get("SCREEN_FORGE_GAME_PROCESS",DEFAULT_GAME).strip() or DEFAULT_GAME
        self.host=os.environ.get("SCREEN_FORGE_PING_HOST",DEFAULT_PING_HOST).strip()
        if self.host.casefold()=="off":self.host=""
        self.thread=None
        if sys.platform=="win32":
            self.thread=threading.Thread(target=self.run if self.frame_capture else self.run_adlx,
                                         daemon=True,name="ScreenForgeGaming")
            self.thread.start()
        self.ping_thread=threading.Thread(target=self.run_ping,daemon=True,name="ScreenForgePing")
        self.ping_thread.start()

    def set_enabled(self,enabled):
        if enabled:self.enabled.set()
        elif self.enabled.is_set():
            self.enabled.clear()
            with self.lock:
                self.data={};self.updated=0;self.state="FPS idle"
                self.ping_value=None;self.ping_updated=0.
                self.target=None
                p=self.process
            if p and p.poll() is None:
                try:
                    if self.frame_capture:p.terminate()
                    elif p.stdin:p.stdin.close()
                except OSError:pass

    def snapshot(self):
        with self.lock:
            if not self.enabled.is_set():return {}
            now=time.monotonic()
            result=dict(self.data) if now-self.updated<=7 else {}
            if self.ping_value is not None and now-self.ping_updated<=6:
                result["host_ping"]=self.ping_value
            return result

    def status(self):
        with self.lock:state=self.state;ping=self.ping_value
        return f"{state} | "+(f"Network ping ({self.host}): "+("live" if ping is not None else "no reply yet") if self.host else "Host ping: disabled")

    def run_ping(self):
        while not self.stop.is_set():
            if not self.enabled.wait(.5):continue
            if self.stop.is_set():break
            if sys.platform=="win32" and self.host:
                value=host_ping(self.host)
                with self.lock:
                    if self.enabled.is_set() and not self.stop.is_set():
                        self.ping_value=value;self.ping_updated=time.monotonic()
            self.stop.wait(2)

    def run_adlx(self):
        """One low-priority driver reader per dashboard activation; no automatic ETW fallback."""
        while not self.stop.is_set():
            if not self.enabled.wait(.5):continue
            if self.stop.is_set():break
            p=None;state="AMD FPS starting"
            try:
                with self.lock:self.state=state
                p=subprocess.Popen([sys.executable,"-u","-m","screen_forge.adlx_fps"],cwd=str(ROOT),
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    text=True,encoding="utf-8",errors="replace",creationflags=0x08004000)
                with self.lock:self.process=p
                if not self.enabled.is_set() or self.stop.is_set():p.stdin.close()
                for line in p.stdout:
                    if not self.enabled.is_set() or self.stop.is_set():break
                    try:payload=json.loads(line)
                    except ValueError:continue
                    value=payload.get("fps");data={}
                    if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and 0<value<=2000:
                        data={"fps":value,"frame_ms":1000/value,"frame_ms_estimated":True}
                    state=str(payload.get("state","AMD FPS unavailable"))
                    with self.lock:
                        if self.enabled.is_set() and not self.stop.is_set():
                            self.data=data;self.updated=time.monotonic();self.state=state
            except (OSError,ValueError,subprocess.SubprocessError) as exc:state=f"AMD FPS unavailable: {exc}"
            finally:
                if p:
                    try:p.stdin.close()
                    except OSError:pass
                    try:p.wait(timeout=3)
                    except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=3)
                    if p.returncode and "unavailable" not in state:state=f"AMD FPS worker exited ({p.returncode})"
                with self.lock:
                    self.process=None
                    if self.enabled.is_set() and not self.stop.is_set():
                        self.data={};self.updated=0;self.state=state
            # Failure is sticky until the dashboard is closed/reopened. Never spin up a replacement during play.
            while self.enabled.is_set() and not self.stop.wait(.5):pass

    def run(self):
        if not self.frame_capture:return
        while not self.stop.is_set():
            if not self.enabled.wait(.5):continue
            if self.stop.is_set():break
            data={}
            state=f"Waiting for {self.name}" if self.name else "Waiting for a game window"
            try:
                if sys.platform=="win32":
                    with self.lock:previous=self.target
                    target=game_target(self.name,previous)
                    with self.lock:
                        if self.enabled.is_set():self.target=target
                    exe=presentmon_path() if target else None
                    if target and not exe:state="PresentMon not found"
                    if exe:
                        pid,name=target
                        state=f"Capturing {name}"
                        with self.lock:self.state=state
                        p=subprocess.Popen(command(exe,pid),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                           text=True,encoding="utf-8",errors="replace",creationflags=0x08000000)
                        with self.lock:self.process=p
                        try:
                            if not self.enabled.is_set() or self.stop.is_set():p.terminate()
                            out,err=p.communicate(timeout=8)
                            if p.returncode==0:
                                data.update(frame_metrics(out,pid))
                                state=f"Live {name}" if "fps" in data else f"Waiting for {name} presents"
                            else:state=capture_error(p.returncode,err)
                        except subprocess.TimeoutExpired:
                            p.kill();p.communicate();state="PresentMon capture timed out"
                        finally:
                            with self.lock:self.process=None
            except (OSError,ValueError,psutil.Error,subprocess.SubprocessError) as exc:state=f"Gaming telemetry: {exc}"
            with self.lock:
                if self.enabled.is_set() and not self.stop.is_set():
                    self.data=data;self.updated=time.monotonic();self.state=state
            self.stop.wait(.75 if data else 2)

    def close(self):
        self.stop.set();self.set_enabled(False)
        self.enabled.set()


if __name__=="__main__":
    if sys.argv[1:]==["--diagnose"]:raise SystemExit(diagnose())
    raise SystemExit("Usage: python -m screen_forge.gaming --diagnose")
