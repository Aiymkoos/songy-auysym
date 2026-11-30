"""Exercise the real interaction handlers and find a collision-safe walking route to every objective."""
import json
import math
from collections import deque
from pathlib import Path
from night import NIGHT, SITE, Record, ending, walkable, zone
from world import filename
from panda3d.core import Filename

def verify(a,destination):
    out=Path(destination).resolve()
    out.mkdir(parents=True,exist_ok=True)
    def snap(name):
        for _ in range(5):
            a.site.update(a,.03)
            a.graphicsEngine.renderFrame()
        assert a.win.saveScreenshot(Filename.fromOsSpecific(str(out/(name+".png"))))
    snap("01-menu")
    grid={(i,j) for i in range(-44,47) for j in range(-28,41) if walkable(i/2,j/2)}
    routed=0
    def approach(key):
        nonlocal routed
        _,x,y,z,room=SITE["stations"][key]
        start=min(grid,key=lambda p:math.hypot(p[0]/2-a.x,p[1]/2-a.y))
        queue=deque([start]);seen={start}
        while queue:
            i,j=queue.popleft();px,py=i/2,j/2
            if zone(px,py)==room and .55<math.hypot(x-px,y-py)<2.55:
                a.x,a.y=px,py;a.repose()
                a.camera.lookAt(x,y,z)
                a.heading,a.pitch=a.camera.getH(),a.camera.getP()
                if a.focus_station()==key:
                    routed+=1;return
            for nb in ((i+1,j),(i-1,j),(i,j+1),(i,j-1)):
                if nb in grid and nb not in seen and walkable((i+nb[0])/4,(j+nb[1])/4):
                    queue.append(nb);seen.add(nb)
        raise AssertionError("Unreachable "+key)
    for route in ("last","normal","breach"):
        a.new()
        a.pause();a.escape();assert a.mode=="walk"
        a.toggle_map()
        if route=="last":snap("02-plan")
        a.toggle_map()
        while not a.record.finished:
            r=a.record;idx=r.index;step=r.step;case=r.case
            if a.mode=="dialog":a.ui.quick()
            if case:
                for st in list(r.tasks()):
                    if st=="log":break
                    approach(st);a.use();a.use()
                approach("log");a.use();a.number((case["correct"]+1)%3)
                a.number(3);a.number(0);assert case["items"][0][2]==a.ui.body.getText()
                a.use();a.number(3);a.number(case["correct"]);a.use()
                if step["st"]!="log":
                    assert a.mode=="walk" and r.index==idx
                    approach(step["st"]);a.use()
            else:
                key=r.tasks()[0];approach(key)
                if route=="last" and idx==1:
                    a.x,a.y,a.heading,a.pitch=Record().pos;a.repose();a.update_hud();snap("03-office")
                    approach(key)
                if route=="last" and idx==23:
                    a.hunt_clock=6;a.hunter_at=[a.x,a.y];a.hunt(.01);assert a.mode=="caught";a.retry()
                    approach(key)
                if route=="normal" and idx==23:
                    a.x,a.y,a.heading,a.pitch=19,2.42,180,0
                    a.hold("w",True)
                    for _ in range(8):
                        a.motion(.05)
                        if a.mode=="walk":a.hunt(.05)
                        if a.mode!="walk":break
                    a.hold("w",False)
                    assert a.mode=="dialog" and zone(a.x,a.y)=="C"
                else:a.use()
                if step["st"].startswith("feed"):
                    a.select_feed(int(step["st"][-1]))
                    if route=="last" and idx==8:
                        snap("04-feed");a.still();a.compare_feed()
                        assert a.reference_view and a.frozen
                        assert a.video.getTexture()==a.site.reference[a.channel]
                        snap("04-reference");a.inspect_feed()
                        assert a.mode=="cctv" and not a.reference_view and a.record.index==idx
                        a.scan_x,a.scan_z=-1.59,.61;a.use()
                        assert a.feed_notice and a.frozen
                        a.still()
                    if step.get("ghost")==a.channel:
                        a.scan_x,a.scan_z=a.figure_on_screen()
                    a.use()
            if step.get("rules"):
                a.use()
                if route=="last":snap("05-rules")
                a.use();a.use()
            elif "puzzle" in step:
                a.number(step["buttons"].index(step["puzzle"][1]))
                for k in step["puzzle"]:a.number(step["buttons"].index(k))
            elif step.get("reel"):
                assert a.mode=="reel" and a.reel_playing
                a.reel_head=.5;a.use();assert r.index==idx and not a.reel_playing
                a.reel_head=a.reel["duration"];a.use();assert r.index==idx
                a.seek_reel(sum(a.reel["cut"])/2);a.reel_tick(0)
                if route=="last":snap("07-reel")
                a.use()
            elif step["opts"]:
                flags=step.get("flags",[])
                fav={"last":{"bird","original","blank","testimony"},"normal":{"blank","report","sealed"},"breach":{"transfer","witness","named"}}[route]
                choice=step.get("correct",next((i for i,f in enumerate(flags) if f in fav),0))
                a.number(choice)
            else:a.use()
            assert r.finished or r.index==idx+1,(route,idx,a.mode)
            recovered=Record.load(a.slot)
            assert recovered and recovered.notes==r.notes and recovered.index==r.index
            if "replies" in step:assert step["replies"][choice] in r.notes[-1][1]
            if idx==23 and route=="normal":assert "пандуса" in r.notes[-1][1]
            for key,msg in step.get("variants",{}).items():
                if key in r.flags:assert msg in r.notes[-1][1]
        assert ending(r.flags)==route,(route,r.flags)
        if route=="last":snap("06-ending")
        a.menu()
    result=json.dumps({"endings":3,"casesPerRoute":6,"stepsPerRoute":len(NIGHT),"reachableInteractions":routed},indent=2)
    (out/"verification.json").write_text(result,"utf-8")
    print(result)

def window_smoke(a,out):
    """Smoke test the release's normal renderer, audio device and walking task."""
    out.mkdir(parents=True,exist_ok=True)
    counters={"frames":0}
    def sample(task):
        counters["frames"]+=1
        n=counters["frames"]
        if n==10:
            a.new();counters["initial_y"]=a.y;a.keys["w"]=True;a.sound("bell",.12)
        if n==70:
            audio=a.sfxManagerList[0]
            result={"frames":n,"moved":a.y>counters["initial_y"]+.05,"audio":str(audio),"voiceSeconds":a.sfx["voice-1"].length(),"reelSeconds":a.sfx["original-reel"].length(),"renderer":a.win.getGsg().getDriverRenderer()}
            (out/"window.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),"utf-8")
            a.userExit()
        return task.cont
    a.taskMgr.add(sample,"window smoke",sort=42)

