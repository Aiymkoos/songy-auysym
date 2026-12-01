#version 130
// Финальная обработка кадра: сглаживание краёв, свечение ламп,
// цветокоррекция, виньетка, плёночное зерно и «страх» (fear 0..1):
// при испуге усиливаются хроматическая аберрация, виньетка и зерно.
uniform sampler2D p3d_Texture0;
uniform float tick, fear, brightness;
in vec2 uv;
out vec4 result;

float luminance(vec3 c){ return dot(c, vec3(.26, .64, .10)); }
float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
vec3 shine(vec2 at){
    vec3 s = texture(p3d_Texture0, at).rgb;
    return s * smoothstep(.55, .95, luminance(s));
}

void main(){
    vec2 unit = 1. / vec2(textureSize(p3d_Texture0, 0));
    vec2 from_center = uv - .5;

    // Сглаживание ступенек вдоль контрастных краёв (упрощённый FXAA).
    vec3 center = texture(p3d_Texture0, uv).rgb;
    float up = luminance(texture(p3d_Texture0, uv + vec2(0., unit.y)).rgb);
    float down = luminance(texture(p3d_Texture0, uv - vec2(0., unit.y)).rgb);
    float right = luminance(texture(p3d_Texture0, uv + vec2(unit.x, 0.)).rgb);
    float left = luminance(texture(p3d_Texture0, uv - vec2(unit.x, 0.)).rgb);
    vec2 tangent = vec2(up - down, left - right);
    float edge = length(tangent);
    vec2 offset = unit * tangent / max(.001, edge) * .65;
    vec3 smooth_edge = .5 * (texture(p3d_Texture0, uv - offset).rgb + texture(p3d_Texture0, uv + offset).rgb);
    center = mix(center, smooth_edge, .58 * smoothstep(.055, .28, edge));

    // Хроматическая аберрация: растёт к краям кадра и при испуге.
    vec2 shift = from_center * (.0012 + .009 * fear);
    center.r = mix(center.r, texture(p3d_Texture0, uv + shift).r, .85);
    center.b = mix(center.b, texture(p3d_Texture0, uv - shift).b, .85);

    // Свечение вокруг ярких источников (лампы, мониторы, аварийный свет).
    vec3 bloom = vec3(0.);
    for(int i = 0; i < 8; i++){
        float a = 6.2831 * float(i) / 8.;
        bloom += shine(uv + unit * vec2(cos(a), sin(a)) * 6.);
    }
    vec3 c = center + .07 * bloom;

    // Тон: холодные тени, тёплые света, лёгкое обесцвечивание при испуге.
    float lum = luminance(c);
    c = mix(vec3(lum), c, .86 - .3 * fear) * mix(vec3(.86, .97, 1.03), vec3(1.07, 1.0, .92), smoothstep(.05, .6, lum));
    c *= brightness;

    // Виньетка, которая «сжимается» при испуге и слегка пульсирует.
    float lens = dot(from_center, from_center);
    float pulse = .5 + .5 * sin(tick * 6.);
    c *= 1. - (.38 + .3 * fear + .06 * fear * pulse) * smoothstep(.06, .52, lens);

    // Плёночное зерно, сильнее в тенях.
    float g = hash(floor(uv / unit) + fract(tick * 13.1) * vec2(91.7, 37.3)) - .5;
    c += g * (.03 + .035 * fear) * (1. - smoothstep(0., .5, lum));
    result = vec4(max(c, 0.), 1.);
}
