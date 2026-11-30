#version 130
uniform sampler2D p3d_Texture0;
uniform sampler2D patina;
uniform sampler2D floor_light;
uniform mat4 p3d_ViewMatrixInverse;
uniform vec3 torch_pos,torch_dir;
uniform float torch_on, power;
in vec3 world, normal, tint;
in vec2 uv;
out vec4 result;
void main(){
    vec3 delta=world-torch_pos;
    float dist=max(.04,length(delta));
    vec3 ray=delta/dist;
    float cone=smoothstep(.86,.995,dot(ray,torch_dir));
    float facing=max(0.,dot(normalize(normal),-ray));
    float beam=torch_on*cone*facing/(1.+.15*dist*dist);
    vec3 grain=texture(p3d_Texture0,uv).rgb;
    vec3 albedo=tint*grain;
    int material=int(floor(uv.x/64.));
    vec3 n=normalize(normal);
    vec2 plane=abs(n.z)>.62 ? world.xy : vec2(abs(n.x)>.62 ? world.y : world.x,world.z);
    vec3 wear=texture(patina,plane*.29).rgb;
    float pits=texture(patina,plane*1.25).g;
    vec3 eye=normalize(p3d_ViewMatrixInverse[3].xyz-world);
    float grazing=pow(1.-clamp(dot(eye,n),0.,1.),3.);
    float reflection=0.;
    if(material==1){
        float base=world.z+(world.x>14. && world.y>8. ? 2.7 : 0.);
        float grime=(1.-smoothstep(.1,1.2,base))*(.22+.40*wear.r);
        float flake=smoothstep(.69,.82,wear.r*.56+pits*.44);
        albedo*=.78+.40*wear.r+.18*(pits-.5)-grime;
        albedo=mix(albedo,albedo*vec3(.93,.70,.53),flake*.68);
    }else if(material==2){
        vec2 seam=abs(fract(world.xy/2.4+.5)-.5)*2.4;
        float joint=1.-smoothstep(.003,.016,min(seam.x,seam.y));
        albedo*=.79+.32*wear.r+.19*(pits-.5)-.32*joint;
        // Reflections meet the same window frames that cast light across the floor.
        vec3 mirrorDir=reflect(-eye,n);
        float farY=world.x< -8. ? 12.76 : 18.77;
        float center=world.x< -8. ? -15.6 : 3.;
        float halfW=world.x< -8. ? 2.55 : 3.45;
        float t=(farY-world.y)/max(.02,mirrorDir.y);
        vec3 hit=world+t*mirrorDir;
        float pane=(1.-smoothstep(halfW-.15,halfW+.18,abs(hit.x-center)))*
                   (1.-smoothstep(.65,1.23,abs(hit.z-2.5)))*step(.02,mirrorDir.y)*step(2.1,world.y);
        float mullion=smoothstep(.017,.115,abs(fract((hit.x-center)/1.34+.5)-.5));
        reflection=pane*mullion*(.03+.16*grazing)*smoothstep(.19,.72,wear.r);
    }else if(material==3){
        albedo*=.83+.32*wear.b;
        albedo+=vec3(.048,.066,.063)*grazing*(.35+wear.b);
    }else if(material==4){
        albedo*=.80+.35*wear.b+.12*(pits-.5);
    }
    vec2 rack=abs(vec2(abs(world.x-2.45)-5.25,abs(world.y-11.6)-4.3))-vec2(1.84,.74);
    float rackShade=1.-smoothstep(0.,.96,length(max(rack,0.)));
    vec2 desk=abs(world.xy-vec2(-15.6,11.14))-vec2(4.25,.70);
    float deskShade=1.-smoothstep(0.,.66,length(max(desk,0.)));
    float contact=1.-.43*max(rackShade,deskShade)*(1.-smoothstep(.03,.45,abs(world.z)))*max(0.,normal.z);
    vec3 color=albedo*(.82*power+.13)*contact+beam*vec3(1.,.88,.62)*(.15+albedo)*1.55;
    if(material==2){
        float sky=texture(floor_light,(world.xy+vec2(24.,16.))/vec2(48.,38.)).r;
        color*=mix(vec3(.29,.36,.41),vec3(1.02),sky);
    }
    color+=reflection*vec3(.48,.75,.89);
    float haze=1.-exp(-.012*length(world-p3d_ViewMatrixInverse[3].xyz));
    color=mix(color,vec3(.063,.103,.114),haze);
    color=pow(max(color,vec3(0.)),vec3(1.05,1.025,1.01))*1.10;
    result=vec4(clamp(color,0.,1.),1.);
}
