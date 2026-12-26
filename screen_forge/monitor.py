"""Screen Forge integrated metrics: own LHM child process, local TRCC fallback."""
from threading import Thread, Event, Lock
import psutil
import subprocess
import sys
import json
import time
import math
from pathlib import Path
import urllib.request
from .sensor_worker import choose_cpu_temperature, valid

AUTO_CPU="Auto (Tctl/Tdie preferred)"
HELPER_CPU="LCD helper: CPU temperature"

ROOT=Path(__file__).resolve().parents[1]
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def helper_metrics():
    try:
        with OPENER.open("http://127.0.0.1:8474/system/metrics",timeout=.35) as response:
            flat=json.loads(response.read())
        if not isinstance(flat,dict):return {}
        result={}
        for key,field in (("cpu:temp","cpu_temp"),("gpu:primary:temp","gpu_temp"),("gpu:primary:usage","gpu")):
            v=flat.get(key)
            if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and -40<=v<=150:
                if (field=="gpu" and 0<=v<=100) or (field!="gpu" and valid(v,"Temperature") is not None):result[field]=v
        return result
    except Exception:return {}

class Metrics:
    def __init__(self):
        self.lock=Lock()
        self.stop=Event()
        self.data={}
        self.sensor_data={}
        self.native_cpu_sources={}
        self.cpu_sources={}
        self.sensor_time=0
        self.sample_time=0
        self.native_state="not installed" if sys.platform=="win32" else "Linux"
        self.sources={}
        self.process=None
        self.sensor_thread=None
        if sys.platform=="win32" and any((ROOT/"vendor"/"lhm").rglob("LibreHardwareMonitorLib.dll")):
            self.native_state="starting"
            self.sensor_thread=Thread(target=self.read_sensor_worker,daemon=True,name="ScreenForgeNativeSensors")
            self.sensor_thread.start()
        self.thread=Thread(target=self.run,daemon=True,name="ScreenForgeSensors")
        self.thread.start()

    def read_sensor_worker(self):
        try:
            with open(ROOT/"sensor-worker.log","w",encoding="utf-8") as log:
                process=subprocess.Popen([sys.executable,"-u","-m","screen_forge.sensor_worker"],
                    cwd=str(ROOT),stdout=subprocess.PIPE,stderr=log,text=True,encoding="utf-8",errors="replace",
                    creationflags=0x08000000)
                with self.lock:self.process=process
                if self.stop.is_set():process.terminate()
                for line in process.stdout:
                    if self.stop.is_set():break
                    try:message=json.loads(line)
                    except ValueError:continue
                    if "error" in message:
                        with self.lock:self.native_state="error"
                        log.write(str(message["error"])+"\n");log.flush();continue
                    if "metrics" in message:
                        with self.lock:
                            self.sensor_data=message["metrics"]
                            self.native_cpu_sources=message.get("cpu_sources",{})
                            self.sensor_time=time.monotonic()
                            self.native_state="active"
                        log.write(json.dumps(message)+"\n");log.flush()
                if process.poll() is None:process.terminate()
                process.wait(timeout=5)
        except Exception as exc:
            with self.lock:self.native_state="error"
            try:(ROOT/"sensor-worker.log").write_text(str(exc),encoding="utf-8")
            except OSError:pass
        finally:
            with self.lock:
                if not self.stop.is_set() and self.native_state!="error":self.native_state="stopped"

    def temperature_sources(self):
        with self.lock:return {k:dict(v) for k,v in self.cpu_sources.items()}

    def snapshot(self, cpu_selection=AUTO_CPU):
        with self.lock:
            data=dict(self.data)
            candidates=dict(self.cpu_sources)
            if not self.sample_time or time.monotonic()-self.sample_time>5:
                return {}
        if sys.platform=="win32":
            data.pop("cpu_temp",None)
            _,value=choose_cpu_temperature(candidates,cpu_selection)
            if value is not None:data["cpu_temp"]=value
        return data

    def status(self, cpu_selection=AUTO_CPU):
        with self.lock:
            data=dict(self.data)
            age=time.monotonic()-self.sample_time if self.sample_time else None
            sources=dict(self.sources)
            native=self.native_state
            candidates=dict(self.cpu_sources)
        if age is None:return "Waiting for sensors..."
        if age>3:return f"Sensor updates delayed ({age:.0f}s)"
        if sys.platform=="win32":
            name,value=choose_cpu_temperature(candidates,cpu_selection)
            cpu="CPU temp: "+(f"{value:.0f}°C ({name if name.startswith('Motherboard:') else name.split(' / ')[-1]})" if value is not None else "unavailable")
            gpu="GPU temp: "+sources.get("gpu_temp","unavailable")
            return f"Live · {cpu} · {gpu} · native {native}"
        return "Live · " + ("CPU temp OK" if "cpu_temp" in data else "CPU temp unavailable")

    def run(self):
        psutil.cpu_percent(None)
        while not self.stop.is_set():
            try:
                sources={}
                candidates={}
                data={"cpu":psutil.cpu_percent(None),"ram":psutil.virtual_memory().percent}
                if sys.platform=="win32":
                    helper=helper_metrics()
                    data.update(helper)
                    candidates[HELPER_CPU]={"value":helper.get("cpu_temp"),"priority":40}
                    sources.update({key:"helper" for key in helper})
                    with self.lock:
                        if self.native_state=="active" and time.monotonic()-self.sensor_time<5:
                            data.update(self.sensor_data)
                            candidates.update(self.native_cpu_sources)
                            sources.update({key:"native" for key in self.sensor_data})
                else:
                    for group,entries in getattr(psutil,"sensors_temperatures",lambda:{})().items():
                        for v in entries:
                            if group in ("k10temp","coretemp") and v.label.lower() in ("tctl","package id 0"):
                                data["cpu_temp"]=v.current
                            if group=="amdgpu" and v.label.lower()=="edge":data["gpu_temp"]=v.current
                with self.lock:
                    self.data=data
                    self.cpu_sources=candidates
                    self.sources=sources
                    self.sample_time=time.monotonic()
            except Exception:pass
            self.stop.wait(1)

    def close(self):
        self.stop.set()
        with self.lock:process=self.process
        if process and process.poll() is None:
            try:process.terminate()
            except OSError:pass
