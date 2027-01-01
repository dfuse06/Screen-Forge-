"""Headless Windows sensor worker using the official LHM .NET Framework library."""
import json
import math
import sys
import time
from pathlib import Path


def valid(value, kind):
    if isinstance(value,bool):return None
    try: value=float(value)
    except (TypeError,ValueError):return None
    if not math.isfinite(value):return None
    if kind=="Temperature":return value if 0<value<=150 else None
    if kind=="Load":return value if 0<=value<=100 else None
    return value


def cpu_candidates(hardware):
    """Expose real CPU-related readings; do not confuse board socket and die."""
    candidates={}
    for dev in hardware:
        typ=dev["type"].lower()
        for sensor in dev["sensors"]:
            if sensor["type"]!="Temperature":
                continue
            name=sensor["name"]
            label=name.lower().strip()
            if typ=="cpu":
                if "tctl" in label and "ccd" not in label:priority=0
                elif label in ("cpu package","package"):priority=10
                elif "die" in label and "average" in label:priority=20
                elif label in ("cpu", "cpu temperature", "cpu temp"):priority=30
                else:priority=200 # individual core or CCD, manual selection only
            elif typ in ("motherboard","superio","embeddedcontroller"):
                if label not in ("cpu","cpu temperature","cpu temp","cpu socket","cpu package","cpu (tctl/tdie)"):
                    continue
                priority=300 # distinct board reading, manual only
            else:
                continue
            origin="CPU" if typ=="cpu" else "Motherboard"
            key=f"{origin}: {dev['name']} / {name}"
            candidates[key]={"value":valid(sensor["value"],"Temperature"),"priority":priority}
    return candidates


def choose_cpu_temperature(candidates, selection="Auto (Tctl/Tdie preferred)"):
    if selection!="Auto (Tctl/Tdie preferred)":
        reading=candidates.get(selection,{})
        value=valid(reading.get("value"),"Temperature")
        return selection,value
    available=[(v.get("priority",999),key,valid(v.get("value"),"Temperature"))
               for key,v in candidates.items()]
    usable=[item for item in available if item[0]<200 and item[2] is not None]
    if not usable:return None,None
    _,key,value=min(usable)
    return key,value

def select_metrics(hardware):
    """Select package/edge readings; never label hotspot as GPU edge."""
    result={}
    gpus=[]
    for dev in hardware:
        typ=dev["type"].lower()
        name=dev["name"].lower()
        readings={(s["type"],s["name"].lower()):valid(s["value"],s["type"])
                  for s in dev["sensors"]}
        def first(kind,names):
            for query in names:
                for (sensor_type,label),value in readings.items():
                    if sensor_type==kind and label==query and value is not None:return value
            return None
        def contains(kind,pattern):
            return next((v for (k,n),v in readings.items() if k==kind and pattern in n and v is not None),None)
        if typ=="cpu":
            temp=first("Temperature",["core (tctl/tdie)","cpu package","cpu (tctl/tdie)","tctl/tdie","cpu tctl","cpu die (average)"])
            if temp is None:temp=contains("Temperature","tctl")
            if temp is not None:result["cpu_temp"]=temp
            power=first("Power",["cpu package","package","cpu package power"])
            if power is not None and 0<=power<=1000:result["cpu_power"]=power
        elif typ.startswith("gpu"):
            temp=first("Temperature",["gpu core","gpu edge","gpu temperature"])
            usage=first("Load",["gpu core","gpu 3d","gpu total"])
            # Prefer the user's discrete Radeon over the integrated Ryzen graphics.
            score=100 if "9070" in name else 50 if "radeon rx" in name or "geforce" in name else 0
            extra={}
            for key,kind,names,limit in (
                ("gpu_hotspot","Temperature",["gpu hot spot","gpu hotspot","gpu junction"],150),
                ("gpu_power","Power",["gpu board power","gpu total board power","gpu package","gpu power"],1000),
                ("vram","Load",["gpu memory","gpu memory usage","gpu memory load"],100),
                ("gpu_clock","Clock",["gpu core","gpu clock"],10000),
                ("gpu_fan","Fan",["gpu fan","gpu fan 1"],15000),
            ):
                value=first(kind,names)
                if value is not None and 0<=value<=limit:extra[key]=value
            if "vram" not in extra:
                for kind in ("SmallData","Data"):
                    used=first(kind,["gpu memory used","gpu dedicated memory used"])
                    total=first(kind,["gpu memory total","gpu dedicated memory total"])
                    if used is not None and total is not None and 0<=used<=total and total>0:
                        extra["vram"]=used/total*100;break
            gpus.append((score,name,temp,usage,extra))
    if gpus:
        _,name,temp,usage,extra=max(gpus,key=lambda item:item[0])
        if temp is not None:result["gpu_temp"]=temp
        if usage is not None:result["gpu"]=usage
        result.update(extra)
    return result


def collect(hardware):
    hardware.Update()
    sensors=[]
    for s in hardware.Sensors:
        try:
            value=s.Value
            kind=str(s.SensorType)
            if value is not None or kind=="Temperature":
                sensors.append(dict(type=kind,name=str(s.Name),value=float(value) if value is not None else None))
        except (ValueError,TypeError):pass
    for child in hardware.SubHardware:
        sensors.extend(collect(child)["sensors"])
    return {"type":str(hardware.HardwareType),"name":str(hardware.Name),"sensors":sensors}


def main():
    root=Path(__file__).resolve().parents[1]
    dlls=list((root/"vendor"/"lhm").rglob("LibreHardwareMonitorLib.dll"))
    if not dlls:
        print(json.dumps({"error":"Sensor library not installed; run Setup-Sensors.cmd"}),flush=True)
        return 1
    dll=dlls[0]
    sys.path.insert(0,str(dll.parent))
    computer=None
    try:
        import pythonnet
        pythonnet.load("netfx")
        import clr
        clr.AddReference(str(dll))
        from LibreHardwareMonitor.Hardware import Computer
        computer=Computer()
        computer.IsCpuEnabled=True
        computer.IsGpuEnabled=True
        # Library-managed, read-only motherboard CPU sensor fallback.
        computer.IsMotherboardEnabled=True
        computer.Open()
        last_missing=None
        samples=0
        while True:
            rows=[]
            for h in computer.Hardware:
                try:rows.append(collect(h))
                except Exception as exc:
                    print("Sensor update: "+str(exc),file=sys.stderr,flush=True)
            result=select_metrics(rows)
            candidates=cpu_candidates(rows)
            print(json.dumps({"metrics":result,"cpu_sources":candidates,"hardware":[x["name"] for x in rows]}),flush=True)
            samples+=1
            missing=tuple(k for k in ("cpu_temp","gpu_temp","gpu") if k not in result)
            if missing and missing!=last_missing:
                print("Unavailable sensor fields: "+", ".join(missing),file=sys.stderr,flush=True)
                print("Detected sensor names: "+json.dumps([
                    {"hardware":r["name"],"sensors":[s["name"] for s in r["sensors"] if s["type"] in ("Temperature","Load")]}
                    for r in rows]),file=sys.stderr,flush=True)
            last_missing=missing
            if "--temps" in sys.argv and samples>=3:
                break
            if "--once" in sys.argv:
                print(json.dumps({"raw":rows}),flush=True)
                break
            time.sleep(1)
    except Exception as exc:
        print(json.dumps({"error":str(exc)}),flush=True)
        return 1
    finally:
        if computer:
            try:computer.Close()
            except Exception:pass
    return 0


if __name__=="__main__":sys.exit(main())
