#version 130
// Финальная обработка кадра:
// * SSAO — затенение углов, стыков и щелей по буферу глубины (без нормалей:
//   ожидаемая глубина берётся из плоскости, заданной производными глубины);
// * свечение ламп, кинематографический тон, виньетка, плёночное зерно;
// * «страх» (fear 0..1): аберрация, обесцвечивание и пульсирующая виньетка.
uniform sampler2D p3d_Texture0;   // цвет сцены
uniform sampler2D depth_map;      // глубина сцены
uniform vec2 clip_range;          // near, far камеры
uniform float tick, fear, brightness, ao_strength;
in vec2 uv;
out vec4 result;

float luminance(vec3 c){ return dot(c, vec3(.26, .64, .10)); }
float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float linear_depth(vec2 at){
    float d = texture(depth_map, at).r;
    float n = clip_range.x, f = clip_range.y;
    return n * f / (f - d * (f - n));
}
vec3 shine(vec2 at){
    vec3 s = texture(p3d_Texture0, at).rgb;
    return s * smoothstep(.55, .95, luminance(s));
}

float ambient_occlusion(vec2 unit){
    float center = linear_depth(uv);
    if(center > clip_range.y * .9) return 1.;
    // Плоскость поверхности в экранных координатах: глубина меняется линейно.
    float dx = linear_depth(uv + vec2(unit.x, 0.)) - center;
    float dy = linear_depth(uv + vec2(0., unit.y)) - center;
    if(abs(dx) > .3 || abs(dy) > .3){ dx = 0.; dy = 0.; }
    float radius = clamp(.55 / center * 260., 6., 70.);      // ~0.55 м в пикселях
    // Упорядоченный поворот по клетке 2×2 (вместо случайного) — без «ряби» на стенах.
    vec2 cell = mod(floor(uv / unit), 2.);
    float angle = (cell.x * 2. + cell.y) * 1.5708 * .25;
    float occlusion = 0.;
    for(int i = 0; i < 12; i++){
        float t = (float(i) + .5) / 12.;
        float a = angle + float(i) * 2.39996;                   // золотой угол
        vec2 offset = vec2(cos(a), sin(a)) * radius * sqrt(t);
        vec2 at = uv + offset * unit;
        float expected = center + offset.x * dx + offset.y * dy;
        float sample_depth = linear_depth(at);
        float gap = expected - sample_depth;                      // >0 — образец ближе плоскости
        occlusion += smoothstep(.03, .12, gap) * (1. - smoothstep(.45, .9, gap));
    }
    return 1. - ao_strength * occlusion / 12.;
}

void main(){
    vec2 unit = 1. / vec2(textureSize(p3d_Texture0, 0));
    vec2 from_center = uv - .5;

    // Сглаживание ступенек вдоль контрастных краёв (дополнительно к MSAA).
    vec3 center = texture(p3d_Texture0, uv).rgb;
    float up = luminance(texture(p3d_Texture0, uv + vec2(0., unit.y)).rgb);
    float down = luminance(texture(p3d_Texture0, uv - vec2(0., unit.y)).rgb);
    float right = luminance(texture(p3d_Texture0, uv + vec2(unit.x, 0.)).rgb);
    float left = luminance(texture(p3d_Texture0, uv - vec2(unit.x, 0.)).rgb);
    vec2 tangent = vec2(up - down, left - right);
    float edge = length(tangent);
    vec2 offset = unit * tangent / max(.001, edge) * .6;
    vec3 smooth_edge = .5 * (texture(p3d_Texture0, uv - offset).rgb + texture(p3d_Texture0, uv + offset).rgb);
    center = mix(center, smooth_edge, .45 * smoothstep(.06, .3, edge));

    // Хроматическая аберрация: растёт к краям кадра и при испуге.
    vec2 shift = from_center * (.0012 + .009 * fear);
    center.r = mix(center.r, texture(p3d_Texture0, uv + shift).r, .85);
    center.b = mix(center.b, texture(p3d_Texture0, uv - shift).b, .85);

    center *= ambient_occlusion(unit);

    // Свечение вокруг ярких источников (лампы, мониторы, аварийный свет).
    vec3 bloom = vec3(0.);
    for(int i = 0; i < 8; i++){
        float a = 6.2831 * float(i) / 8.;
        bloom += shine(uv + unit * vec2(cos(a), sin(a)) * 5.) + .6 * shine(uv + unit * vec2(cos(a + .4), sin(a + .4)) * 13.);
    }
    vec3 c = center + .05 * bloom;

    // Тон: мягкая S-кривая, холодные тени, тёплые света, обесцвечивание при испуге.
    c = c * c * (3. - 2. * c) * .35 + c * .65;
    float lum = luminance(c);
    // Плёночная «реалистичная» гамма: приглушённые цвета, глубокие холодные тени,
    // чуть приподнятый чёрный (как у ночной съёмки) и тёплые блики ламп.
    c = mix(vec3(lum), c, .8 - .3 * fear) * mix(vec3(.91, .96, 1.03), vec3(1.05, 1.0, .92), smoothstep(.05, .6, lum));
    c = pow(max(c - .008, 0.), vec3(.95)) * 1.04 + vec3(.012, .012, .015);
    c *= brightness;

    // Виньетка, которая «сжимается» при испуге и слегка пульсирует.
    float lens = dot(from_center, from_center);
    float pulse = .5 + .5 * sin(tick * 6.);
    c *= 1. - (.32 + .3 * fear + .06 * fear * pulse) * smoothstep(.06, .52, lens);

    // Плёночное зерно, сильнее в тенях.
    float g = hash(floor(uv / unit) + fract(tick * 13.1) * vec2(91.7, 37.3)) - .5;
    c += g * (.024 + .03 * fear) * (1. - smoothstep(0., .5, lum));
    result = vec4(max(c, 0.), 1.);
}
