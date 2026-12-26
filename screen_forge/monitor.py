"""Hardware metrics; unavailable sensor values remain unavailable."""
from threading import Thread, Event, Lock
import psutil
import subprocess
import sys
import json
import math


class Metrics:
    def __init__(self):
        self.lock=Lock()
        self.stop=Event()
        self.data={}
        self.thread=Thread(target=self.run,daemon=True,name="ScreenForgeSensors")
        self.thread.start()

    def snapshot(self):
        with self.lock: return dict(self.data)

    def run(self):
        psutil.cpu_percent(None)
        while not self.stop.is_set():
            try:
                data={"cpu":psutil.cpu_percent(None),"ram":psutil.virtual_memory().percent}
                if sys.platform=="win32":
                    # LibreHardwareMonitor is optional; query only if its WMI provider is running.
                    script="$s=Get-CimInstance -Namespace root/LibreHardwareMonitor -ClassName Sensor -ErrorAction SilentlyContinue; $s | Select-Object Name,Identifier,SensorType,Value | ConvertTo-Json -Compress"
                    try:
                        r=subprocess.run(["powershell","-NoProfile","-NonInteractive","-Command",script],capture_output=True,text=True,timeout=3,creationflags=0x08000000)
                        items=json.loads(r.stdout or "[]")
                        if isinstance(items,dict):items=[items]
                        for sensor in items or []:
                            ident=str(sensor.get("Identifier","")).lower()
                            name=str(sensor.get("Name","")).lower()
                            typ=sensor.get("SensorType")
                            value=sensor.get("Value")
                            if not isinstance(value,(int,float)) or not math.isfinite(value):continue
                            if typ=="Temperature" and ("cpu" in ident) and ("package" in name or "tctl" in name):
                                data["cpu_temp"]=value
                            if typ=="Temperature" and "gpu" in ident and ("core" in name or "edge" in name):
                                data["gpu_temp"]=value
                            if typ=="Load" and "gpu" in ident and "core" in name:
                                data["gpu"]=value
                    except (OSError,ValueError,subprocess.TimeoutExpired):pass
                else:
                    for group, entries in getattr(psutil,"sensors_temperatures",lambda:{})().items():
                        for v in entries:
                            if group in ("k10temp","coretemp") and v.label.lower() in ("tctl","package id 0"):
                                data["cpu_temp"]=v.current
                            if group=="amdgpu" and v.label.lower()=="edge":data["gpu_temp"]=v.current
                with self.lock:self.data=data
            except Exception:pass
            self.stop.wait(2)

    def close(self):
        self.stop.set()
