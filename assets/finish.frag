#version 130
uniform sampler2D p3d_Texture0;
in vec2 uv;
out vec4 result;
float luminance(vec3 c){return dot(c,vec3(.26,.64,.10));}
vec3 shine(vec2 at){
    vec3 s=texture(p3d_Texture0,at).rgb;
    return s*smoothstep(.59,.98,luminance(s));
}
void main(){
    vec2 unit=1./vec2(textureSize(p3d_Texture0,0));
    vec3 center=texture(p3d_Texture0,uv).rgb;
    float up=luminance(texture(p3d_Texture0,uv+vec2(0.,unit.y)).rgb);
    float down=luminance(texture(p3d_Texture0,uv-vec2(0.,unit.y)).rgb);
    float right=luminance(texture(p3d_Texture0,uv+vec2(unit.x,0.)).rgb);
    float left=luminance(texture(p3d_Texture0,uv-vec2(unit.x,0.)).rgb);
    vec2 tangent=vec2(up-down,left-right);
    float edge=length(tangent);
    vec2 offset=unit*tangent/max(.001,edge)*.65;
    vec3 smoothEdge=.5*(texture(p3d_Texture0,uv-offset).rgb+texture(p3d_Texture0,uv+offset).rgb);
    center=mix(center,smoothEdge,.58*smoothstep(.055,.28,edge));
    vec2 radius=unit*4.;
    vec3 bloom=.25*(shine(uv+radius)+shine(uv-radius)+shine(uv+radius*vec2(-1.,1.))+shine(uv+radius*vec2(1.,-1.)));
    vec3 c=center+.15*bloom;
    float lum=luminance(c);
    c=mix(vec3(lum),c,.89)*mix(vec3(.88,.97,1.02),vec3(1.06,1.01,.94),smoothstep(.07,.70,lum));
    float lens=dot(uv-.5,uv-.5);
    c*=1.-.24*smoothstep(.095,.54,lens);
    result=vec4(c,1.);
}
