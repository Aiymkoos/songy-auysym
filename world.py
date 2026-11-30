import math
from pathlib import Path
import gltf
from direct.filter.FilterManager import FilterManager
from panda3d.core import (
    BitMask32, CardMaker, Filename, Geom, GeomNode, GeomTriangles, GeomVertexData,
    GeomVertexFormat, GeomVertexWriter, NodePath, Shader, TextNode, Texture, Vec3, LineSegs,
)
from night import ROOT, SITE, SET, floor_z

PLAYER_MASK = BitMask32.bit(0)
FEED_MASKS = [BitMask32.bit(i+1) for i in range(4)]

def filename(path):
    return Filename.fromOsSpecific(str(path)).getFullpath()

def card(parent,name,rect):
    maker=CardMaker(name);maker.setFrame(*rect)
    node=parent.attachNewNode(maker.generate())
    node.setTwoSided(True)
    return node

def silhouette(parent):
    data=GeomVertexData("night visitor",GeomVertexFormat.getV3c4(),Geom.UHStatic)
    verts=GeomVertexWriter(data,"vertex");colors=GeomVertexWriter(data,"color")
    tri=GeomTriangles(Geom.UHStatic)
    def rings(cx,cy,rows,col):
        start=data.getNumRows()
        for z,rx,ry,dx in rows:
            for i in range(8):
                a=math.tau*i/8
                verts.addData3(cx+dx+rx*math.cos(a),cy+ry*math.sin(a),z)
                s=.60+.4*i/7
                colors.addData4(*[v*s for v in col],1)
        for j in range(len(rows)-1):
            for i in range(8):
                a=start+j*8+i;b=start+j*8+(i+1)%8
                tri.addVertices(a,b,b+8);tri.addVertices(a,b+8,a+8)
    for side in (-1,1):
        rings(.12*side,0,[(0,.085,.16,0),(.13,.084,.105,0),(.94,.092,.10,0)],(.11,.13,.12))
        rings(.28*side,0,[(.61,.063,.08,.061*side),(.80,.076,.09,.055*side),(1.42,.10,.13,0)],(.16,.19,.17))
    rings(0,0,[(.4,.33,.22,0),(.56,.36,.23,0),(1.15,.23,.16,0),(1.47,.32,.18,0),(1.55,.145,.12,0)],(.20,.235,.218))
    rings(0,0,[(1.45,.07,.07,0),(1.57,.11,.11,0),(1.65,.14,.13,0),(1.815,.14,.14,.01),(1.875,.04,.06,.018),(1.88,.002,.002,.018)],(.47,.43,.32))
    geom=Geom(data);geom.addPrimitive(tri);node=GeomNode("visitor");node.addGeom(geom)
    out=parent.attachNewNode(node);out.setTwoSided(True);out.setLightOff()
    return out

class Site:
    def __init__(self,app):
        self.app=app
        self.node=NodePath(gltf.load_model(str(ROOT/"assets/site17.glb")))
        self.node.reparentTo(app.render)
        self.node.setLightOff()
        self.shader_ok=app.win.getGsg().getSupportsBasicShaders()
        if self.shader_ok:
            self.node.setShader(Shader.load(Shader.SL_GLSL,filename(ROOT/"assets/scene.vert"),filename(ROOT/"assets/scene.frag")),50)
            finish=app.loader.loadTexture(filename(ROOT/"assets/patina.png"))
            finish.setWrapU(Texture.WMRepeat);finish.setWrapV(Texture.WMRepeat)
            finish.setMinfilter(Texture.FTLinearMipmapLinear)
            self.node.setShaderInput("patina",finish)
            self.node.setShaderInput("floor_light",app.loader.loadTexture(filename(ROOT/"assets/floor-light.png")))
        self.glass=[]
        yard_shader=Shader.load(Shader.SL_GLSL,filename(ROOT/"assets/scene.vert"),filename(ROOT/"assets/yard.frag")) if self.shader_ok else None
        panorama=app.loader.loadTexture(filename(ROOT/"assets/night-yard.png"))
        for x,y,z,w,h in [(-15.6,12.76,2.65,5.1,1.62),(3.,18.77,2.41,6.9,2.15)]:
            glass=card(app.render,"yard beyond glass",(-w/2,w/2,-h/2,h/2))
            glass.setPos(x,y+.039,z);glass.setColor(.82,.88,.91,1);glass.setTexture(panorama)
            if yard_shader:
                glass.setShader(yard_shader);glass.setShaderInput("tick",0.)
            self.glass.append(glass)
        self.fan=self.extractor()
        self.node.setShaderInput("power",1.)
        self.node.setShaderInput("torch_pos",Vec3(0))
        self.node.setShaderInput("torch_dir",Vec3(0,1,0))
        self.node.setShaderInput("torch_on",0.)
        for art,x,y,z,w,h,heading in [
            ("ears",-18.8,12.86,2.86,.91,1.21,0),
            ("shift",-20.87,7.3,2.13,.98,1.31,90),
            ("clock",-11.3,12.87,2.84,.76,.76,0),
            ("relay",-7.88,-8.1,2.05,.97,1.30,90),
            ("ears",17.1,19.89,-.77,.93,1.24,0),
            ("shift",13.65,1.88,1.98,.9,1.2,0),
            ("relay",6.2,18.88,1.89,1.27,1.69,0),
        ]:
            n=card(app.render,art,(-w/2,w/2,-h/2,h/2))
            n.setPos(x,y,z);n.setH(heading)
            n.setTexture(app.loader.loadTexture(filename(ROOT/("assets/"+art+".png"))))
            n.setColorScale(.70,.72,.65,1);n.setLightOff()
        def stencil(x,y,z,size,h=0):
            t=TextNode("shift evidence");t.setFont(app.font_m);t.setTextColor(.93,.75,.46,1)
            t.setAlign(TextNode.ACenter)
            n=app.render.attachNewNode(t);n.setPos(x,y,z);n.setH(h);n.setScale(size)
            return t
        self.seal=stencil(7.54,15.13,1.08,.135)
        self.badge=stencil(9.6,-1.697,1.19,.122,180)
        self.evidence_stage=None
        for s,x,y,z,size,h,col in SET["labels"]:
            txt=TextNode(s);txt.setFont(app.font_b);txt.setText(s);txt.setTextColor(*col,1);txt.setAlign(TextNode.ACenter)
            node=app.render.attachNewNode(txt);node.setPos(x,y,z);node.setH(h);node.setScale(size)
        self.visitor=silhouette(app.render)
        self.visitor.hide()
        self.buffers=[];self.textures=[];self.feed_cams=[];self.screens=[]
        self.crt=None
        if self.shader_ok:
            self.crt=Shader.load(Shader.SL_GLSL,filename(ROOT/"assets/crt.vert"),filename(ROOT/"assets/crt.frag"))
        app.cam.node().setCameraMask(PLAYER_MASK)
        for i,(_,_,pos,target) in enumerate(SITE["cameras"]):
            tex=Texture("channel "+str(i))
            buffer=app.win.makeTextureBuffer("CCTV "+str(i),384,240,tex)
            if not buffer: raise RuntimeError("Не удалось создать видеобуфер CCTV.")
            buffer.setClearColor((.035,.05,.052,1))
            cam=app.makeCamera(buffer,scene=app.render,camName="CAM"+str(i))
            cam.reparentTo(app.render);cam.setPos(*pos);cam.lookAt(*target)
            cam.node().setCameraMask(FEED_MASKS[i])
            cam.node().getLens().setAspectRatio(1.6);cam.node().getLens().setFov(79)
            cam.node().getLens().setNearFar(.08,90)
            self.buffers.append(buffer); self.textures.append(tex); self.feed_cams.append(cam)
        for x,i in [(-17.3,0),(-15.5,1),(-13.8,2)]:
            screen=card(app.render,"CRT",(-.69,.69,0,.84))
            screen.setPos(x,11.14,1.39)
            # Prevent feedback in the room camera.
            screen.hide(FEED_MASKS[0])
            self.apply_feed(screen,i);self.screens.append(screen)
        self.channel=1
        self.frame=0
        self.ghost_id=None
        # Keep a separate copy of the four empty rooms at handover. The live
        # buffers can then change or freeze without changing the reference.
        self.seal.setText("Б-41");self.badge.setText("А. САРСЕН")
        app.graphicsEngine.renderFrame()
        app.graphicsEngine.renderFrame()
        self.reference=[b.getScreenshot() for b in self.buffers]
        if self.shader_ok:
            self.finish_filter=FilterManager(app.win,app.cam)
            scene_color=Texture("night exposure")
            quad=self.finish_filter.renderSceneInto(colortex=scene_color)
            if quad:
                scene_color.setMinfilter(Texture.FTLinear);scene_color.setMagfilter(Texture.FTLinear)
                quad.setTexture(scene_color)
                quad.setShader(Shader.load(Shader.SL_GLSL,filename(ROOT/"assets/crt.vert"),filename(ROOT/"assets/finish.frag")))

    def extractor(self):
        vent=self.app.render.attachNewNode("lower extraction fan")
        vent.setPos(19.6,19.78,-.65)
        back=card(vent,"housing",(-1.,1.,-1.,1.));back.setColor(.075,.094,.099,1)
        rotor=vent.attachNewNode("rotor");rotor.setY(-.035)
        for i in range(7):
            blade=card(rotor,"pressed blade",(.10,.27,.04,.75))
            blade.setR(i*360/7);blade.setColor(.33,.35,.31,1)
        bars=LineSegs();bars.setThickness(2);bars.setColor(.23,.27,.26,1)
        for radius in (.15,.4,.61,.83,.88):
            for i in range(65):
                angle=i*math.tau/64
                point=(radius*math.cos(angle),-.055,radius*math.sin(angle))
                (bars.moveTo if i==0 else bars.drawTo)(*point)
        for i in range(8):
            a=i*math.tau/8
            bars.moveTo(0,-.056,0);bars.drawTo(.88*math.cos(a),-.056,.88*math.sin(a))
        vent.attachNewNode(bars.create())
        return rotor

    def apply_feed(self,node,i):
        node.setTexture(self.textures[i],1)
        if self.crt:node.setShader(self.crt)
        node.setShaderInput("tick",0.);node.setShaderInput("damage",0.)

    def ghost(self,channel=None,hunt=False):
        key=(channel,hunt)
        if self.ghost_id==key:return
        self.ghost_id=key
        self.visitor.hide()
        if hunt:
            self.visitor.setPos(19,18,-2.7);self.visitor.show()
        elif channel is not None:
            pos=[(-15.6,8.45,0),(4.5,10.3,0),(-3.5,-9.6,0),(18.5,11,-2.7)][channel]
            self.visitor.setPos(*pos)
            self.visitor.show()
            self.visitor.hide(PLAYER_MASK)
            for i,mask in enumerate(FEED_MASKS):
                if i==channel:self.visitor.show(mask)
                else:self.visitor.hide(mask)
        if hunt:
            self.visitor.show(PLAYER_MASK)
            for mask in FEED_MASKS:self.visitor.show(mask)

    def update(self,app,dt):
        self.frame+=1
        index=app.record.index
        evidence=(index>=8,index>=27)
        if self.evidence_stage!=evidence:
            self.seal.setText("Б-14" if evidence[0] else "Б-41")
            self.badge.setText("А. САРСЕН    /    ПОСТ 17" if evidence[1] else "А. САРСЕН")
            self.evidence_stage=evidence
        hunt=app.hunting and app.mode=="walk"
        if not app.hunting and app.mode not in ("pause","settings"):
            self.fan.setR((self.fan.getR()+dt*169.)%360.)
        for pane in self.glass:pane.setShaderInput("tick",app.elapsed)
        channel=app.record.step.get("ghost")
        self.ghost(channel,hunt)
        selected=app.channel
        # Stagger camera refresh for inexpensive, asynchronous security footage.
        for i,b in enumerate(self.buffers):
            live=app.mode=="cctv" and not app.reference_view
            b.setActive((i==selected and live and not app.frozen) or
                        (i==self.frame%4 and not (app.mode=="cctv" and app.frozen and i==selected)))
        pos=app.camera.getPos(app.render)
        self.node.setShaderInput("torch_pos",pos)
        self.node.setShaderInput("torch_dir",app.camera.getQuat(app.render).getForward())
        self.node.setShaderInput("torch_on",float(app.torch and app.mode=="walk"))
        power=.70 if 17<=index<=20 or hunt else 1.
        if index in (8,18,28) and math.sin(app.elapsed*1.7)>.975:power*=.70
        self.node.setShaderInput("power",power)
        for screen in self.screens:screen.setShaderInput("tick",app.elapsed)
        if app.mode=="cctv" and app.video:
            app.video.setShaderInput("tick",app.elapsed)
            app.video.setShaderInput("damage",float(channel==selected and not app.reference_view))

