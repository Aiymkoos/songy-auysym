#version 130
// Поверхности здания. Цвет вершины — цвет материала, номер материала
// закодирован в целой части UV.x (см. tools/build_site.py).
// Стены, пол, потолок и металл покрываются фототекстурами Poly Haven (CC0)
// с проекцией по трём осям мира (triplanar): UV-развёртка не нужна.
#pragma include "lighting.glsl"

uniform sampler2D p3d_Texture0;   // мелкое зерно (для остальных материалов)
uniform sampler2D floor_light;    // запечённые тени предметов на полу
uniform sampler2D wall_d, wall_nr, floor_d, floor_nr, lino_d, lino_nr;
uniform sampler2D ceil_d, ceil_nr, metal_d, metal_nr, rust_d, rust_nr;
uniform mat4 p3d_ViewMatrixInverse;
uniform vec4 guard_room;          // прямоугольник караулки: там линолеум
in vec3 world, normal, tint;
in vec2 uv;
out vec4 result;

// Проекция на плоскость, перпендикулярную главной оси нормали.
vec2 plane_uv(vec3 n, vec3 p){
    vec3 a = abs(n);
    if(a.z > a.x && a.z > a.y) return p.xy;
    if(a.x > a.y) return vec2(p.y, p.z);
    return vec2(p.x, p.z);
}

// Нормаль из карты рельефа (касательное пространство) в мировое.
vec3 plane_normal(vec3 n, vec3 m){
    vec3 a = abs(n);
    if(a.z > a.x && a.z > a.y) return normalize(vec3(m.x, m.y, m.z * sign(n.z)));
    if(a.x > a.y) return normalize(vec3(m.z * sign(n.x), m.x, m.y));
    return normalize(vec3(m.x, m.z * sign(n.y), m.y));
}

// Фототекстура как «деталь» поверх цвета вершины: средний цвет текстуры
// (самый маленький мип-уровень) нормирует её, поэтому палитра игры сохраняется.
vec3 detail(sampler2D tex, vec2 at){
    vec3 c = texture(tex, at).rgb;
    vec3 mean = textureLod(tex, vec2(.5), 12.).rgb;
    return c / max(mean, vec3(.05));
}

// Шум значений: пятна грязи, подтёки и лужи без текстур (координаты мира).
float hash21(vec2 p){
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vnoise(vec2 p){
    vec2 i = floor(p), f = fract(p);
    f = f*f*(3. - 2.*f);
    return mix(mix(hash21(i), hash21(i + vec2(1., 0.)), f.x), mix(hash21(i + vec2(0., 1.)), hash21(i + vec2(1., 1.)), f.x), f.y);
}
float fbm(vec2 p){ return .55*vnoise(p) + .3*vnoise(p*2.1 + 4.3) + .15*vnoise(p*4.7 + 9.1); }

void main(){
    vec3 n = normalize(normal);
    vec3 eye_pos = p3d_ViewMatrixInverse[3].xyz;
    vec3 V = normalize(eye_pos - world);
    int material = int(floor(uv.x / 64.));
    vec3 albedo = tint;
    vec3 N = n;
    float gloss = .08;
    float reflection = 0.;
    vec2 p = plane_uv(n, world);

    if(material == 1){                       // стены: окрашенная штукатурка
        vec2 at = p / 2.0;
        vec4 nr = texture(wall_nr, at);
        albedo = tint * mix(vec3(1.), detail(wall_d, at), .85);
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .8));
        gloss = (1. - nr.a) * .55;
        float base = world.z + (world.x > 14. && world.y > 8. ? 2.7 : 0.);
        albedo *= 1. - (1. - smoothstep(.05, 1.0, base)) * .25;   // грязь у пола
        // Вертикальные подтёки от труб и швов и пятна сырости.
        float streak = vnoise(vec2(p.x * 2.6, p.y * .2));
        float damp = fbm(p * .55);
        albedo *= 1. - .17*smoothstep(.55, .9, streak) - .12*smoothstep(.55, .85, damp);
    } else if(material == 2){                // пол: бетон, в караулке линолеум
        bool lino = world.x > guard_room.x && world.x < guard_room.y && world.y > guard_room.z && world.y < guard_room.w;
        vec2 at = p / (lino ? 2.0 : 3.0);
        vec4 nr = lino ? texture(lino_nr, at) : texture(floor_nr, at);
        albedo = lino ? texture(lino_d, at).rgb * .8 : tint * mix(vec3(1.), detail(floor_d, at), .9);
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .7));
        gloss = (1. - nr.a) * (lino ? .75 : .6);
        // Грязь и мокрые лужи на бетоне: тёмные глянцевые пятна, в которых блестят лампы.
        float dirt = fbm(world.xy * .45);
        albedo *= 1. - .2*smoothstep(.35, .8, dirt);
        float puddle = lino ? 0. : smoothstep(.64, .7, fbm(world.xy * .3 + 11.7)) * (1. - smoothstep(.0, .3, abs(world.z)) * 0.);
        albedo *= 1. - .38*puddle;
        gloss = mix(gloss, .97, puddle);
        N = normalize(mix(N, n, puddle));
        // Отражение окна в мокром полу.
        vec3 mirror = reflect(-V, N);
        float far_y = world.x < -8. ? 12.76 : 18.77;
        float center = world.x < -8. ? -15.6 : 3.;
        float half_w = world.x < -8. ? 2.55 : 3.45;
        float t = (far_y - world.y) / max(.02, mirror.y);
        vec3 hit = world + t * mirror;
        float pane = (1. - smoothstep(half_w - .15, half_w + .18, abs(hit.x - center))) *
                     (1. - smoothstep(.65, 1.23, abs(hit.z - 2.5))) * step(.02, mirror.y) * step(2.1, world.y);
        float grazing = pow(1. - clamp(dot(V, n), 0., 1.), 3.);
        reflection = pane * (.03 + .16*grazing) * gloss + puddle * (.05 + .3*grazing);
    } else if(material == 3){                // металл: крашеный или ржавый
        vec2 at = p / 1.25;
        bool rusty = tint.r > tint.g * 1.5;
        vec4 nr = rusty ? texture(rust_nr, at) : texture(metal_nr, at);
        vec3 d = rusty ? detail(rust_d, at) : detail(metal_d, at);
        d = mix(vec3(dot(d, vec3(.3, .6, .1))), d, rusty ? 1. : .35);   // без бирюзового налёта
        albedo = tint * mix(vec3(1.), d, .8);
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .6));
        gloss = (1. - nr.a) * (rusty ? .3 : .7);
    } else if(material == 8){                // потолок
        vec2 at = p / 2.0;
        vec4 nr = texture(ceil_nr, at);
        albedo = tint * mix(vec3(1.), detail(ceil_d, at), .9) * 1.15;
        albedo *= 1. - .22*smoothstep(.52, .85, fbm(world.xy * .5 + 3.1));   // потёки на потолке
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .8));
        gloss = (1. - nr.a) * .3;
    } else {                                 // остальное: мелкое зерно
        albedo = tint * texture(p3d_Texture0, uv).rgb;
        gloss = material == 4 ? .12 : .25;
    }

    // Мягкие контактные тени под стеллажами склада и столом охраны.
    vec2 rack = abs(vec2(abs(world.x - 2.45) - 5.25, abs(world.y - 11.6) - 4.3)) - vec2(1.84, .74);
    float rack_shade = 1. - smoothstep(0., .96, length(max(rack, 0.)));
    vec2 desk = abs(world.xy - vec2(-15.6, 11.3)) - vec2(4.0, .48);
    float desk_shade = 1. - smoothstep(0., .66, length(max(desk, 0.)));
    float contact = 1. - .43*max(rack_shade, desk_shade) * (1. - smoothstep(.03, .45, abs(world.z))) * max(0., n.z);

    vec3 spec;
    float lamp_near;
    vec3 light = site_light(world, N, V, gloss, spec, lamp_near);
    vec3 color = albedo * light * contact + spec * (material == 3 ? .35 : .12);
    if(material == 2){
        float sky = texture(floor_light, (world.xy + vec2(24., 16.)) / vec2(48., 38.)).r;
        color *= mix(.45, 1., sky);
        color += reflection * vec3(.48, .75, .89) * clamp(ambient * 6., .2, 1.);
    }

    if(material == 5){            // светящиеся трубки и индикаторы
        float level = lamp_near < 0. ? 1. : lamp_near;
        color = tint * mix(.05, 1.25, level);
    } else if(material == 6){     // линза аварийной лампы
        float level = 0.;
        for(int j = 0; j < 8; j++){
            if(float(j) >= emer_count) break;
            if(distance(world, emer_pos[j].xyz) < .55) level = max(level, emer_pos[j].w);
        }
        color = mix(tint * light * .35, vec3(1.25, .2, .1), level);
    } else if(material == 7){     // индикатор датчика С-2
        color = tint * (.35 + 1.6*sensor.w) + vec3(.35, .02, 0.) * sensor.w;
    }

    if(material < 5 || material == 8) color = site_darkness(color, world, eye_pos);
    result = vec4(clamp(color, 0., 1.), 1.);
}
