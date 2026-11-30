#version 130
uniform sampler2D p3d_Texture0;
uniform mat4 p3d_ViewMatrixInverse;
uniform float tick;
in vec2 uv;
in vec3 world;
out vec4 result;
float randomCell(vec2 cell){ return fract(sin(dot(cell,vec2(41.31,137.7)))*13566.5); }
void main(){
    vec3 sight=normalize(world-p3d_ViewMatrixInverse[3].xyz);
    vec2 p=clamp(.08+.84*uv+vec2(sight.x,sight.z)*.064,.002,.998);
    vec2 lattice=uv*vec2(123.,33.);
    float lane=randomCell(vec2(floor(lattice.x),0.));
    lattice.y+=tick*(.20+.64*lane)+lane*17.;
    vec2 salt=floor(lattice);
    vec2 offset=fract(lattice)-vec2(.20+.60*randomCell(salt),.35);
    float bead=exp(-dot(offset*vec2(12.,7.),offset*vec2(12.,7.)))*step(.73,randomCell(salt+3.));
    vec3 c=texture(p3d_Texture0,p+bead*offset*.015).rgb;
    float edge=1.-smoothstep(0.,.09,min(min(uv.x,1.-uv.x),min(uv.y,1.-uv.y)));
    c=mix(c*vec3(.77,.87,.92),vec3(.10,.14,.16),.10+.32*edge);
    result=vec4(c+vec3(.072,.115,.14)*bead,1.);
}
