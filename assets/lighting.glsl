// Общее освещение станции. Подключается в scene.frag и prop.frag через
//   #pragma include "lighting.glsl"
// Все значения задаются из lighting.py (класс Lights) на узле render.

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

// Тот же «небесный» множитель, что использовался при запекании модели:
// верхние грани светлее, боковые немного темнее.
float site_tone(vec3 n){
    return .78 + .22*max(0., n.z) + .11*n.y + .055*n.x;
}

// Возвращает падающий свет в точке P с нормалью N.
// lamp_near — яркость ближайшей потолочной лампы (для светящихся трубок), -1 если её нет рядом.
vec3 site_light(vec3 P, vec3 N, out float lamp_near){
    float t = site_tone(N);
    vec3 light = vec3(.40, .50, .56) * ambient * t;
    lamp_near = -1.;
    for(int i = 0; i < 24; i++){
        if(float(i) >= lamp_count) break;
        vec4 box = lamp_box[i];
        if(P.x < box.x || P.x > box.y || P.y < box.z || P.y > box.w) continue;
        vec3 L = lamp_pos[i].xyz - P;
        float d = length(L);
        // Затухание как в запекании: 1.28 / (1 + 0.29·d²), вертикаль сжата.
        float att = 1.28 / (1. + .29*(L.x*L.x + L.y*L.y + .25*L.z*L.z));
        float ndl = max(dot(N, L/max(d, .01))*.55 + .45, 0.);
        light += lamp_col[i].rgb * lamp_col[i].a * att * ndl * t;
        if(d < 1.7) lamp_near = max(lamp_near, lamp_col[i].a);
    }
    for(int j = 0; j < 8; j++){
        if(float(j) >= emer_count) break;
        vec3 L = emer_pos[j].xyz - P;
        float d = length(L);
        float ndl = max(dot(N, L/max(d, .01))*.6 + .4, 0.);
        light += emer_color * emer_pos[j].w * 2.4 / (1. + .5*d*d) * ndl;
    }
    if(sensor.w > 0.){
        vec3 L = sensor.xyz - P;
        float d = length(L);
        light += vec3(1., .12, .06) * sensor.w * 1.3 / (1. + 1.6*d*d);
    }
    // Фонарь: яркое ядро и мягкий ореол, обратный квадрат расстояния.
    vec3 delta = P - torch_pos;
    float dist = max(.04, length(delta));
    vec3 ray = delta / dist;
    float ct = dot(ray, torch_dir);
    float cone = smoothstep(.905, .985, ct) + .24*smoothstep(.72, .92, ct);
    float facing = max(0., dot(N, -ray));
    // Вплотную к стене пятно мягче, чтобы не «выжигать» кадр.
    float close = .35 + .65*smoothstep(.2, 1.6, dist);
    light += torch_on * cone * (.8*facing + .2) * 3.6 * close / (1. + .24*dist*dist) * vec3(1., .9, .74);
    // Рядом с фигурой свет «проваливается».
    float dv = distance(P, visitor.xyz);
    light *= 1. - visitor.w * .85 * (1. - smoothstep(.5, 2.8, dv));
    return light;
}

// Мягкое ограничение ярких участков (вместо резкого обрезания в белое)
// и уход дальних поверхностей в почти чёрную темноту.
vec3 site_darkness(vec3 color, vec3 P, vec3 eye){
    vec3 over = max(color - .72, 0.);
    color = min(color, .72) + .28 * (1. - exp(-over / .28));
    float haze = 1. - exp(-.046 * length(P - eye));
    return mix(color, vec3(.006, .009, .011), haze);
}
