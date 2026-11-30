import math
import os
from pathlib import Path
import sys
import tempfile
from panda3d.core import (
    ClockObject, Filename, Point2, Point3, TextNode, Vec3, WindowProperties, loadPrcFileData
)

loadPrcFileData("", """
window-title Songy Auysym | Post 17
win-size 1280 720
win-fixed-size false
framebuffer-srgb false
sync-video true
textures-power-2 none
texture-minfilter linear-mipmap-linear
audio-library-name p3openal_audio
model-cache-dir
notify-level warning
""")
VERIFY="--verify" in sys.argv
if VERIFY: loadPrcFileData("", "window-type offscreen\naudio-library-name null\nwin-size 1280 720")
from direct.showbase.ShowBase import ShowBase
from night import NIGHT, STORY, SITE, ROOT, Record, ending, floor_z, walkable, zone, read
from interface import Display, MINT, PAPER, FADE, AMBER, INK
from world import Site, filename


class LastShift(ShowBase):
    def __init__(self,profile=None):
        super().__init__()
        self.disableMouse()
        self.setBackgroundColor(.028,.049,.051,1)
        self.camLens.setNearFar(.06,95)
        self.camLens.setFov(78)
        fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        def face(name):
            f=self.loader.loadFont(filename(fonts/name))
            f.setPixelsPerUnit(64)
            return f
        self.font=face("segoeui.ttf");self.font_b=face("segoeuib.ttf");self.font_m=face("consola.ttf")
        self.profile=profile or Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"SongyAuysym"
        self.slot=self.profile/"post17.json"
        self.record=Record()
        self.saved=Record.load(self.slot)
        self.x,self.y,self.heading,self.pitch=self.record.pos
        self.elapsed=0.;self.stride=0.;self.walk_time=0.
        self.torch=True;self.channel=1;self.frozen=False;self.reference_view=False
        self.feed_notice=""
        self.reel=read("assets/reel.json")
        self.reel_head=0.;self.reel_playing=False
        self.hunting=False;self.hunt_clock=0.;self.hunter_at=None
        self.toast="";self.toast_until=0.;self.next_noise=36
        self.mode="menu";self.video=None
        self.scan_x,self.scan_z=-.4,.04
        self.keys={};self.target=None;self.sequence=[];self.current_voice=None
        self.volume=.76;self.sensitivity=.13
        self.ignore_mouse=2;self.foot=0.;self.rest=0.
        self.sfx={}
        for path in (ROOT/"assets").glob("*.wav"):
            self.sfx[path.stem]=self.loader.loadSfx(filename(path))
        for key in ("plant","drain","pursuit"):
            self.sfx[key].setLoop(True);self.sfx[key].setVolume(0);self.sfx[key].play()
        self.site=Site(self)
        self.ui=Display(self)
        self.bind()
        self.menu()
        self.taskMgr.add(self.tick,"site-shift")

    def bind(self):
        for k in ("w","a","s","d","shift","arrow_left","arrow_right","arrow_up","arrow_down"):
            self.accept(k,self.hold,[k,True]);self.accept(k+"-up",self.hold,[k,False])
        self.accept("e",self.use);self.accept("escape",self.escape)
        self.accept("f",self.flash);self.accept("m",self.toggle_map)
        self.accept("j",self.toggle_notes);self.accept("space",self.still)
        self.accept("r",self.compare_feed)
        self.accept("mouse1",self.mark_mouse)
        self.accept("enter",self.enter)
        for i in range(1,10):self.accept(str(i),self.number,[i-1])
        self.accept("window-event",self.window_event)
    def window_event(self,win):
        ShowBase.windowEvent(self,win)
        if hasattr(self,"ui"):
            self.ui.resize()
            if self.mode=="walk" and hasattr(win,"getProperties") and not win.getProperties().getForeground():self.pause()
    def hold(self,k,v):
        self.keys[k]=v
    def sound(self,k,vol=1):
        if k in self.sfx:
            snd=self.sfx[k];snd.setVolume(vol*self.volume);snd.play()
    def stop_voice(self):
        if self.current_voice:
            self.current_voice.stop();self.current_voice=None
    def cursor(self,hide):
        if hasattr(self.win,"requestProperties"):
            p=WindowProperties();p.setCursorHidden(hide);self.win.requestProperties(p)
            if hide:
                self.win.movePointer(0,self.win.getXSize()//2,self.win.getYSize()//2)
                self.ignore_mouse=2
    def page(self,mode):
        if self.mode=="reel" and mode!="reel":
            self.sfx["original-reel"].stop();self.reel_playing=False
        self.mode=mode;self.ui.clear();self.cursor(mode=="walk")
        self.keys.clear()
    def menu(self):
        self.stop_voice();self.hunting=False
        self.page("menu");self.saved=Record.load(self.slot)
        self.ui.menu(self.saved)
        self.camera.setPos(1.3,3.25,1.55);self.camera.lookAt(4.8,17,1.9)
    def ask(self,kind,title,body,options,small=False,paper=False):
        self.page("dialog");self.ui.dialog(kind,title,body,options,small,paper)
    def request_new(self):
        if self.saved and not self.saved.finished:
            self.ask("АРХИВ ПОСТА","Начать новую смену?","Текущий обход будет заменён после начала новой смены.",[("Продолжить старую смену",self.resume_save),("Начать заново",self.new)])
            self.mode="confirm"
        else:self.new()
    def new(self):
        self.record=Record();self.restore()
        self.tell("Инструкция лежит слева на длинном столе. План объекта — M.",7)
    def resume_save(self):
        if self.saved:self.record=self.saved;self.restore()
    def restore(self):
        self.x,self.y,self.heading,self.pitch=self.record.pos
        self.hunting=False;self.hunter_at=None
        self.hunt_clock=0;self.torch=True;self.next_noise=self.walk_time+35
        self.walk();self.save()
    def save(self):
        self.record.pos=[self.x,self.y,self.heading,self.pitch];self.record.save(self.slot)
    def walk(self):
        self.stop_voice();self.page("walk");self.ui.hud()
        self.repose();self.update_hud()
        if self.record.step["st"]=="locker" and not self.hunting:
            self.hunting=True;self.hunt_clock=0.;self.hunter_at=[19,18]
            self.sound("knocks");self.tell("Шаги за спиной. К шкафу или вверх по пандусу!",5)
    def repose(self):
        bob=.035*math.sin(self.stride) if self.foot>0 else 0
        self.camera.setPos(self.x,self.y,floor_z(self.x,self.y)+1.62+bob)
        self.camera.setHpr(self.heading,self.pitch,0)
    def tell(self,s,t=4):
        self.toast=s;self.toast_until=self.elapsed+t
    def number(self,i):
        if self.mode=="cctv" and i<4:self.select_feed(i)
        elif i<len(self.ui.buttons):self.ui.buttons[i]()
    def enter(self):
        if self.mode=="walk":self.use()
        elif self.ui.quick:self.ui.quick()
        elif self.mode=="menu" and self.ui.buttons:self.ui.buttons[0]()
    def flash(self):
        if self.mode=="walk":self.torch=not self.torch;self.sound("contact",.35)
    def still(self):
        if self.mode=="reel":
            self.transport(not self.reel_playing);return
        if self.mode=="cctv" and not self.reference_view:
            self.frozen=not self.frozen
            self.page("cctv");self.ui.cameras()
    def compare_feed(self):
        if self.mode!="cctv" or not self.site.reference[self.channel]:return
        self.reference_view=not self.reference_view;self.feed_notice=""
        self.page("cctv");self.ui.cameras()
    def toggle_map(self):
        if self.mode=="walk":self.page("map");self.ui.map()
        elif self.mode=="map":self.walk()
    def toggle_notes(self):
        if self.mode=="walk":self.notes()
        elif self.mode in ("notes","entry"):self.walk()
    def notes(self,page=0):
        self.page("notes");u=self.ui;u.shade()
        rows=list(reversed(self.record.notes));max_page=max(0,(len(rows)-1)//6)
        u.text("Журнал дежурства",-1.58,.73,.105,PAPER,True)
        u.text("ЛИСТ "+str(page+1)+" / "+str(max_page+1)+"      "+self.record.chapter[2].upper(),-1.58,.54,.045,MINT,mono=True)
        for i,(title,body) in enumerate(rows[page*6:page*6+6]):
            u.btn(title,-1.55,.42-.145*i,3.08,lambda t=title,b=body:self.note(t,b,page))
        if not rows:u.text("Записи появятся после осмотра улик.",-1.52,.24,.06,FADE)
        if page:u.btn("Назад",-1.55,-.58,.55,lambda:self.notes(page-1),False)
        if page<max_page:u.btn("Далее",-.91,-.58,.55,lambda:self.notes(page+1),False)
        u.btn("Десять правил",-.26,-.58,.92,lambda:self.rules_page(0,lambda:self.notes(page)),False)
        u.btn("Закрыть",.76,-.58,.78,self.walk,False)
        u.footer("J   закрыть журнал      M   план доступен во время обхода")
    def note(self,title,body,page):
        self.page("entry");self.ui.dialog("АРХИВ СМЕНЫ",title,body,[("К записям",lambda:self.notes(page))])
    def pause(self):
        self.page("pause");self.save()
        self.ui.dialog("ПОСТ 17   /   ПАУЗА","Смена приостановлена","Ход смены сохранён. WASD — ходьба, мышь или стрелки — обзор. Цели отмечены на плане клавишей M.",[("Вернуться на пост",self.walk),("Настройки",self.settings),("Сохранить и выйти в меню",self.menu)])
    def settings(self):
        self.page("settings")
        def volume():
            self.volume=next((v for v in (0,.25,.5,.75,1.) if v>self.volume+.001),0)
            self.sound("contact");self.settings()
        def sens():
            self.sensitivity=next((v for v in (.075,.13,.21,.32) if v>self.sensitivity+.001),.075);self.settings()
        self.ui.dialog("НАСТРОЙКИ","Параметры поста","Нажмите на параметр, чтобы выбрать следующее значение.",[(f"Громкость   {int(self.volume*100)}%",volume),(f"Чувствительность мыши   {self.sensitivity:.2f}",sens),("Назад",self.pause)])
    def escape(self):
        if self.mode=="walk":self.pause()
        elif self.mode=="settings":self.pause()
        elif self.mode=="ending":self.menu()
        elif self.mode=="caught":self.retry()
        elif self.mode!="menu":
            if self.mode=="dialog" and self.record.finished:self.menu()
            elif self.mode=="confirm":self.menu()
            else:self.walk()
    def focus_station(self):
        forward=self.camera.getQuat(self.render).getForward()
        eye=self.camera.getPos()
        current=zone(self.x,self.y)
        found=[]
        for key,(title,x,y,z,room) in SITE["stations"].items():
            if current!=room:continue
            delta=Vec3(x-eye.x,y-eye.y,z-eye.z);dist=delta.length()
            if dist>3.25 or dist<.03:continue
            dot=delta.dot(forward)/dist
            if dot>.70:found.append((dot-.064*dist,key))
        return max(found)[1] if found else None
    def use(self):
        if self.mode=="cctv":self.inspect_feed();return
        if self.mode=="reel":self.splice();return
        if self.mode!="walk":
            if self.ui.quick:self.ui.quick()
            return
        key=self.focus_station()
        if key:self.interact(key)
    def interact(self,key):
        r=self.record;case=r.case
        self.sound("contact",.55)
        if case and key in r.tasks():
            if key=="log":self.case_verdict(case)
            else:
                _,title,body=next(it for it in case["items"] if it[0]==key)
                def stamp():
                    r.collect(key);self.save();self.walk()
                self.ask("ДЕЛО "+case["id"]+"   /   "+case["title"].upper(),title,body,[("Внести улику в журнал",stamp)],paper=True)
            return
        if key=="monitor":self.select_feed(self.channel);return
        if case and key=="log":
            missing=", ".join(SITE["stations"][s][0] for s in r.tasks())
            self.ask("ДЕЛО "+case["id"],case["title"],case["intro"]+"\n\nОсталось проверить: "+missing+".",[("К обходу",self.walk)])
            return
        if not case and key==r.step["st"]:
            if key=="locker":self.survive(False)
            else:self.story_dialog()
            return
        if key=="rules":self.rules_page(0,self.walk)
        elif key=="log":self.notes()
        else:
            last=next((step for step in reversed(NIGHT[:r.index]) if step["st"]==key),None)
            if last:self.ask("ПОВТОРНЫЙ ОСМОТР",SITE["stations"][key][0],r.narration(last),[("Вернуться",self.walk)])
            else:self.tell("Осмотрено. Текущие цели отмечены на плане [M].")
    def case_verdict(self,case,error=False):
        def choose(i):
            if i!=case["correct"]:self.sound("static",.5);self.case_verdict(case,True);return
            self.record.close_case();self.save();self.sound("contact")
            if self.record.step["st"]=="log":
                action=("Оформить запись смены",self.story_dialog)
            else:
                action=("Продолжить обход",self.walk)
            self.ask("ДЕЛО "+case["id"]+"   /   ЗАКРЫТО",case["title"],case["hint"],[action])
        answers=[(s,lambda i=i:choose(i)) for i,s in enumerate(case["options"])]
        answers.append(("Перечитать показания",lambda:self.case_file(case)))
        self.ask("ЭКСПЕРТИЗА   /   "+case["id"],case["title"],("Эта версия расходится с показаниями.\n\n" if error else "")+case["question"],answers,paper=True)
    def case_file(self,case):
        def inspect(title,body):
            self.ask("ПРИЛОЖЕНИЕ   /   "+case["id"],title,body,[("К показаниям",lambda:self.case_file(case))],paper=True)
        entries=[(title,lambda t=title,b=body:inspect(t,b)) for _,title,body in case["items"]]
        entries.append(("Вернуться к выводу",lambda:self.case_verdict(case)))
        self.ask("ДЕЛО   /   "+case["id"],"Показания обхода",case["intro"],entries,paper=True)
    def select_feed(self,idx):
        self.channel=idx;self.frozen=False;self.sound("static",.32)
        self.reference_view=False;self.feed_notice=""
        self.scan_x,self.scan_z=-.4,.04
        self.page("cctv");self.ui.cameras()
    def mark_mouse(self):
        if self.mode=="reel" and self.mouseWatcherNode and self.mouseWatcherNode.hasMouse():
            pos=self.mouseWatcherNode.getMouse()
            x=pos.x*self.getAspectRatio()/self.ui.root.getSx()
            z=pos.y/self.ui.root.getSx()
            if -1.44<=x<=1.44 and -.15<z<.34:
                self.transport(False);self.seek_reel((x+1.44)/2.88*self.reel["duration"])
            return
        if self.mode!="cctv" or self.reference_view or self.record.step.get("ghost")!=self.channel:return
        if self.mouseWatcherNode and self.mouseWatcherNode.hasMouse():
            m=self.mouseWatcherNode.getMouse()
            scale=self.ui.root.getSx()
            x,z=m.x*self.getAspectRatio()/scale,m.y/scale
            if -1.64<x<.85 and -.67<z<.70:
                self.scan_x,self.scan_z=x,z;self.inspect_feed()
    def figure_on_screen(self):
        self.site.ghost(self.channel)
        cam=self.site.feed_cams[self.channel]
        point=self.site.visitor.getPos(self.render)+Vec3(0,0,1.00)
        coords=Point2()
        if not cam.node().getLens().project(cam.getRelativePoint(self.render,Point3(point)),coords):return None
        return (-.395+coords.x*1.245,.015+coords.y*.685)
    def inspect_feed(self):
        if self.reference_view:
            self.compare_feed();return
        if not self.record.case and self.record.step["st"]=="feed"+str(self.channel):
            if self.record.step.get("ghost")==self.channel:
                point=self.figure_on_screen()
                if not point or abs(self.scan_x-point[0])>.115 or abs(self.scan_z-point[1])>.16:
                    self.sound("static",.35)
                    self.feed_notice="Здесь кадры совпадают. Сверьте с эталоном [R]."
                    self.ui.scan_hint.setText(self.feed_notice)
                    return
            self.story_dialog()
        else:
            idx=self.channel
            msg=["Караулка. Стол, рация, три экрана. Дверь в коридор открыта.","Склад. Проход между стеллажами в кадре.","Щитовая. Камера направлена на шкаф Р-04.","Подвал. Видны трубопровод и лестничный проём."][idx]
            self.ask("КОНТРОЛЬНЫЙ КАДР",SITE["cameras"][idx][1],msg,[("К каналам",lambda:self.select_feed(idx))])
    def rules_page(self,page,done):
        lines=STORY["rules"][page*5:page*5+5]
        body="\n\n".join(f"{page*5+i+1:02}    {s}" for i,s in enumerate(lines))
        if page==2:body=NIGHT[29]["body"]
        self.ask("ИНСТРУКЦИЯ   /   ЛИСТ "+str(page+1),"Правила ночной смены",body,
                 [("Следующий лист",lambda:self.rules_page(page+1,done))] if page==0 or (page==1 and self.record.index>29) else [("Закрыть инструкцию",done)],True,paper=True)
    def story_dialog(self,error=False):
        r=self.record;s=r.step
        if s.get("reel"):
            self.page("reel");self.reel_head=0.
            self.ui.tape();self.transport(True);return
        if s.get("rules"):
            self.ask("ПАПКА ДЕЖУРНОГО",s["title"],s["body"],[("Развернуть инструкцию",lambda:self.rules_page(0,self.advance))],paper=True);return
        if "puzzle" in s:
            self.sequence=[];self.puzzle();return
        if s.get("voice") and not error:
            self.stop_voice();name="voice-"+str(r.index);self.sound(name,.95);self.current_voice=self.sfx.get(name)
        def choose(i):
            if "correct" in s and s["correct"]!=i:
                self.sound("static",.55);self.story_dialog(True)
            else:self.advance(i)
        opts=[(label,lambda i=i:choose(i)) for i,label in enumerate(s["opts"])]
        if not opts:opts=[("Зафиксировать",self.advance)]
        self.ask(r.chapter[1]+"   /   "+("РАДИОКАНАЛ" if s.get("voice") else r.chapter[2].upper()),s["title"],(s.get("hint","")+"\n\n" if error else "")+r.narration(s),opts,paper=s["st"] in ("log","rules","manifest"))
    def puzzle(self,error=False):
        s=self.record.step
        def press(word):
            if word!=s["puzzle"][len(self.sequence)]:
                self.sound("static");self.sequence=[];self.puzzle(True);return
            self.sequence.append(word);self.sound("contact")
            if len(self.sequence)==len(s["puzzle"]):self.advance()
            else:self.puzzle()
        body=s["body"]+"\n\n"+("Сброс цепи. " if error else "")+"  /  ".join(self.sequence+["—"]*(3-len(self.sequence)))
        self.ask("РУЧНОЕ УПРАВЛЕНИЕ",s["title"],body,[(w,lambda w=w:press(w)) for w in s["buttons"]])
    def transport(self,playing):
        snd=self.sfx["original-reel"];snd.stop()
        self.reel_playing=playing
        if playing:
            self.ui.tape_feedback.setText(self.ui.tape_instruction)
            if self.reel_head>=self.reel["duration"]-.02:self.reel_head=0.
            snd.setTime(self.reel_head);snd.setVolume(.88*self.volume);snd.play()
    def seek_reel(self,time):
        self.reel_head=max(0.,min(self.reel["duration"],time))
        self.ui.tape_feedback.setText(self.ui.tape_instruction)
    def splice(self):
        self.transport(False)
        start,end=self.reel["cut"]
        if start<=self.reel_head<=end:
            self.advance(self.record.step["correct"])
        else:
            self.ui.tape_feedback.setText("Слишком рано. Дослушайте третий удар." if self.reel_head<start else "В этот фрагмент уже попал голос. Отмотайте назад.")
    def reel_tick(self,dt):
        direction=int(self.keys.get("arrow_right",False))-int(self.keys.get("arrow_left",False))
        if direction:
            if self.reel_playing:self.transport(False)
            self.seek_reel(self.reel_head+direction*dt*2.8)
        elif self.reel_playing:
            self.reel_head+=dt
        length=self.reel["duration"]
        self.reel_head=max(0.,min(length,self.reel_head))
        if self.reel_head>=length and self.reel_playing:self.transport(False)
        self.ui.tape_cursor.setX(-1.44+2.88*self.reel_head/length)
        caption="Шорох ленты"
        if .90<=self.reel_head<1.38:caption="Щелчок пломбы"
        for i,t in enumerate(self.reel["strikes"],1):
            if t<=self.reel_head<t+.47:caption=f"Удар кольца   /   {i}"
        if self.reel["voice"]<=self.reel_head<length-.45:caption="Голос: «Смену приняла»"
        self.ui.tape_time.setText(f"{self.reel_head:05.2f} c    /    "+caption)
    def advance(self,i=0,note_override=None):
        replies=self.record.step.get("replies")
        self.stop_voice();self.record.advance(i,note_override);self.save()
        if self.record.finished:
            self.show_ending();return
        self.walk()
        if self.record.case:
            c=self.record.case
            self.ask("РАССЛЕДОВАНИЕ   /   "+c["id"],c["title"],c["intro"]+"\n\nОсмотрите три отмеченных места в любом порядке. Вернитесь с уликами к журналу охраны.",[("Открыть дело",self.walk)])
        elif self.record.index in (8,13,20,28,31):
            self.sound("bell");self.tell("Вызов на пост. Новое событие зарегистрировано.",5)
        if replies:self.tell(replies[i],8)
    def survive(self,escaped):
        self.hunting=False;self.hunter_at=None;self.sound("knocks",.45)
        account="У верхней площадки снова слышна вода в трубах. Шаги доходят до края пандуса и там обрываются." if escaped else self.record.step["body"]
        self.ask("СЛЕПАЯ ЗОНА","Шаги стихают",account,[("Перевести дыхание",lambda:self.advance(note_override=account))])
    def retry(self):
        self.x,self.y,self.heading,self.pitch=20.7,14.7,155,0
        self.hunting=False;self.walk()
    def show_ending(self):
        a,b,c=STORY["endings"][ending(self.record.flags)]
        self.page("ending");self.sound("dawn")
        self.ui.dialog("06:00   /   "+b.upper(),a,c,[("Вернуться в главное меню",self.menu)])
    def update_hud(self):
        r=self.record
        if not self.ui.header:return
        c=r.case
        area=zone(self.x,self.y)
        name=next((room[1] for room in SITE["rooms"] if room[0]==area),"Коридор")
        self.ui.header.setText(r.chapter[1]+"   /   "+name.upper())
        if c:
            n=len(r.stamps.get(c["id"],[]))
            action="Вернитесь к журналу" if n==3 else "Соберите улики [M]"
            text="Дело "+c["id"]+"   •   "+action+f"   {n}/3"
        else:text=r.step["obj"]
        self.ui.body.setText(text)
        self.target=self.focus_station()
        self.ui.hint.setText("[ E ]   "+SITE["stations"][self.target][0] if self.target else "")
        self.ui.sub.setText(self.toast if self.elapsed<self.toast_until else "")
    def tick(self,task):
        dt=min(.065,ClockObject.getGlobalClock().getDt())
        self.elapsed+=dt
        if self.mode=="walk":
            self.motion(dt);self.walk_time+=dt
            if self.hunting:self.hunt(dt)
            if self.mode=="walk":self.update_hud()
            if self.walk_time>self.next_noise:
                self.next_noise=self.walk_time+34+(self.record.index*7%23)
                if self.record.index>6:
                    self.sound("knocks" if self.record.index%2 else "static",.27)
        elif self.mode=="reel":
            self.reel_tick(ClockObject.getGlobalClock().getDt())
        elif self.mode=="cctv" and not self.reference_view and self.record.step.get("ghost")==self.channel:
            k=self.keys
            self.scan_x=max(-1.60,min(.82,self.scan_x+dt*(k.get("arrow_right",0)-k.get("arrow_left",0))))
            self.scan_z=max(-.64,min(.67,self.scan_z+dt*(k.get("arrow_up",0)-k.get("arrow_down",0))))
            self.ui.reticle.setPos(self.scan_x,-.015,self.scan_z)
        elif self.mode=="menu":
            self.camera.setHpr(self.camera.getH()+dt*.60*math.cos(self.elapsed*.22),self.camera.getP(),0)
        active=self.mode in ("walk","cctv","dialog")
        basement=zone(self.x,self.y)=="T"
        ventilation=0. if self.hunting and basement else (.68 if basement else .035)
        for k,level in (("plant",.62 if not basement else .18),("drain",ventilation),("pursuit",.85 if self.hunting and self.mode=="walk" else 0)):
            self.sfx[k].setVolume(level*(self.volume if active else .10*self.volume))
        self.site.update(self,dt)
        return task.cont
    def motion(self,dt):
        dx=dy=0
        if hasattr(self.win,"getPointer") and self.mouseWatcherNode:
            cx,cy=self.win.getXSize()//2,self.win.getYSize()//2
            p=self.win.getPointer(0)
            if self.ignore_mouse:self.ignore_mouse-=1
            elif p.getInWindow():dx,dy=p.getX()-cx,p.getY()-cy
            self.win.movePointer(0,cx,cy)
        k=self.keys
        self.heading+=-dx*self.sensitivity+90*dt*(int(k.get("arrow_left",False))-int(k.get("arrow_right",False)))
        self.pitch=max(-76,min(76,self.pitch-dy*self.sensitivity+75*dt*(int(k.get("arrow_up",False))-int(k.get("arrow_down",False)))))
        f=int(k.get("w",False))-int(k.get("s",False))
        s=int(k.get("d",False))-int(k.get("a",False))
        a=math.radians(self.heading)
        speed=3.7 if k.get("shift") else 2.15
        length=math.hypot(f,s) or 1
        vx=(s*math.cos(a)-f*math.sin(a))*speed*dt/length
        vy=(f*math.cos(a)+s*math.sin(a))*speed*dt/length
        old=(self.x,self.y)
        if walkable(self.x+vx,self.y):self.x+=vx
        if walkable(self.x,self.y+vy):self.y+=vy
        dist=math.dist(old,(self.x,self.y))
        self.foot=dist
        if dist:
            self.stride+=dist*4.7
            self.rest-=dist
            if self.rest<=0:self.sound("step",.75 if k.get("shift") else .49);self.rest=.94 if k.get("shift") else .78
        self.repose()
    def hunt(self,dt):
        self.hunt_clock+=dt
        if zone(self.x,self.y)!="T":
            self.survive(True);return
        if self.hunt_clock<5:return
        hx,hy=self.hunter_at;dx,dy=self.x-hx,self.y-hy;d=math.hypot(dx,dy)
        if d<.55:
            self.page("caught");self.sound("static")
            self.ui.dialog("ОБРЫВ ЗАПИСИ","Потеря сигнала","На плёнке остаются только шаги. При следующей попытке шкаф будет слева от регистратора по пути к лестнице.",[("Повторить с контрольной точки",self.retry)])
            return
        self.hunter_at=[hx+dx/d*dt*.9,hy+dy/d*dt*.9]
        self.site.visitor.setPos(*self.hunter_at,floor_z(*self.hunter_at))
        self.site.visitor.setH(math.degrees(math.atan2(dx,-dy)))


if __name__=="__main__":
    if VERIFY:
        from verify_shift import verify
        dest=Path(sys.argv[sys.argv.index("--verify")+1]).resolve()
        dest.mkdir(parents=True,exist_ok=True)
        try:
            with tempfile.TemporaryDirectory() as folder:
                app=LastShift(Path(folder));verify(app,dest);app.destroy()
        except Exception:
            import traceback
            (dest/"error.txt").write_text(traceback.format_exc(),"utf-8")
            sys.exit(1)
    elif "--test-window" in sys.argv:
        from verify_shift import window_smoke
        with tempfile.TemporaryDirectory() as folder:
            app=LastShift(Path(folder))
            window_smoke(app,Path(sys.argv[sys.argv.index("--test-window")+1]))
            app.run()
    else:
        LastShift().run()

