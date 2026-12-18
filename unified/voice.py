"""Local Vosk wake/command input. Voice packs and cloud speech are explicit opt-ins."""
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import threading
import time
import urllib.request
from xml.sax.saxutils import escape
from engine import WAKE, NoRedirect
ASSETS=Path(__file__).resolve().parent/'assets'
NATIA='vits-piper-ka_GE-natia-medium'
VOICE_SOURCE='https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/'+NATIA+'.tar.bz2'
MODELS={'ka':'vosk-model-small-ka-0.42','en':'vosk-model-small-en-us-0.15'}

def get_natia(folder):
    """Fetch only data for a local, personal voice from its original distributor."""
    dest=Path(folder)/NATIA
    if dest.exists():return
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        archive=Path(tmp)/'voice.tar.bz2'
        with urllib.request.urlopen(VOICE_SOURCE,timeout=90) as response,archive.open('wb') as out:
            if not response.url.startswith('https://'):raise ValueError("TLS")
            for blk in iter(lambda:response.read(262144),b""):
                if out.tell()+len(blk)>145_000_000:raise ValueError("გადაჭარბებული ზომა")
                out.write(blk)
        total=0
        with tarfile.open(archive,"r:bz2") as tar:
            for entry in tar:
                name=entry.name.removeprefix("./")
                if not entry.isfile() or not name.startswith(NATIA+"/"):continue
                if any(k in name for k in ('..',':','\\')):raise ValueError("ფაილის სახელი")
                rel=name.split('/',1)[1]
                if rel not in ('ka_GE-natia-medium.onnx','tokens.txt','MODEL_CARD','LICENSE') and not rel.startswith('espeak-ng-data/'):continue
                total+=entry.size
                if total>250_000_000:raise ValueError("ზომა")
                target=Path(tmp)/name
                target.parent.mkdir(parents=True,exist_ok=True)
                with tar.extractfile(entry) as src,target.open("xb") as out:
                    shutil.copyfileobj(src,out)
        folder_temp=Path(tmp)/NATIA
        if not all((folder_temp/n).exists() for n in ('ka_GE-natia-medium.onnx','tokens.txt','espeak-ng-data')):
            raise ValueError("ხმის ფაილები არასრულია.")
        folder_temp.rename(dest)

def load_model(lang):
    import vosk
    vosk.SetLogLevel(-1)
    path=ASSETS/MODELS[lang]
    if not (path/'am/final.mdl').exists():raise RuntimeError("ხმის ამოცნობის მოდელი ვერ მოიძებნა.")
    return vosk.Model(str(path))

def tts_engine(folder):
    import sherpa_onnx as so
    model=Path(folder)/NATIA
    config=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
        vits=so.OfflineTtsVitsModelConfig(model=str(model/'ka_GE-natia-medium.onnx'),
            tokens=str(model/'tokens.txt'),data_dir=str(model/'espeak-ng-data')),num_threads=2))
    if not config.validate():raise RuntimeError("ქართული ხმის ფაილები ვერ შემოწმდა.")
    return so.OfflineTts(config)

class Speech:
    def __init__(self,folder,emit):
        self.folder=folder
        self.emit=emit
        self.stop=threading.Event()
        self.busy=threading.Event()
        self.thread=None
        self.synth=None
        self.reader=None
        self.language=""
        self.serial=0
        self.tts_lock=threading.Lock()
        self.cancel_audio=threading.Event()
        self.stamp=0
        self.clap=False
        self.level=0.

    def cancel(self):
        self.stop.set()
        self.serial+=1

    def silence(self):
        self.cancel_audio.set()
        if self.busy.is_set():
            try:
                import sounddevice
                sounddevice.stop()
            except Exception:pass

    def start(self,lang,wake):
        if self.thread and self.thread.is_alive():return False
        self.stop.clear()
        self.serial+=1
        self.thread=threading.Thread(target=self._listen,args=(lang,wake,self.serial),daemon=True)
        self.thread.start()
        return True

    def _listen(self,lang,wake,serial):
        def post(name,value):
            if serial==self.serial:self.emit(name,(serial,value))
        try:
            import sounddevice as sd
            import vosk
            post("mic","მოდელი იტვირთება…")
            if self.language!=lang:
                self.reader=load_model(lang)
                self.language=lang
            if self.stop.is_set():return
            rate=int(sd.query_devices(kind='input')['default_samplerate'])
            rec=vosk.KaldiRecognizer(self.reader,rate)
            start=time.monotonic()
            armed=0
            muted=False
            import numpy as np
            last=0.
            noise=.01
            with sd.RawInputStream(samplerate=rate,channels=1,dtype='int16',blocksize=max(1024,rate//10)) as stream:
                post("mic","მითხარი „ჯარვის“" if wake else "გისმენ…")
                while not self.stop.is_set():
                    data,overflow=stream.read(max(1024,rate//10))
                    now=time.monotonic()
                    if self.busy.is_set() or now<self.stamp:
                        if not muted:rec.Reset()
                        muted=True
                        start=now
                        continue
                    if muted:
                        muted=False
                        rec.Reset()
                    if wake and armed and now>armed:
                        armed=0
                        post("mic","მითხარი „ჯარვის“")
                        rec.Reset()
                    samples=np.frombuffer(data,dtype=np.int16).astype(np.float32)/32768
                    rms=float(np.sqrt(np.mean(samples*samples)))
                    self.level=min(1.,max(self.level*.6,rms*7))
                    impact=np.max(np.abs(samples))>.27 and rms>max(.028,noise*3.5)
                    noise=.93*noise+.07*min(.09,rms)
                    if wake and self.clap and impact and now-last>.18:
                        if .18<now-last<.72:
                            last=0
                            armed=now+12
                            post("wake","გისმენ…")
                            rec.Reset()
                            continue
                        last=now
                    complete=rec.AcceptWaveform(bytes(data))
                    expired=not wake and now-start>15
                    if not complete and not expired:continue
                    text=json.loads(rec.Result() if complete else rec.FinalResult()).get("text","").strip()
                    if self.stop.is_set():return
                    if not text:
                        if expired:post("mic_error","ხმა ვერ ამოვიცანი. თავიდან სცადე.");return
                        continue
                    if wake:
                        if not armed and not WAKE.match(text):continue
                        command=WAKE.sub("",text,1).strip()
                        if not command:
                            armed=now+12
                            post("wake","გისმენ…")
                            continue
                        text=command
                        armed=0
                    post("heard",text)
                    if not wake:return
                    post("mic","მითხარი „ჯარვის“")
        except Exception as exc:
            post("mic_error","მიკროფონი ვერ ჩაირთო. შეამოწმე Windows-ის წვდომა და მოწყობილობა. "+str(exc)[:155])
        finally:
            self.level=0
            post("mic_done",None)

    def speak(self,text,voice,azure):
        if self.busy.is_set() or not text or voice=="off":return
        self.cancel_audio.clear()
        self.busy.set()
        def work():
            try:
                sentence=re.sub(r'https?://\S+|[#*_]',' ',text[:650])
                if not re.search('[ა-ჰ]',sentence):
                    import pythoncom
                    import win32com.client
                    pythoncom.CoInitialize()
                    try:
                        engine=win32com.client.Dispatch("SAPI.SpVoice")
                        for item in engine.GetVoices():
                            if str(item.GetAttribute('Language')).lower().startswith('409'):
                                engine.Voice=item
                                break
                        engine.Speak(sentence,17)
                        while not engine.WaitUntilDone(100):
                            if self.cancel_audio.is_set():engine.Speak("",3);break
                    finally:pythoncom.CoUninitialize()
                elif voice=="natia":
                    import sounddevice as sd
                    if self.synth is None:self.synth=tts_engine(self.folder)
                    for part in re.split(r"(?<=[.!?])\s+|\n+",sentence):
                        if not part.strip():continue
                        if self.cancel_audio.is_set():break
                        out=self.synth.generate(text=part,sid=0,speed=1.0)
                        if not self.cancel_audio.is_set():sd.play(out.samples,out.sample_rate,blocking=True)
                else:
                    import io,wave,sounddevice as sd,numpy as np
                    region,key=azure
                    if not re.fullmatch('[a-z0-9]{2,32}',region) or not key:raise ValueError("Azure • შეავსე რეგიონი და გასაღები.")
                    if voice not in ("Giorgi","Eka"):raise ValueError
                    body=('<speak version="1.0" xml:lang="ka-GE"><voice name="ka-GE-'+voice+'Neural">'+escape(sentence)+'</voice></speak>').encode()
                    req=urllib.request.Request("https://"+region+".tts.speech.microsoft.com/cognitiveservices/v1",data=body,headers={"Content-Type":"application/ssml+xml","Ocp-Apim-Subscription-Key":key,"X-Microsoft-OutputFormat":"riff-24khz-16bit-mono-pcm","User-Agent":"JarvisDesktop"})
                    with urllib.request.build_opener(NoRedirect).open(req,timeout=30) as res:
                        with wave.open(io.BytesIO(res.read(12_000_000)),'rb') as wav:
                            pcm=np.frombuffer(wav.readframes(wav.getnframes()),dtype=np.int16)
                            if not self.cancel_audio.is_set():sd.play(pcm,wav.getframerate(),blocking=True)
            except Exception as exc:
                self.emit("status","ხმა ვერ ჩაირთო • "+str(exc)[:100])
            finally:
                self.stamp=time.monotonic()+.45
                self.busy.clear()
        threading.Thread(target=work,daemon=True).start()
