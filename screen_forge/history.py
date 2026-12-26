"""Bounded, timestamped telemetry history. Never synthesize measurements."""
from collections import deque
import math
import time

class SensorHistory:
    def __init__(self, capacity=60, interval=1):
        self.capacity=capacity
        self.interval=interval
        self.data={k:deque(maxlen=capacity) for k in ("cpu_temp","gpu_temp","cpu","gpu","ram")}
        self.last=None

    def sample(self, metrics, now=None):
        now=time.monotonic() if now is None else now
        if self.last is not None and now-self.last<self.interval:return
        gaps=0 if self.last is None else min(self.capacity-1,max(0,int((now-self.last)/self.interval)-1))
        for k,values in self.data.items():
            values.extend([None]*gaps)
            value=metrics.get(k)
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
                value=None
            elif k.endswith("_temp") and not 0<value<=150:
                value=None
            elif not k.endswith("_temp") and not 0<=value<=100:
                value=None
            values.append(value)
        self.last=now

    def reset(self):
        for values in self.data.values():values.clear()
        self.last=None

    def snapshot(self):
        return {k:list(values) for k,values in self.data.items()}
