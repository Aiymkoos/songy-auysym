import math
from direct.gui.DirectGui import DirectButton, DirectFrame
from panda3d.core import TextNode, TransparencyAttrib, LineSegs
from night import SITE, STORY

INK=(.037,.061,.063,1)
SLATE=(.082,.119,.119,1)
MINT=(.45,.84,.72,1)
PAPER=(.91,.91,.82,1)
FADE=(.65,.72,.67,1)
AMBER=(.99,.68,.32,1)
BLACK=(.014,.028,.029,1)

class Display:
    def __init__(self,app):
        self.app=app
        self.root=app.aspect2d.attachNewNode("console layout")
        self.layer=self.root.attachNewNode("page")
        self.buttons=[]
        self.quick=None
        self.body=None
        self.header=None
        self.hint=None
        self.sub=None
        self.button_nodes=[]
        self.frames=[]
        self.resize()
    def resize(self):
        self.root.setScale(min(1,self.app.getAspectRatio()/1.777))
    def clear(self):
        for btn in self.button_nodes:btn.destroy()
        for frame in self.frames:frame.destroy()
        self.frames=[]
        self.button_nodes=[]
        self.layer.removeNode()
        self.layer=self.root.attachNewNode("page")
        self.buttons=[];self.quick=None
        self.app.video=None
        self.body=self.header=self.hint=self.sub=None
    def rect(self,x,z,w,h,color):
        f=DirectFrame(parent=self.layer,frameColor=color,frameSize=(0,w,-h,0),pos=(x,0,z),relief="flat",state="disabled")
        f.setTransparency(TransparencyAttrib.MAlpha)
        self.frames.append(f)
        return f
    def line(self,x,z,w,col=MINT):
        return self.rect(x,z,w,.006,col)
    def text(self,s,x,z,size=.055,color=PAPER,bold=False,wrap=None,align=TextNode.ALeft,mono=False,name="type"):
        t=TextNode(name)
        t.setFont(self.app.font_m if mono else self.app.font_b if bold else self.app.font)
        t.setText(s);t.setTextColor(*color);t.setAlign(align)
        if wrap:t.setWordwrap(wrap/size)
        p=self.layer.attachNewNode(t);p.setScale(size);p.setPos(x,-.015,z)
        return t
    def btn(self,label,x,z,w,callback,hot=True,h=.102):
        b=DirectButton(parent=self.layer,pos=(x,0,z),relief="flat",pressEffect=0,
            frameSize=(0,w,-h,0),frameColor=SLATE,
            text=(label,label,label,label),text_font=self.app.font_b,text_align=TextNode.ALeft,
            text_scale=.042,text_pos=(.055,-h*.64),
            text_fg=PAPER,text1_fg=AMBER,text2_fg=MINT,rolloverSound=None,clickSound=None,
            command=callback)
        self.button_nodes.append(b)
        if hot:self.buttons.append(callback)
        return b
    def shade(self):
        self.rect(-4,2.5,8,5,(.008,.018,.019,.78))
    def footer(self,s):
        self.line(-1.59,-.84,3.18,(.33,.43,.40,1))
        self.text(s,-1.59,-.915,.036,FADE,mono=True)
    def menu(self,saved):
        a=self.app
        from world import card, filename
        from night import ROOT
        cover=card(self.layer,"window at 23:40",(-1.78,1.78,-1,1))
        cover.setTexture(a.loader.loadTexture(filename(ROOT/"assets/night-window.png")))
        self.rect(-1.78,1.,1.79,2.,(.012,.025,.027,.36))
        self.text("17-К     /     ҚАРАУЫЛ ПОСТЫ",-1.59,.762,.047,MINT,mono=True)
        self.line(-1.59,.683,.53,AMBER)
        self.text("СОҢҒЫ",-1.64,.36,.205,PAPER,True)
        self.text("АУЫСЫМ",-1.64,.14,.205,PAPER,True)
        self.text("Последняя смена",-1.59,-.02,.072,AMBER)
        self.text("По табелю вы здесь одна.\nКто-то уже расписался за утро.",-1.59,-.155,.051,PAPER)
        top=-.34
        if saved and not saved.finished:
            self.btn("Продолжить дежурство",-1.59,top,1.48,a.resume_save);top-=.13
        self.btn("Начать смену",-1.59,top,1.48,a.request_new);top-=.13
        self.btn("Выйти",-1.59,top,1.48,a.userExit)
        self.text("КАРАУЛЬНАЯ СЛУЖБА     •     АРХИВ 17-К",-1.59,-.90,.033,FADE,mono=True)
        self.text("23:40   /   НОЧНАЯ СМЕНА",1.60,-.90,.037,PAPER,align=TextNode.ARight,mono=True)
    def dialog(self,kind,title,body,options,small=False,paper=False):
        self.shade()
        stock=(.84,.81,.69,1) if paper else INK
        printed=(.12,.16,.145,1) if paper else PAPER
        accent=(.48,.19,.105,1) if paper else MINT
        if paper:self.rect(-1.29,.815,2.64,1.66,(.32,.29,.23,1))
        self.rect(-1.32,.84,2.64,1.66,stock)
        self.rect(-1.32,.84,.018,1.66,accent)
        if paper:
            self.text("Ф. 17-К",1.18,.69,.036,accent,align=TextNode.ARight,mono=True)
            for i in range(3):self.rect(-1.29,.55-i*.49,.029,.029,INK)
        self.text(kind,-1.18,.688,.042,accent,mono=True)
        self.text(title,-1.18,.49,.091,printed,True,wrap=2.37)
        self.line(-1.18,.405,2.36,(.27,.35,.33,1))
        self.body=self.text(body,-1.18,.287,.047 if small else .057,printed,wrap=2.33)
        for i,(label,fn) in enumerate(options):
            self.btn(str(i+1)+"   "+label,-1.18,-.68+(len(options)-1-i)*.119,2.36,fn,h=.097)
        if len(options)==1:self.quick=options[0][1]
    def hud(self):
        a=self.app;r=a.record
        self.rect(-1.75,.96,1.71,.265,(.018,.036,.037,.86))
        self.rect(-1.75,.96,.015,.265,AMBER)
        self.header=self.text("",-1.68,.87,.04,MINT,mono=True)
        self.body=self.text("",-1.68,.775,.046,PAPER,wrap=1.56)
        self.text("·",0,-.017,.068,PAPER,align=TextNode.ACenter)
        self.hint=self.text("",0,-.62,.051,AMBER,True,align=TextNode.ACenter)
        self.sub=self.text("",0,-.73,.052,PAPER,wrap=2.95,align=TextNode.ACenter)
        self.rect(-1.77,-.89,3.54,.12,(.02,.04,.04,.85))
        self.text("WASD   ходьба     SHIFT   бег     E   осмотр     F   фонарь     M   план     J   записи     ESC   пауза",-1.67,-.957,.036,FADE,mono=True)
    def map(self):
        a=self.app
        self.shade();self.text("ПЛАН ОБЪЕКТА",-1.58,.76,.10,PAPER,True)
        self.text("ТЕКУЩИЙ ОБХОД    /    "+a.record.chapter[1],-1.58,.61,.042,MINT,mono=True)
        scale=.047
        def xy(x,y):return -.57+x*scale,-.09+y*.033
        def area(xa,xb,ya,yb,name):
            px,pz=xy(xa,yb)
            self.rect(px,pz,(xb-xa)*scale,(yb-ya)*.033,SLATE)
            cx,cz=xy((xa+xb)/2,(ya+yb)/2)
            self.text(name,cx,cz-.013,.032,FADE,align=TextNode.ACenter,mono=True)
        area(-22,23,-2,2,"КОРИДОР")
        for key,name,xa,xb,ya,yb,door,side in SITE["rooms"]:
            area(xa,xb,ya,yb,"ПОДВАЛ" if key=="T" else name.upper())
            x,z=xy(door,2 if side=="north" else -2)
            self.rect(x-.067,z+.011,.134,.022,MINT)
        self.rect(.62,.58,1.05,1.22,INK)
        self.text("ПУНКТЫ ОБХОДА",.70,.47,.042,MINT,mono=True)
        names={room[0]:room[1] for room in SITE["rooms"]}
        for i,key in enumerate(a.record.tasks(),1):
            name,x,y,_,room=SITE["stations"][key];px,pz=xy(x,y)
            self.rect(px-.034,pz+.034,.068,.068,AMBER)
            self.text(str(i),px,pz-.020,.045,INK,True,align=TextNode.ACenter)
            z=.31-(i-1)*.28
            self.text(f"{i:02}   "+names.get(room,"Коридор").upper(),.70,z,.035,AMBER,mono=True)
            self.text(name,.70,z-.075,.050,PAPER,wrap=.90)
        px,pz=xy(a.x,a.y)
        h=math.radians(a.heading);v=(-math.sin(h),math.cos(h)*.033/scale)
        edge=LineSegs();edge.setColor(*MINT);edge.setThickness(3)
        for j,(u,w) in enumerate(((0,.061),(-.027,-.024),(0,-.007),(.027,-.024),(0,.061))):
            (edge.moveTo if j==0 else edge.drawTo)(px+u*v[1]+w*v[0],-.022,pz-u*v[0]+w*v[1])
        self.layer.attachNewNode(edge.create())
        self.text("Стрелка показывает, куда вы смотрите.",-1.58,-.72,.044,MINT)
        self.btn("Закрыть план",.98,-.78,.62,a.walk)
        self.text("Светлые проёмы соединяют помещения с коридором.",-1.58,-.88,.04,FADE)
    def cameras(self):
        a=self.app; i=a.channel
        self.shade()
        from world import card
        a.video=card(self.layer,"live image",(-1.64,.85,-.67,.70))
        a.site.apply_feed(a.video,i)
        if a.reference_view:a.video.setTexture(a.site.reference[i],2)
        self.text("ПОСТ ВИДЕОНАБЛЮДЕНИЯ",-1.63,.80,.078,PAPER,True)
        self.text("КАНАЛЫ",.96,.59,.041,MINT,mono=True)
        for j,(num,name,_,_) in enumerate(SITE["cameras"]):
            self.btn(num+"   "+name,.94,.49-j*.16,.70,lambda n=j:a.select_feed(n),False)
        source="ЭТАЛОН   23:40" if a.reference_view else ("СТОП-КАДР" if a.frozen else "ЭФИР")
        self.text("КАМЕРА  "+str(i+1)+"   /   "+source,-1.56,.60,.044,MINT,mono=True)
        if a.record.step.get("ghost")==i and not a.reference_view:
            self.scan_hint=self.text(a.feed_notice or "Отметьте фигуру в кадре",-.39,-.60,.042,AMBER,True,align=TextNode.ACenter)
            self.text("+",a.scan_x,a.scan_z,.078,AMBER,align=TextNode.ACenter,name="reticle")
            self.reticle=self.layer.find("**/reticle")
        if a.site.reference[i]:
            self.btn("R   "+("В эфир" if a.reference_view else "Эталон 23:40"),.94,-.19,.70,a.compare_feed,False)
        if not a.reference_view:self.btn("E   Зафиксировать",.94,-.31,.70,a.inspect_feed,False)
        self.btn("Покинуть пульт",.94,-.42,.70,a.walk,False)
        self.footer("1–4   канал      R   сравнить      SPACE   стоп-кадр      E   осмотреть      ESC   встать")
    def tape(self):
        a=self.app
        self.shade();self.rect(-1.60,.83,3.20,1.55,INK)
        self.text("АКУСТИЧЕСКАЯ ЛАБОРАТОРИЯ  /  КАНАЛ 17-К",-1.45,.68,.041,MINT,mono=True)
        self.text("Последняя минута",-1.47,.46,.11,PAPER,True)
        self.rect(-1.47,.34,2.94,.49,(.031,.076,.071,1))
        trace=LineSegs();trace.setThickness(2);trace.setColor(*MINT)
        wave=a.reel["envelope"]
        for i,amp in enumerate(wave):
            x=-1.44+2.88*i/(len(wave)-1)
            h=.006+.22*amp**.69
            trace.moveTo(x,-.014,.095-h);trace.drawTo(x,-.014,.095+h)
        self.layer.attachNewNode(trace.create())
        for second in range(0,int(a.reel["duration"])+1,2):
            x=-1.44+2.88*second/a.reel["duration"]
            self.text(f"{second:02d}",x,-.126,.031,FADE,mono=True)
        self.tape_cursor=self.rect(-1.44,.33,.008,.48,AMBER)
        self.tape_time=self.text("",-1.44,-.25,.049,MINT,mono=True)
        self.tape_instruction="Отметьте конец подлинной записи — после третьего удара, до чужого голоса."
        self.tape_feedback=self.text(self.tape_instruction,-1.44,-.393,.052,PAPER,wrap=2.87)
        self.btn("Пуск / пауза",-1.44,-.54,.72,a.still,False)
        self.btn("Отметить срез",-.64,-.54,.94,a.splice,False)
        self.footer("SPACE   пуск / пауза      ← →   перемотка      щелчок   позиция      E   срез      ESC   встать")

