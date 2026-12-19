"""Build a windowed x64 program, then start the actual binary with isolated data."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import zipfile
import pefile
import voice
import visual

HERE=Path(__file__).resolve().parent
os.chdir(HERE)
os.environ['PYTHONUTF8']='1'
os.environ['PYTHONIOENCODING']='utf-8'
sys.stdout.reconfigure(encoding="utf-8",line_buffering=True)
PY=sys.executable
assets=HERE/'assets'
assets.mkdir(exist_ok=True)
(assets/'jarvis.ico').unlink(missing_ok=True)
visual.logo().save(assets/'jarvis.ico',sizes=[(n,n) for n in [16,24,32,48,64,128,256]])
pins={"vosk-model-small-ka-0.42.zip":"a4aa25c879c479428694d6839bbdfcaf1e879361f34f6a9301d750e95cc63b6d",
      "vosk-model-small-en-us-0.15.zip":"30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498",
      "hand_landmarker.task":"fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"}
def fetch(url,target):
    print('Fetch',target.name)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=90) as r:
                b=r.read(110_000_000)
            if len(b)<1_000_000 or len(b)>=110_000_000:raise ValueError('Model download size')
            digest=hashlib.sha256(b).hexdigest()
            print('MODEL',target.name,len(b),digest)
            if target.name in pins and digest!=pins[target.name]:raise ValueError('Unexpected model hash')
            target.write_bytes(b)
            return
        except Exception:
            if attempt==2:raise
            time.sleep(3*(attempt+1))

def models():
    for name in voice.MODELS.values():
        archive=HERE/(name+'.zip')
        fetch("https://alphacephei.com/vosk/models/"+archive.name,archive)
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                if not item.filename.startswith(name+'/') or any(v in item.filename for v in ('..','\\',':')):
                    raise ValueError("Model contains unexpected paths")
                z.extract(item,assets)
        assert (assets/name/'am/final.mdl').stat().st_size>100_000
    fetch("https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",assets/'hand_landmarker.task')

def smoke(command,stage):
    report=HERE/(stage+".log")
    report.unlink(missing_ok=True)
    try:
        result=subprocess.run(command+["--self-test",str(report)],timeout=180)
    finally:
        print(report.read_text("utf-8")[-5500:] if report.exists() else "NO REPORT")
    result.check_returncode()
    assert report.read_text("utf-8").strip().endswith('PASS')

def build():
    args=[PY,'-m','PyInstaller','--clean','--noconfirm','--onefile','--windowed','--noupx',
          '--name','JARVIS AI','--icon','assets/jarvis.ico','--add-data','assets;assets',
          '--log-level','WARN']
    for package in ('vosk','_sounddevice_data','mediapipe','sherpa_onnx','sherpa_onnx_core'):
        args.extend(['--collect-all',package])
    for module in ('win32crypt','win32com.client','pythoncom','pystray._win32','PIL.ImageTk','sounddevice','_cffi_backend'):
        args.extend(['--hidden-import',module])
    args.append("desktop.py")
    subprocess.run(args,check=True,timeout=900)
    exe=HERE/"dist"/"JARVIS AI.exe"
    pe=pefile.PE(str(exe),fast_load=True)
    assert pe.OPTIONAL_HEADER.Subsystem==2 and pe.FILE_HEADER.Machine==0x8664
    pe.close()
    smoke([str(exe)],'packaged')
    with exe.open("rb") as fh:
        digest=hashlib.file_digest(fh,'sha256').hexdigest()
    print("WINDOWED X64 VERIFIED",exe.stat().st_size,"SHA256",digest)
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:
            f.write("### JARVIS AI.exe • Windows x64\n\nPackaged application test passed.\n\nSHA-256  "+digest+"\n")

if __name__=='__main__':
    files=[p.name for p in HERE.glob("*.py")]
    subprocess.run([PY,"-m","compileall","-q"]+files,check=True)
    lint=subprocess.run([PY,'-m','pyflakes']+files,capture_output=True,text=True,encoding="utf-8")
    errors=[s for s in (lint.stdout+lint.stderr).splitlines() if 'undefined name' in s or 'syntax error' in s]
    print('Lint',errors)
    models()
    for lang in voice.MODELS:
        print("Vosk",lang)
        voice.load_model(lang)
    with visual.detector():print("Hand detector loaded")
    assert not errors,errors
    if not Path('desktop.py').exists():raise RuntimeError('Desktop entry point not yet integrated')
    smoke([PY,"desktop.py"],"source")
    build()
