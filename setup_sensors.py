"""Download pinned official LHM .NET Framework distribution; no GUI execution."""
from pathlib import Path
import hashlib
import json
import shutil
import tempfile
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parent
DEST=ROOT/"vendor"/"lhm"
TAG="v0.9.6"
API=f"https://api.github.com/repos/LibreHardwareMonitor/LibreHardwareMonitor/releases/tags/{TAG}"

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Screen-Forge-Sensor-Setup","Accept":"application/vnd.github+json"}),timeout=60)

def main():
    if any(DEST.rglob("LibreHardwareMonitorLib.dll")):
        print("Sensor library already installed.")
        return
    with get(API) as response:release=json.load(response)
    assets=[x for x in release["assets"] if x["name"].lower().endswith(".zip") and (x["name"].lower() == "librehardwaremonitor.zip")]
    if not assets:
        raise RuntimeError("Official .NET Framework archive not found. No files changed.")
    asset=sorted(assets,key=lambda x:("net472" not in x["name"].lower(),x["name"]))[0]
    url=asset["browser_download_url"]
    if not url.startswith("https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/download/"+TAG+"/"):
        raise RuntimeError("Unexpected upstream download URL")
    print("Downloading official",asset["name"])
    DEST.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DEST.parent) as temp:
        tmp=Path(temp); archive=tmp/"release.zip"
        with get(url) as response,archive.open("wb") as out:shutil.copyfileobj(response,out)
        digest=asset.get("digest") or ""
        if digest.startswith("sha256:"):
            actual=hashlib.sha256(archive.read_bytes()).hexdigest()
            if actual!=digest.split(":",1)[1]:raise RuntimeError("Archive checksum mismatch")
        elif asset.get("size")!=archive.stat().st_size:
            raise RuntimeError("Archive size mismatch")
        else:
            print("Release has no published checksum; HTTPS source and size checked.")
        stage=tmp/"extract";stage.mkdir()
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                target=(stage/entry.filename).resolve()
                if stage.resolve() not in target.parents and target!=stage.resolve():
                    raise RuntimeError("Unsafe archive path")
            z.extractall(stage)
        if not any(stage.rglob("LibreHardwareMonitorLib.dll")):raise RuntimeError("Library DLL missing from official archive")
        if DEST.exists():raise RuntimeError("Existing incomplete sensor folder; rename vendor/lhm and retry.")
        shutil.move(str(stage),str(DEST))
    print("Sensor library installed locally. No monitoring GUI was launched.")

if __name__=="__main__":main()
