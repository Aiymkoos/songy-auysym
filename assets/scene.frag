#version 130
// Поверхности здания. Цвет вершины — чистый цвет материала (albedo),
// номер материала закодирован в целой части UV.x (см. tools/build_site.py).
#pragma include "lighting.glsl"

uniform sampler2D p3d_Texture0;   // мелкое зерно поверхности
uniform sampler2D patina;         // крупные пятна износа
uniform sampler2D floor_light;    // запечённые тени предметов на полу
uniform mat4 p3d_ViewMatrixInverse;
uniform float tick;
in vec3 world, normal, tint;
in vec2 uv;
out vec4 result;

void main(){
    vec3 n = normalize(normal);
    vec3 eye_pos = p3d_ViewMatrixInverse[3].xyz;
    vec3 eye = normalize(eye_pos - world);
    vec3 albedo = tint * texture(p3d_Texture0, uv).rgb;
    int material = int(floor(uv.x / 64.));
    vec2 plane = abs(n.z) > .62 ? world.xy : vec2(abs(n.x) > .62 ? world.y : world.x, world.z);
    vec3 wear = texture(patina, plane * .29).rgb;
    float pits = texture(patina, plane * 1.25).g;
    float grazing = pow(1. - clamp(dot(eye, n), 0., 1.), 3.);
    float reflection = 0.;

    if(material == 1){            // стены: грязь у пола и отслоившаяся краска
        float base = world.z + (world.x > 14. && world.y > 8. ? 2.7 : 0.);
        float grime = (1. - smoothstep(.1, 1.2, base)) * (.18 + .30*wear.r);
        float flake = smoothstep(.71, .83, wear.r*.56 + pits*.44);
        albedo *= .86 + .26*wear.r + .12*(pits - .5) - grime;
        albedo = mix(albedo, albedo*vec3(.93, .70, .53), flake*.6);
    } else if(material == 2){     // пол: швы плит и отражение окна в мокром бетоне
        vec2 seam = abs(fract(world.xy/2.4 + .5) - .5) * 2.4;
        float joint = 1. - smoothstep(.003, .016, min(seam.x, seam.y));
        albedo *= .82 + .28*wear.r + .17*(pits - .5) - .32*joint;
        vec3 mirror = reflect(-eye, n);
        float far_y = world.x < -8. ? 12.76 : 18.77;
        float center = world.x < -8. ? -15.6 : 3.;
        float half_w = world.x < -8. ? 2.55 : 3.45;
        float t = (far_y - world.y) / max(.02, mirror.y);
        vec3 hit = world + t * mirror;
        float pane = (1. - smoothstep(half_w - .15, half_w + .18, abs(hit.x - center))) *
                     (1. - smoothstep(.65, 1.23, abs(hit.z - 2.5))) * step(.02, mirror.y) * step(2.1, world.y);
        float mullion = smoothstep(.017, .115, abs(fract((hit.x - center)/1.34 + .5) - .5));
        reflection = pane * mullion * (.03 + .16*grazing) * smoothstep(.19, .72, wear.r);
    } else if(material == 3){     // металл: блик под скользящим углом
        albedo *= .85 + .3*wear.b;
    } else if(material == 4){     // картон и дерево
        albedo *= .82 + .32*wear.b + .12*(pits - .5);
    }

    // Мягкие контактные тени под стеллажами склада и столом охраны.
    vec2 rack = abs(vec2(abs(world.x - 2.45) - 5.25, abs(world.y - 11.6) - 4.3)) - vec2(1.84, .74);
    float rack_shade = 1. - smoothstep(0., .96, length(max(rack, 0.)));
    vec2 desk = abs(world.xy - vec2(-15.6, 11.14)) - vec2(4.25, .70);
    float desk_shade = 1. - smoothstep(0., .66, length(max(desk, 0.)));
    float contact = 1. - .43*max(rack_shade, desk_shade) * (1. - smoothstep(.03, .45, abs(world.z))) * max(0., n.z);

    float lamp_near;
    vec3 light = site_light(world, n, lamp_near);
    vec3 color = albedo * light * contact;
    if(material == 3) color += vec3(.05, .07, .066) * grazing * light;
    if(material == 2){
        float sky = texture(floor_light, (world.xy + vec2(24., 16.)) / vec2(48., 38.)).r;
        color *= mix(.42, 1., sky);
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

    if(material < 5) color = site_darkness(color, world, eye_pos);
    result = vec4(clamp(color, 0., 1.), 1.);
}
