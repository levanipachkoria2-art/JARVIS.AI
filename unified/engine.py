"""Small deterministic command router. No shell or model output is executed."""
from __future__ import annotations
from datetime import datetime, timedelta
from pathlib import Path
import ast
import base64
import json
import math
import operator
import re
import urllib.error
import urllib.parse
import urllib.request

PROVIDERS = {
    "OpenAI": ("https://api.openai.com/v1/chat/completions", "gpt-4o-mini"),
    "Groq": ("https://api.groq.com/openai/v1/chat/completions", "llama-3.3-70b-versatile"),
    "Gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "gemini-2.5-flash"),
    "Claude": ("https://api.anthropic.com/v1/chat/completions", "claude-sonnet-4-6"),
    "Ollama": ("http://127.0.0.1:11434/v1/chat/completions", "qwen3:4b"),
}
LINKS = {
    "google": "https://www.google.com/", "youtube": "https://www.youtube.com/",
    "discord": "https://discord.com/app", "gmail": "https://mail.google.com/",
    "github": "https://github.com/", "senakicar": "https://senakicar.ge/",
    "maps": "https://maps.google.com/", "facebook": "https://www.facebook.com/",
}
ALIASES = {
    "გუგლი":"google", "გუგლ":"google", "იუთუბი":"youtube", "იუტუბი":"youtube",
    "იუთუბ":"youtube","იუტუბ":"youtube","დისკორდი":"discord","სენაკიქარი":"senakicar",
    "კალკულატორი":"calculator","ბლოკნოტი":"notepad","ფაილები":"files",
    "ფეისბუქი":"facebook","ჩამოტვირთვები":"downloads","რუკა":"maps","მეილი":"gmail",
    "ხმას აუწიე":"louder","აუწიე ხმას":"louder","დაუწიე ხმას":"quieter",
    "უხმო რეჟიმი":"mute","მუსიკა გააჩერე":"play","შემდეგი სიმღერა":"next",
    "ქრომი":"google","ბრაუზერი":"google","მუსიკა ჩართე":"play",
}
MEDIA = {"louder":175, "quieter":174, "mute":173, "play":179, "next":176, "previous":177}
APPS = {"calculator":"calc.exe","notepad":"notepad.exe","files":"explorer.exe",
        "paint":"mspaint.exe"}
PAGES = {"დიაგნოსტიკა":"Automotive AI", "ავტოდიაგნოსტიკა":"Automotive AI",
         "ავტომობილი":"Automotive AI","ბიზნესი":"Business AI","მეხსიერება":"Memory Vault",
         "დავალებები":"Mission Control", "ჩატი":"AI Assistant", "ხმა":"Voice Assistant",
         "პროგრამირება":"Developer Studio", "სტუდია":"Creator Studio", "კამერა":"Vision",
         "მთავარი":"Dashboard","სისტემა":"System Intelligence","ჟესტები":"Vision",
         "პარამეტრები":"Settings","შეხსენებები":"Reminders","ფინანსები":"Business AI",
         "რეზერვი":"Backup","3d":"3D & Robotics"}
WAKE = re.compile(r"^(?:(?:ჰეი|hey|hi|გამარჯობა)\s+)?(?:ჯარვის[ი]?|ჯარვიზ[ი]?|ჯარვისს|jarvis|jarves|ჯარვი)(?:\b|$)[,!.?\s]*(?:(?:გაიღვიძე|wake up)\b[,!.?\s]*)?",re.I)
SECRETS = re.compile(r'(?:\b(?:sk-|gsk_|AIza)[a-z0-9_-]{12,}|(?:password|api.?key|პაროლი|საიდუმლო კოდი)\s*[:=]\s*\S+)',re.I)
BINARY = {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,
          ast.Div:operator.truediv,ast.Mod:operator.mod}
def calculate(raw):
    if len(raw)>120 or not re.fullmatch(r'[\d.\-+*/%(), ×÷]+',raw):
        raise ValueError
    expr=ast.parse(raw.replace("×","*").replace("÷","/").replace(",","."),mode="eval")
    def number(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            val=n.value
        elif isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            val=number(n.operand)*(-1 if isinstance(n.op,ast.USub) else 1)
        elif isinstance(n,ast.BinOp) and type(n.op) in BINARY:
            val=BINARY[type(n.op)](number(n.left),number(n.right))
        else: raise ValueError
        if abs(val)>1e15 or not math.isfinite(val): raise ValueError
        return val
    return format(number(expr.body),".12g")

# Vosk returns Georgian number words, often with the attributive ending.
def _numbers():
    units="ერთი ორი სამი ოთხი ხუთი ექვსი შვიდი რვა ცხრა ათი თერთმეტი თორმეტი ცამეტი თოთხმეტი თხუთმეტი თექვსმეტი ჩვიდმეტი თვრამეტი ცხრამეტი".split()
    words={}
    def add(word,n):
        words[word]=n
        if word.endswith("ი"):words[word[:-1]]=n
    for i,unit in enumerate(units,1):add(unit,i)
    for i,stem in enumerate(("ოცი","ორმოცი","სამოცი","ოთხმოცი"),1):
        add(stem,i*20)
        for j,u in enumerate(units,1):add(stem[:-1]+"და"+u,i*20+j)
    add("ასი",100)
    return words

NUMBERS=_numbers()

def spoken_alert(src,now):
    m=re.fullmatch(r"შემახსენე\s+(.{1,48}?)\s*(წუთში|საათში)[,\s]+(.+)",src)
    if m:
        value="".join(m[1].split())
        n=int(value) if re.fullmatch(r"\d{1,4}",value) else NUMBERS.get(value,0)
        minutes=n*(60 if m[2]=="საათში" else 1)
        if value in ("ნახევარ","ნახევარი","ერთნახევარ","ერთნახევარი") and m[2]=="საათში":
            minutes=90 if value.startswith("ერთ") else 30
        if 1<=minutes<=525600 and m[3].strip():
            return "remind",(now+timedelta(minutes=minutes),m[3].strip())
    m=re.fullmatch(r"შემახსენე\s+(?:(დღეს|ხვალ)\s+)?(\d{1,2}):(\d{2})(?:-ზე)?[,\s]+(.+)",src)
    if m and int(m[2])<24 and int(m[3])<60 and m[4].strip():
        due=now.replace(hour=int(m[2]),minute=int(m[3]),second=0,microsecond=0)
        if m[1]=="ხვალ" or (not m[1] and due<=now):due+=timedelta(days=1)
        if due>now:return "remind",(due,m[4].strip())
        return "reply","დღევანდელი დრო გასულია. მიუთითე მომავალი დრო."
    return "reply","დრო ან ტექსტი ვერ გავიგე. სცადე „შემახსენე ხუთ წუთში დარეკვა“ ან „შემახსენე ხვალ 09:30-ზე შეკვეთა“."

def route(message,now=None):
    now=now or datetime.now()
    src=WAKE.sub("",message.strip(),count=1).strip()
    if SECRETS.search(src): return "secret",""
    text=src.lower().strip(" .!?")
    if text in ("","გამარჯობა","სალამი","hello","hi","გაიღვიძე"):
        return "reply","გისმენ. რით დაგეხმარო?"
    if text in ("what time is it","time","რომელი საათია","ახლა რომელი საათია","რა დროა","რა დღეა დღეს"):
        return "reply",now.strftime("%H:%M   •   %d.%m.%Y")
    if text in ("მადლობა და კარგად","დაიძინე","sleep","მინი","mini"):return "mini",""
    if text in ("help","დახმარება","ბრძანებები"):return "page","Guide"
    for pattern,kind in [
        (r"(?:დაიმახსოვრე|ჩაინიშნე|remember|note)\s*[: ]\s*(.+)","note"),
        (r"(?:დავალება|დაამატე დავალება|task)\s*[: ]\s*(.+)","task"),
        (r"(?:მოძებნე იუთუბზე|youtube search|იუთუბზე მოძებნე)\s+(.+)","youtube"),
        (r"(?:მოძებნე(?: გუგლში)?|გუგლში მოძებნე|search(?: for)?|google)\s+(.+)","search")]:
        m=re.fullmatch(pattern,src,re.I|re.S)
        if m:
            arg=m[1].strip()
            if kind in ("youtube","search"):
                url=("https://www.youtube.com/results?search_query=" if kind=="youtube" else "https://www.google.com/search?q=")
                return "url",url+urllib.parse.quote_plus(arg)
            return kind,arg
    if re.match(r"^შემახსენე(?:\s|$)",src):return spoken_alert(src,now)
    m=re.fullmatch(r"(?:remind me(?: in)?)\s+(\d{1,4})\s*(წუთში|საათში|minutes?|hours?)\s+(.+)",src,re.I)
    if m:
        mins=int(m[1])*(60 if m[2].lower().startswith(("საათ","hour")) else 1)
        if not 1<=mins<=525600:return "reply","მიუთითე დრო ერთი წუთიდან ერთ წლამდე."
        return "remind",(now+timedelta(minutes=mins),m[3])
    a=re.sub(r"^(?:გახსენი|გაუშვი|ჩართე|open|launch)\s+","",text)
    a=re.sub(r"\s+(?:გახსენი|ჩართე)$","",a)
    if a in PAGES:return "page",PAGES[a]
    a=ALIASES.get(a,a)
    if a in LINKS:return "url",LINKS[a]
    if a in APPS or a=="downloads":return "app",a
    if a in MEDIA:return "media",a
    if re.fullmatch(r"[pbcu][0-3][0-9a-f]{3}",text.replace(" ","")):
        return "dtc",text.replace(" ","").upper()
    if re.fullmatch(r"(?:გამოთვალე |calculate )?[\d.(), +*/%×÷\-]+",text) and re.search(r"\d",text):
        try:return "reply",calculate(re.sub(r"^(გამოთვალე|calculate) ","",text))
        except (ArithmeticError,ValueError,SyntaxError):return "reply","გამოთვლა ვერ შესრულდა. გადაამოწმე რიცხვები და მოქმედებები."
    if text in ("რა გახსოვს","what do you remember","ჩანაწერები"):return "page","Memory Vault"
    return "ai",src

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def completion(provider,model,key,messages):
    endpoint=PROVIDERS[provider][0]
    if not model or not key:raise ValueError("ჯერ აირჩიე მოდელი და დააყენე კავშირი.")
    req=urllib.request.Request(endpoint,data=json.dumps({"model":model,"messages":messages}).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as r:
            data=json.loads(r.read(5_000_000))
        result=data["choices"][0]["message"]["content"]
        if not isinstance(result,str) or not result.strip():raise ValueError
        return result.strip(),data.get("usage",{}).get("total_tokens",0)
    except urllib.error.HTTPError as exc:
        detail={400:"შეამოწმე მოდელის სახელი და სურათის მხარდაჭერა.",401:"შეამოწმე API გასაღები.",403:"წვდომა შეზღუდულია.",404:"მოდელი ვერ მოიძებნა.",429:"ლიმიტი ან ბალანსი ამოიწურა."}
        raise RuntimeError(f"HTTP {exc.code} • "+detail.get(exc.code,"სერვისმა მოთხოვნა ვერ შეასრულა.")) from None
    except (OSError,urllib.error.URLError):
        raise RuntimeError("კავშირი ვერ შედგა. შეამოწმე ქსელი ან ლოკალური მოდელი.") from None
    except (IndexError,KeyError,ValueError,TypeError):
        raise RuntimeError("სერვისმა გასაგები ტექსტი არ დააბრუნა.") from None

def keyfile(folder,provider,key=None):
    import win32crypt
    if provider not in PROVIDERS:raise ValueError("Unknown provider")
    path=Path(folder)/(provider+".vault")
    if key is None:
        if not path.exists():return ""
        return win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)[1].decode()
    if key:
        blob=win32crypt.CryptProtectData(key.encode(),"JARVIS AI",None,None,None,1)
        tmp=path.with_suffix(".part")
        tmp.write_bytes(blob)
        tmp.replace(path)
    else:path.unlink(missing_ok=True)

def photo_message(text,blob):
    url="data:image/jpeg;base64,"+base64.b64encode(blob).decode("ascii")
    return {"role":"user","content":[{"type":"text","text":text},{"type":"image_url","image_url":{"url":url}}]}
