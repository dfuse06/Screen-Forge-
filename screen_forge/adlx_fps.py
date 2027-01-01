"""AMD ADLX 1.x FPS history reader, isolated from the editor process.

ABI follows GPUOpen ADLX SDK / SDK/Include/{ADLX,ISystem,IPerformanceMonitoring}.h.
No tuning, game injection, sampling interval changes, or PresentMon subprocess.
"""
import ctypes as c
import json
import os
from pathlib import Path
import sys
import threading
import time


PTR=c.c_void_p
INT=c.c_int32
UINT=c.c_uint32
I64=c.c_int64


class ADLXError(RuntimeError):pass


def check(result,operation):
    if result!=0:raise ADLXError(f"{operation}: ADLX result {result}")


def call(obj,slot,result_type,types,*args):
    if not obj or not obj.value:raise ADLXError("Missing ADLX interface")
    table=c.cast(obj,c.POINTER(c.POINTER(PTR)))[0]
    return c.WINFUNCTYPE(result_type,PTR,*types)(table[slot])(obj,*args)


def release(obj):
    if obj and obj.value:call(obj,1,c.c_long,());obj.value=None


class AMDFrames:
    def __init__(self):
        if sys.platform!="win32" or c.sizeof(PTR)!=8:raise ADLXError("64-bit Windows required")
        dll=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"amdadlx64.dll"
        self.dll=c.CDLL(str(dll));self.system=PTR();self.service=PTR()
        self.started=False;self.initialized=False
        try:
            query=self.dll.ADLXQueryFullVersion;query.argtypes=[c.POINTER(c.c_uint64)];query.restype=INT
            version=c.c_uint64();check(query(c.byref(version)),"Query version")
            init=self.dll.ADLXInitialize;init.argtypes=[c.c_uint64,c.POINTER(PTR)];init.restype=INT
            check(init(version,c.byref(self.system)),"Initialize")
            self.initialized=True
            check(call(self.system,9,INT,(c.POINTER(PTR),),c.byref(self.service)),"Performance service")
            # ADLX owns a single reference-counted tracking buffer. Balance exactly one start/stop.
            check(call(self.service,11,INT,()),"Start driver metrics")
            self.started=True
        except Exception:
            self.close();raise

    def sample(self):
        items=PTR()
        rc=call(self.service,16,INT,(INT,INT,c.POINTER(PTR)),2000,0,c.byref(items))
        try:
            if rc!=0 or not items.value:return None
            size=call(items,3,UINT,())
            if not 0<size<=10000:return None
            newest=None
            for index in range(max(0,size-4),size):
                metric=PTR()
                try:
                    if call(items,11,INT,(UINT,c.POINTER(PTR)),index,c.byref(metric))!=0 or not metric.value:continue
                    stamp=I64();fps=INT()
                    if (call(metric,3,INT,(c.POINTER(I64),),c.byref(stamp))==0 and
                        call(metric,4,INT,(c.POINTER(INT),),c.byref(fps))==0):
                        if newest is None or stamp.value>=newest[0]:newest=(stamp.value,fps.value)
                finally:release(metric)
            return newest
        finally:release(items)

    def close(self):
        try:
            if self.started:
                self.started=False;call(self.service,12,INT,())
        finally:
            try:release(self.service)
            finally:
                if self.initialized:
                    self.initialized=False
                    self.dll.ADLXTerminate.restype=INT;self.dll.ADLXTerminate.argtypes=[]
                    self.dll.ADLXTerminate()


def frame_sample(sample,previous,now):
    """Reject missing, invalid and repeated driver samples after a short freshness window."""
    if sample is None:return None,previous
    stamp,fps=sample
    seen=now if previous is None or previous[0]!=stamp else previous[1]
    marker=(stamp,seen)
    if not 0<fps<=2000 or now-seen>3:return None,marker
    return float(fps),marker


def worker(probe=False):
    stop=threading.Event();source=None;previous=None
    if not probe:
        def watch():
            try:sys.stdin.read()
            finally:stop.set()
        threading.Thread(target=watch,daemon=True).start()
    try:
        source=AMDFrames()
        count=0
        while not stop.is_set():
            value,previous=frame_sample(source.sample(),previous,time.monotonic())
            print(json.dumps({"fps":value,"state":"AMD FPS live" if value is not None else "AMD FPS waiting for fullscreen game"}),flush=True)
            count+=1
            if probe and count>=3:break
            stop.wait(1)
    except (ADLXError,OSError,AttributeError) as exc:
        print(json.dumps({"fps":None,"state":f"AMD FPS unavailable: {exc}"}),flush=True)
        return 1
    finally:
        if source:source.close()
    return 0


if __name__=="__main__":raise SystemExit(worker("--probe" in sys.argv[1:]))
