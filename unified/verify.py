"""Windows acceptance checks. Only temporary profiles and generated inputs."""
import tempfile
import traceback
from pathlib import Path
from datetime import datetime, timedelta
from tkinter import messagebox, filedialog
import engine
import visual
import voice

def router():
    now=datetime(2026,1,1,12)
    pairs=[("ჯარვის, გაიღვიძე","reply"),("ჯარვის, გახსენი გუგლი","url"),("open notepad","app"),
           ("დაიმახსოვრე ხვალ შეხვედრა","note"),("გახსენი ფაილები","app"),("hello","reply"),
           ("remind me in 2 hours test","remind"),("ჯარვის შეახსენე","ai"),("კამერა","page"),
           ("ჯარვის, შემახსენე 5 წუთში შეკვეთა","remind"),("დავალება შემოწმება","task"),
           ("P0A80","dtc"),("P0302","dtc"),("B1234","dtc"),("password: demo","secret"),
           ("მოძებნე იუთუბზე ძრავის ხმა","url"),("search for red & green","url"),
           ("__import__('os')","ai"),("open cmd","ai"),("delete all files","ai"),
           ("hey jarvis open youtube","url"),("შეიძლება კალკულატორი უკეთესი იყოს?","ai"),
           ("2*4/0","reply"),("რა გახსოვს","page"),("მადლობა და კარგად","mini")]
    for raw,kind in pairs:
        assert engine.route(raw,now)[0]==kind,raw
    assert engine.route("შემახსენე 20 წუთში ტესტი",now)[1][0]==now+timedelta(minutes=20)
    assert engine.route("გამოთვალე 25,5 * 2")[1]=="51"
    assert engine.route("12*(5+2)")[1]=="84"
    assert engine.route("2**6000000")[1]!="0"
    assert engine.route("hey jarvis please talk")[1]=="please talk"
    assert engine.route("მოძებნე a&b")[1].endswith("a%26b")
    for words,minutes in [("თხუთმეტ წუთში",15),("ნახევარ საათში",30),("ერთნახევარ საათში",90),("ორ საათში",120),("ოცდა ხუთ წუთში",25),("ორმოცდახუთი წუთში",45),("ხვალ 09:30-ზე",1290),("12:00",1440),("დღეს 14:05",125)]:
        assert engine.route("ჯარვის, შემახსენე "+words+" Test",now)==("remind",(now+timedelta(minutes=minutes),"Test")),words
    for invalid in ["დღეს 08:00 ტესტი","25:66 ტესტი","ხვალ","0 წუთში ტესტი","ხუთ წუთში","9999 საათში ტესტი"]:
        assert engine.route("შემახსენე "+invalid,now)[0]=="reply",invalid
    return len(pairs)+21

def workshop(app,folder):
    with app.db:
        job=app.db.execute("INSERT INTO jobs(vehicle,dtc,diagnosis,status,created) VALUES('Test <vehicle>','P0302','example','Pending','2026-01-01')").lastrowid
        for phase,value in (("Before repair","12"),("After repair","14")):
            app.db.execute("INSERT INTO job_measurements(job_id,parameter,value,unit,condition_note,created,phase) VALUES(?,?,?,?,?,?,?)",(job,"Battery",value,"V","<idle>","2026-01-01",phase))
    app.page("Automotive AI")
    tree=app.jobs_tree
    item=next((i for i in tree.get_children() if str(tree.item(i,"values")[0])==str(job)),None)
    if not item:item=tree.insert("","end",values=(job,))
    tree.selection_set(item)
    report=folder/"report.html"
    filedialog.asksaveasfilename=lambda **kwargs:str(report)
    messagebox.showinfo=lambda *args,**kw:None
    app.export_job_report()
    html=report.read_text("utf-8")
    assert "+2</td>" in html and "&lt;idle&gt;" in html and "&lt;vehicle&gt;" in html

def exercise(d,folder,log):
    root=d.tk.Tk()
    root.withdraw()
    errors=[]
    root.report_callback_exception=lambda *e:errors.append("".join(traceback.format_exception(*e)))
    app=d.Desktop(root,folder,testing=True)
    try:
        for name in d.VIEWS:
            log("View "+name)
            app.page(name)
            root.update_idletasks()
            assert not errors,errors[:1]
        log(f"PASS {len(d.VIEWS)} views")
        app.page("Dashboard")
        root.deiconify()
        root.geometry("920x600")
        root.update()
        for design in ("Orbit","Cube","Pulse"):
            app.design=design
            app.render()
            assert len(app.core.find_all())>30
        app.toggle_mini()
        root.update()
        app.toggle_mini()
        root.update()
        assert not errors,errors[:1]
        app.submit("დაიმახსოვრე ტესტი")
        app.submit("დავალება შემოწმება")
        app.submit("შემახსენე 15 წუთში შეკვეთა")
        app.submit("P0302")
        assert app.load_memory()[-1]["text"]=="ტესტი"
        assert app.db.execute("SELECT count(*) FROM mission_tasks WHERE title='შემოწმება'").fetchone()[0]==1
        assert app.db.execute("SELECT body FROM alerts WHERE done=0").fetchone()==("შეკვეთა",)
        assert "P0302" in app.chat_history[-1]["content"]
        total=len(app.chat_history)
        app.submit("password: demo")
        assert len(app.chat_history)==total
        engine.keyfile(folder,"OpenAI","synthetic")
        assert engine.keyfile(folder,"OpenAI")=="synthetic"
        engine.keyfile(folder,"OpenAI","")
        assert not engine.keyfile(folder,"OpenAI")
        log("PASS HUD, mini, notes, tasks, alerts, DTC and DPAPI")
        workshop(app,folder)
        log("PASS escaped diagnostic comparison")
        target=folder/"new"
        target.mkdir()
        d.import_old(folder,target)
        assert (target/"memory.json").is_file() and (target/"jarvis_data.db").is_file()
        try:d.import_old(folder,target)
        except FileExistsError:pass
        else:raise AssertionError("Profile overwritten")
        log("PASS profile copy and overwrite protection")
    finally:
        app.quit()

def smoke(d,report):
    with report.open("x",encoding="utf-8") as stream:
        def log(s):print(s,file=stream,flush=True)
        try:
            log(f"PASS {router()} commands")
            with tempfile.TemporaryDirectory() as td:
                exercise(d,Path(td),log)
            import sounddevice
            import sherpa_onnx
            import pystray
            import cv2
            assert sounddevice.RawInputStream and sherpa_onnx.OfflineTts and pystray.Icon and cv2.VideoCapture
            for lang in voice.MODELS:
                log("Loading "+lang)
                voice.load_model(lang)
            with visual.detector():log("PASS hand model")
            log("PASS")
        except Exception:
            log(traceback.format_exc())
            return 1
    return 0
