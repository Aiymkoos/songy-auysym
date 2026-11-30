#version 130
uniform sampler2D p3d_Texture0;
uniform float tick,damage;
in vec2 uv;
out vec4 result;
void main(){
    float band=step(.974, sin(uv.y*40.+tick*2.5));
    vec2 p=uv+vec2(damage*band*.012,0.);
    vec3 c=texture(p3d_Texture0,p).rgb;
    float y=dot(c,vec3(.27,.62,.11));
    float grain=fract(sin(dot(floor(uv*vec2(480,288))+floor(tick*12.),vec2(12.9898,78.233)))*43758.5453);
    float lines=.94+.06*cos(uv.y*1250.)*(1.-smoothstep(.002,.008,fwidth(uv.y)));
    float vig=1.-.26*dot(uv-.5,uv-.5)*2.;
    result=vec4((vec3(.12,.62,.51)*(y+.035)+c*.59+grain*(.019+.042*damage))*lines*vig,1.);
}
