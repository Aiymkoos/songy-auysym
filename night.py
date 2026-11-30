import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def read(rel):
    return json.loads((ROOT/rel).read_text(encoding="utf-8"))

SITE = read("data/site.json")
STORY = read("data/night.json")
CASES = read("data/cases.json")
SET = read("assets/set.json")
NIGHT = STORY["steps"]

def ending(flags):
    if "transfer" in flags or ("witness" in flags and "named" in flags):
        return "breach"
    if {"bird", "original", "blank", "testimony"} <= set(flags):
        return "last"
    return "normal"

class Record:
    def __init__(self):
        self.index = 0
        self.flags = []
        self.notes = []
        self.stamps = {}
        self.closed = []
        self.pos = [-12.1,4.15,26.,.5]
        self.finished = False

    @property
    def step(self):
        return NIGHT[self.index]

    @property
    def chapter(self):
        return next(c for c in reversed(STORY["chapters"]) if self.index >= c[0])

    @property
    def case(self):
        return next((c for c in CASES if c["gate"] == self.index and c["id"] not in self.closed),None)

    def tasks(self):
        case=self.case
        if case:
            found=self.stamps.get(case["id"],[])
            return [item[0] for item in case["items"] if item[0] not in found] or ["log"]
        key=self.step["st"]
        return ["monitor" if key.startswith("feed") else key]

    def narration(self,step):
        for flag,body in step.get("variants",{}).items():
            if flag in self.flags:return body
        return step["body"]

    def collect(self,station):
        case=self.case
        seen=self.stamps.setdefault(case["id"],[])
        if station not in seen:
            row=next(i for i in case["items"] if i[0]==station)
            seen.append(station)
            self.notes.append([case["id"]+" / "+row[1],row[2]])

    def close_case(self):
        case=self.case
        self.closed.append(case["id"])
        self.notes.append(["Дело "+case["id"]+" · "+case["title"],case["options"][case["correct"]]])

    def advance(self,choice=0,note_override=None):
        step=self.step
        flag=step.get("flags",[None])[choice] if "flags" in step else None
        if flag:self.flags.append(flag)
        note=note_override if note_override is not None else self.narration(step)
        if step["opts"]:note+="\n\nВаша запись — "+step["opts"][choice]+"."
        if "replies" in step:note+="\n"+step["replies"][choice]
        self.notes.append([self.chapter[1]+" / "+step["title"],note])
        if self.index==len(NIGHT)-1:self.finished=True
        else:self.index+=1

    def save(self,path):
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(version=1,**self.__dict__),ensure_ascii=False),encoding="utf-8")
        os.replace(tmp,path)

    @classmethod
    def load(cls,path):
        try:
            data=json.loads(path.read_text("utf-8"))
            obj=cls()
            if data["version"]!=1 or not 0<=data["index"]<len(NIGHT):return None
            for key,default in vars(obj).copy().items():
                if not isinstance(data[key],type(default)):return None
                setattr(obj,key,data[key])
            if len(obj.pos)!=4 or not all(isinstance(n,(float,int)) for n in obj.pos):return None
            return obj
        except (KeyError,ValueError,OSError,TypeError):return None


def zone(x,y):
    if -22<x<23 and -2<=y<=2:return "C"
    for key,_,xa,xb,ya,yb,_,_ in SITE["rooms"]:
        if xa<x<xb and ya<=y<=yb:return key
    return None

def floor_z(x,y):
    return -min(2.7,max(0,(y-2)*.45)) if zone(x,y)=="T" else 0

def walkable(x,y):
    r=.255
    for dx,dy in ((r,r),(r,-r),(-r,r),(-r,-r)):
        if zone(x+dx,y+dy) is None:return False
    for _,_,xa,xb,_,_,door,side in SITE["rooms"]:
        boundary=2 if side=="north" else -2
        if abs(y-boundary)<r+.09 and xa-r<x<xb+r and abs(x-door)>1.15-r:return False
    return not any(xa-r<x<xb+r and ya-r<y<yb+r for xa,xb,ya,yb in SET["blockers"])


