"""Drawn, scale-independent HUD and local camera gesture input."""
from pathlib import Path
import math
import time
import threading
from PIL import Image,ImageDraw

CYAN="#51ddff"
BG="#080f1b"
AQUA="#62f4db"
ASSETS=Path(__file__).resolve().parent/'assets'

def logo():
    img=Image.new("RGBA",(512,512))
    g=ImageDraw.Draw(img)
    g.rounded_rectangle((10,10,502,502),116,fill="#091725",outline="#23455d",width=6)
    for angle,color,size in ((-67,"#4ce3ff",9),(60,"#5bf1cf",8),(195,"#5189ff",10)):
        g.arc((57,57,455,455),angle,angle+111,fill=color,width=size)
    g.arc((81,81,431,431),105,317,fill="#224260",width=4)
    g.polygon([(153,142),(368,142),(346,188),(308,188),(273,322),
              (216,371),(149,341),(131,287),(186,287),(196,307),
              (218,311),(232,296),(259,188),(132,188)],fill="#d3faff")
    g.polygon([(307,224),(344,224),(317,306),(287,334)],fill=AQUA)
    return img

def core(c,seconds,mode,design='Orbit',level=0):
    w,h=c.winfo_width(),c.winfo_height()
    if min(w,h)<60:return
    x,y=w/2,h/2
    r=min(w,h)*.435
    c.delete("all")
    color={"listen":AQUA,"talk":"#afaaff","work":"#ffbe70"}.get(mode,CYAN)
    if design=="Pulse":color="#ff5764"
    def box(k):
        v=r*k
        return x-v,y-v,x+v,y+v
    def pt(f,deg):
        a=math.radians(deg)
        return (x+r*f*math.cos(a),y+r*f*math.sin(a))
    for i in range(14):
        val=1-i*.062
        c.create_oval(*box(val),fill="#%02x%02x%02x"%(9+i//3,24+i*2,40+i*3),outline="")
    for k in (1.0,.91,.79,.635,.57):
        c.create_oval(*box(k),outline="#214761")
    for i in range(96):
        major=i%8==0
        c.create_line(*pt(1.016,i*3.75),*pt(1.075 if major else 1.035,i*3.75),
                      fill=color if major else "#335674",width=2 if major else 1)
    for i in range(4):
        c.create_arc(*box(.955),start=(seconds*9+i*90)%360,extent=61,style='arc',width=2,outline=color)
        c.create_arc(*box(.855),start=(-seconds*16+i*90)%360,extent=38,style='arc',width=max(3,int(r*.036)),outline='#3a81c0' if i%2 else '#75e8ff')
        c.create_arc(*box(.69),start=(seconds*23+i*90)%360,extent=78,style='arc',width=2,outline="#3c8293")
    strength=.54+(.03 if mode!="idle" else .009)*math.sin(seconds*4)
    c.create_oval(*box(strength),fill="#0a2236",outline=color,width=2)
    # Side meters are driven by the measured microphone level.
    for sign in (-1,1):
        for n in range(19):
            t=(n-9)/13
            dx=sign*(r*1.32-r*t*t*.42)
            dy=r*t
            active=level*19>18-n
            c.create_line(x+dx,y+dy,x+dx+sign*r*(.12 if n%3==0 else .065),y+dy,
                          width=2,fill=color if active else ("#40819a" if n%3==0 else "#234963"))
    if design=="Cube":
        points=[]
        for i in range(8):
            u,v,d=[1 if i&(1<<k) else -1 for k in range(3)]
            a=seconds*.63
            xx,zz=u*math.cos(a)-d*math.sin(a),u*math.sin(a)+d*math.cos(a)
            yy=v*.88+zz*.46
            points.append((x+xx*r*.267,y+yy*r*.267))
        for n in range(8):
            for bit in (1,2,4):
                if not n&bit:c.create_line(*points[n],*points[n|bit],fill=color if n&2 else "#85a8ff",width=2)
        for px,py in points:c.create_oval(px-3,py-3,px+3,py+3,fill="#faffff",outline="")
        return
    if design=="Pulse":
        for i in range(-18,19):
            h=.027+(.08+.24*level)*abs(math.sin(i*.46+seconds*5)*math.cos(i*.08))
            px=x+r*i*.024
            c.create_line(px,y-h*r,px,y+h*r,fill="#ffe1c6" if abs(i)<4 else color,width=max(1,int(.014*r)))
        return
    shape=[(-.28,-.288),(.316,-.288),(.26,-.16),(.16,-.16),(.055,.23),
           (-.093,.35),(-.285,.26),(-.332,.112),(-.18,.112),(-.145,.177),(-.092,.17),(-.066,.13),(.006,-.16),(-.324,-.16)]
    c.create_polygon(*[q for u,v in shape for q in (x+r*u,y+r*v)],fill="#dbfbff")
    c.create_polygon(x+.206*r,y-.08*r,x+.31*r,y-.08*r,x+.24*r,y+.134*r,x+.134*r,y+.212*r,fill=color)
    for i in range(3):
        a=seconds*(14+i*2)+120*i
        px,py=pt(.79,a)
        c.create_oval(px-2,py-2,px+2,py+2,fill="#f4ffff",outline="")
    for i in (-1,1):
        for k in (-1,1):
            x0=x+i*min(w*.46,r*1.23)
            y0=y+k*r*.88
            c.create_line(x0-13*i,y0,x0,y0,x0,y0-13*k,fill="#34546c")

def detector():
    import mediapipe as mp
    from mediapipe.tasks.python import vision
    data=(ASSETS/"hand_landmarker.task").read_bytes()
    opts=vision.HandLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_buffer=data),
        num_hands=2,min_hand_detection_confidence=.65,min_hand_presence_confidence=.6)
    return vision.HandLandmarker.create_from_options(opts)

def gesture(points):
    if len(points)==2:
        if all(sum(h[k].y<h[k-2].y for k in (8,12,16,20))>=3 for h in points):return "home"
        return ""
    if len(points)!=1:return ""
    p=points[0]
    span=max(math.hypot(p[0].x-p[9].x,p[0].y-p[9].y),.04)
    if math.hypot(p[8].x-p[4].x,p[8].y-p[4].y)<.26*span:return "pinch"
    if p[8].y<p[6].y and p[12].y<p[10].y and p[16].y>p[14].y and p[20].y>p[18].y:
        return "two"
    return ""

class Camera:
    def __init__(self,emit):
        self.emit=emit
        self.stop=threading.Event()
        self.last=None
        self.task=None
    def start(self):
        if self.task and self.task.is_alive():return
        self.stop.clear()
        self.task=threading.Thread(target=self.run,daemon=True)
        self.task.start()
    def close(self):
        self.stop.set()
        self.last=None
    def run(self):
        cap=None
        try:
            import cv2
            import mediapipe as mp
            with detector() as hand:
                if self.stop.is_set():return
                cap=cv2.VideoCapture(0,cv2.CAP_DSHOW)
                if not cap.isOpened():raise OSError("შეამოწმე კამერა და წვდომა Windows-ში.")
                cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
                previous=""
                since=fired=0
                while not self.stop.is_set():
                    ok,frame=cap.read()
                    if not ok:raise OSError("ვიდეოკადრი მიუწვდომელია.")
                    raw=cv2.cvtColor(cv2.flip(frame,1),cv2.COLOR_BGR2RGB)
                    found=hand.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=raw)).hand_landmarks
                    image=Image.fromarray(raw)
                    draw=ImageDraw.Draw(image)
                    for points in found:
                        for point in points:
                            x,y=int(point.x*image.width),int(point.y*image.height)
                            draw.ellipse((x-3,y-3,x+3,y+3),fill=AQUA)
                    now=time.monotonic()
                    current=gesture(found)
                    if current!=previous:
                        previous=current
                        since=now
                    if self.stop.is_set():break
                    self.last=(image,current)
                    if current and now-since>.75 and now-fired>2.5:
                        fired=now
                        since=now+10000
                        self.emit("gesture",current)
                    self.stop.wait(.055)
        except Exception as exc:
            if not self.stop.is_set():self.emit("camera_error",str(exc)[:160])
        finally:
            if cap is not None:cap.release()
            self.last=None
            self.stop.set()
