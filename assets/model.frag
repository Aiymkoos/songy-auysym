#version 130
// Модели предметов: цвет, рельеф и «ARM»-текстура (R — затенение, G — шероховатость,
// B — металличность) с тем же освещением, что и здание.
#pragma include "lighting.glsl"

uniform sampler2D p3d_TextureModulate;   // цвет (Base Color)
uniform sampler2D p3d_TextureNormal;     // карта рельефа
uniform sampler2D p3d_TextureSelector;   // AO / шероховатость / металл
uniform sampler2D p3d_TextureEmission;   // свечение (трубки светильников)
uniform float lamp_glow;                 // яркость лампы, к которой привязан светильник
uniform vec4 p3d_ColorScale;
uniform mat4 p3d_ViewMatrixInverse;
in vec3 world;
in vec4 tint;
in vec2 uv;
in mat3 tbn;
out vec4 result;

void main(){
    vec4 base = texture(p3d_TextureModulate, uv) * tint * p3d_ColorScale;
    if(base.a < .3) discard;
    vec3 arm = texture(p3d_TextureSelector, uv).rgb;
    vec3 bump = texture(p3d_TextureNormal, uv).rgb * 2. - 1.;
    vec3 N = normalize(tbn * bump);
    vec3 eye_pos = p3d_ViewMatrixInverse[3].xyz;
    vec3 V = normalize(eye_pos - world);
    if(dot(N, V) < -.2) N = -N;            // тонкие двусторонние детали
    float rough = clamp(arm.g, .05, 1.);
    float metal = arm.b;
    vec3 spec;
    float lamp_near;
    vec3 light = site_light(world, N, V, 1. - rough, spec, lamp_near);
    vec3 diffuse = base.rgb * (1. - metal * .85);
    vec3 f0 = mix(vec3(.04), base.rgb, metal);
    float ao = mix(1., arm.r, .8);
    vec3 color = diffuse * light * ao + spec * (f0 * 3. + .03) * ao;
    // Металл отражает комнату: без этого хром и сталь были почти чёрными.
    // Верх (потолок, лампы) светлее низа; полированное отражает сильнее.
    float up = smoothstep(-.7, .9, reflect(-V, N).z);
    color += f0 * metal * light * mix(.22, .85, up) * (1.05 - .55 * rough) * ao;
    color += texture(p3d_TextureEmission, uv).rgb * lamp_glow * 1.5;
    if(lamp_glow < .01) color = site_darkness(color, world, eye_pos);
    result = vec4(clamp(color, 0., 1.), 1.);
}
