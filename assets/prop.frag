#version 130
// Отдельные предметы без PBR-текстур (постеры, надписи, фигура, пальто, следы)
// освещаются той же моделью, что и здание, поэтому в темноте они не «светятся».
// emissive = 1 — предмет светится сам.
#pragma include "lighting.glsl"

uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform mat4 p3d_ViewMatrixInverse;
uniform float emissive;
in vec3 world, normal;
in vec4 tint;
in vec2 uv;
out vec4 result;

void main(){
    vec4 base = texture(p3d_Texture0, uv) * tint * p3d_ColorScale;
    if(base.a < .03) discard;
    vec3 eye_pos = p3d_ViewMatrixInverse[3].xyz;
    vec3 V = normalize(eye_pos - world);
    // У надписей и карточек нет нормалей: считаем, что они смотрят на зрителя.
    vec3 n = length(normal) > .01 ? normalize(normal) : V;
    if(dot(n, V) < 0.) n = -n;
    vec3 spec;
    float lamp_near;
    vec3 light = site_light(world, n, V, .15, spec, lamp_near);
    vec3 color = base.rgb * mix(light, vec3(1.), emissive) + spec * .3 * (1. - emissive);
    color = site_darkness(color, world, eye_pos);
    result = vec4(clamp(color, 0., 1.), base.a);
}
