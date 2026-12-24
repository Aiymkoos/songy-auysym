// Общее освещение станции. Подключается в scene.frag, prop.frag и model.frag:
//   #pragma include "lighting.glsl"
// Значения задаются из lighting.py (лампы) и world.py (фонарь, фигура, датчик).

uniform vec4 lamp_pos[24];   // xyz — положение лампы
uniform vec4 lamp_col[24];   // rgb — цвет, a — текущая яркость 0..1 (мерцание, отключение)
uniform vec4 lamp_box[24];   // xmin, xmax, ymin, ymax — помещение, которое освещает лампа
uniform float lamp_count;
uniform vec4 emer_pos[8];    // xyz — аварийная лампа, w — яркость
uniform float emer_count;
uniform vec3 emer_color;
uniform float ambient;       // рассеянный свет (в блэкаут почти ноль)
uniform vec3 torch_pos, torch_dir;
uniform float torch_on;      // фонарь игрока 0..1 (мигает рядом с угрозой)
uniform vec4 visitor;        // xyz — фигура, w — сила «ауры тьмы» вокруг неё
uniform vec4 sensor;         // xyz — датчик С-2, w — красная вспышка
uniform sampler2DShadow torch_shadow;   // карта глубины с точки фонаря
uniform mat4 torch_matrix;              // мир → текстура карты глубины
uniform float torch_shadow_on;
uniform vec4 haze;            // цвет и плотность дымки: внутри почти чёрная, во дворе рассветная

// Тот же «небесный» множитель, что использовался при запекании модели:
// верхние грани светлее, боковые немного темнее.
float site_tone(vec3 n){
    return .78 + .22*max(0., n.z) + .11*n.y + .055*n.x;
}

// Видна ли точка из фонаря (1 — освещена, 0 — в тени). Мягкие края: 4 выборки.
float torch_visibility(vec3 P, vec3 N){
    if(torch_shadow_on < .5) return 1.;
    vec4 clip = torch_matrix * vec4(P + N*.09, 1.);
    if(clip.w <= 0.) return 1.;
    vec3 s = clip.xyz / clip.w;
    if(s.x < 0. || s.x > 1. || s.y < 0. || s.y > 1. || s.z > 1.) return 1.;
    s.z -= .0015;
    vec2 texel = vec2(1. / 1024.);
    float v = texture(torch_shadow, vec3(s.xy + texel*vec2(-.8, -.4), s.z))
            + texture(torch_shadow, vec3(s.xy + texel*vec2(.4, -.8), s.z))
            + texture(torch_shadow, vec3(s.xy + texel*vec2(.8, .4), s.z))
            + texture(torch_shadow, vec3(s.xy + texel*vec2(-.4, .8), s.z));
    return v * .25;
}

// Блик Блинна–Фонга: gloss 0 — матовая поверхность, 1 — глянцевая.
float site_gloss(vec3 N, vec3 L, vec3 V, float gloss){
    vec3 H = normalize(L + V);
    float power = mix(6., 90., gloss * gloss);
    return pow(max(dot(N, H), 0.), power) * gloss * (power + 8.) / 40.;
}

// Падающий свет в точке P с нормалью N (V — направление к глазу).
// spec — сумма бликов, lamp_near — яркость ближайшей потолочной лампы (-1, если её нет рядом).
vec3 site_light(vec3 P, vec3 N, vec3 V, float gloss, out vec3 spec, out float lamp_near){
    float t = site_tone(N);
    vec3 light = vec3(.54, .56, .63) * ambient * t * 1.8;
    spec = vec3(0.);
    lamp_near = -1.;
    for(int i = 0; i < 24; i++){
        if(float(i) >= lamp_count) break;
        vec4 box = lamp_box[i];
        if(P.x < box.x || P.x > box.y || P.y < box.z || P.y > box.w) continue;
        vec3 L = lamp_pos[i].xyz - P;
        float d = length(L);
        L /= max(d, .01);
        // Затухание как в запекании: 1.28 / (1 + 0.29·d²), вертикаль сжата.
        vec3 R = lamp_pos[i].xyz - P;
        float att = 2.8 / (1. + .15*(R.x*R.x + R.y*R.y + .3*R.z*R.z));
        float ndl = max(dot(N, L)*.55 + .45, 0.);
        vec3 c = lamp_col[i].rgb * lamp_col[i].a * att;
        light += c * ndl * t;
        spec += c * site_gloss(N, L, V, gloss) * max(dot(N, L), 0.);
        if(d < 1.7) lamp_near = max(lamp_near, lamp_col[i].a);
    }
    for(int j = 0; j < 8; j++){
        if(float(j) >= emer_count) break;
        vec3 L = emer_pos[j].xyz - P;
        float d = length(L);
        L /= max(d, .01);
        float ndl = max(dot(N, L)*.6 + .4, 0.);
        vec3 c = emer_color * emer_pos[j].w * 2.4 / (1. + .5*d*d);
        light += c * ndl;
        spec += c * site_gloss(N, L, V, gloss) * .5;
    }
    if(sensor.w > 0.){
        vec3 L = sensor.xyz - P;
        float d = length(L);
        light += vec3(1., .12, .06) * sensor.w * 1.3 / (1. + 1.6*d*d);
    }
    // Фонарь: яркое ядро и мягкий ореол, обратный квадрат расстояния, тени.
    if(torch_on > 0.){
        vec3 delta = P - torch_pos;
        float dist = max(.04, length(delta));
        vec3 ray = delta / dist;
        float ct = dot(ray, torch_dir);
        float cone = smoothstep(.905, .985, ct) + .24*smoothstep(.72, .92, ct);
        if(cone > 0.){
            float facing = max(0., dot(N, -ray));
            float close = .35 + .65*smoothstep(.2, 1.6, dist);
            float shadow = torch_visibility(P, N);
            // Вблизи яркость ограничена, иначе светлая стена выгорает в белое; дальний свет почти не меняется.
            float beam = 4. * close / (1. + .24*dist*dist);
            beam /= 1. + .7 * beam;
            vec3 c = torch_on * cone * shadow * beam * vec3(1., .9, .74);
            light += c * (.8*facing + .2);
            spec += c * site_gloss(N, -ray, V, gloss) * facing;
        }
    }
    // Рядом с фигурой свет «проваливается».
    float dv = distance(P, visitor.xyz);
    float aura = 1. - visitor.w * .85 * (1. - smoothstep(.5, 2.8, dv));
    spec *= aura;
    return light * aura;
}

// Мягкое ограничение ярких участков (вместо резкого обрезания в белое)
// и уход дальних поверхностей в почти чёрную темноту.
vec3 site_darkness(vec3 color, vec3 P, vec3 eye){
    vec3 over = max(color - .72, 0.);
    color = min(color, .72) + .28 * (1. - exp(-over / .28));
    return mix(color, haze.rgb, 1. - exp(-haze.a * length(P - eye)));
}
