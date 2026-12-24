#version 130
// Двор за проходной (yard.py): стены, мокрый асфальт с лужами, рассветное небо и дальние силуэты.
// Освещение то же, что в здании, но со своими лампами и дымкой.
#pragma include "lighting.glsl"

uniform sampler2D wall_d, wall_nr, floor_d, floor_nr, metal_d, metal_nr;
uniform mat4 p3d_ViewMatrixInverse;
uniform float tick;
in vec3 world, normal, tint;
in vec2 uv;
out vec4 result;

vec2 plane_uv(vec3 n, vec3 p){
    vec3 a = abs(n);
    if(a.z > a.x && a.z > a.y) return p.xy;
    return a.x > a.y ? p.yz : p.xz;
}
vec3 plane_normal(vec3 n, vec3 m){
    vec3 a = abs(n);
    if(a.z > a.x && a.z > a.y) return normalize(vec3(m.x, m.y, m.z * sign(n.z)));
    if(a.x > a.y) return normalize(vec3(m.z * sign(n.x), m.x, m.y));
    return normalize(vec3(m.x, m.z * sign(n.y), m.y));
}
vec3 detail(sampler2D tex, vec2 at){
    return texture(tex, at).rgb / max(textureLod(tex, vec2(.5), 12.).rgb, vec3(.05));
}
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
float fbm(vec2 p){ return .5*vnoise(p) + .28*vnoise(p*2.1 + 4.3) + .14*vnoise(p*4.3 + 9.1) + .08*vnoise(p*8.9 + 2.7); }

// Небо: у горизонта пыльно-розовая полоса рассвета, выше — серо-синие слоистые облака.
vec3 sky(vec2 at){
    float h = clamp((at.y + 1.) / 46., 0., 1.);
    vec3 c = mix(vec3(.60, .375, .315), vec3(.33, .27, .285), smoothstep(.08, .52, h));
    c = mix(c, vec3(.135, .14, .165), smoothstep(.45, 1., h));
    float cloud = fbm(vec2(at.x * .045, at.y * .15) + 3.);
    c = mix(c, c * vec3(.55, .56, .62), smoothstep(.42, .68, cloud) * .8);
    return c + vec3(.10, .05, .035) * smoothstep(.52, .75, fbm(vec2(at.x * .06 + 8., at.y * .22))) * (1. - smoothstep(.1, .5, h));
}

void main(){
    int material = int(floor(uv.x / 64.));
    if(material == 9){ result = vec4(sky(vec2(world.x, abs(world.z))), 1.); return; }
    vec3 n = normalize(normal), eye = p3d_ViewMatrixInverse[3].xyz;
    if(material == 10){                      // дальние силуэты: чем выше, тем меньше дымки
        float mist = 1. - exp(-.028 * distance(world, eye));
        vec3 c = tint * (.7 + .3 * n.x);
        result = vec4(mix(c, mix(vec3(.40, .285, .26), haze.rgb, clamp(abs(world.z) / 16., 0., 1.)), mist), 1.);
        return;
    }
    if(material == 5){ result = vec4(tint, 1.); return; }
    vec3 V = normalize(eye - world), N = n, albedo = tint;
    vec2 p = plane_uv(n, world);
    float gloss = .15, alpha = 1.;
    if(material == 1){
        vec4 nr = texture(wall_nr, p / 2.2);
        albedo *= mix(vec3(1.), detail(wall_d, p / 2.2), .9);
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .8));
        albedo *= 1. - .34*smoothstep(.45, .85, vnoise(vec2(p.x * 1.7, p.y * .16)));      // подтёки
        albedo *= .62 + .38*smoothstep(.0, 1.1, abs(world.z));
        gloss = .3;
    } else if(material == 3){
        vec4 nr = texture(metal_nr, p / 1.25);
        albedo *= mix(vec3(1.), detail(metal_d, p / 1.25), .5);
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .6));
        gloss = .55;
    } else if(material == 2){                // мокрый асфальт: трещины, пятна и лужи
        vec4 nr = texture(floor_nr, world.xy / 2.4);
        albedo *= mix(vec3(1.), detail(floor_d, world.xy / 2.4), .85) * (.72 + .5*fbm(world.xy * .7));
        N = normalize(mix(n, plane_normal(n, nr.rgb*2. - 1.), .85));
        float crack = abs(fbm(world.xy * .55 + 20.) - .46);
        albedo *= .55 + .45*smoothstep(.0, .012, crack);
        float puddle = smoothstep(.50, .565, fbm(world.xy * .34 + 5.2));
        gloss = mix(.66, .96, puddle);
        // Рябь от дождя.
        vec2 cell = floor(world.xy * 2.2);
        vec2 drop = fract(world.xy * 2.2) - .3 - .4*vec2(hash21(cell), hash21(cell + 7.));
        float ring = sin(length(drop) * 46. - (tick * 1.3 + hash21(cell + 3.)) * 6.283) * exp(-length(drop) * 9.);
        N = normalize(mix(N, normalize(n + vec3(drop * ring * .5, 0.)), puddle));
        float grazing = pow(1. - clamp(dot(V, n), 0., 1.), 3.);
        alpha = 1. - max(puddle * mix(.42, .88, grazing), .5 * grazing * (1. - puddle));
    }
    vec3 spec;
    float lamp_near;
    vec3 light = site_light(world, N, V, gloss, spec, lamp_near);
    vec3 color = albedo * light + spec * (material == 2 ? .16 : .1);
    vec3 over = max(color - .72, 0.);
    color = min(color, .72) + .28 * (1. - exp(-over / .28));
    color = mix(color, haze.rgb, 1. - exp(-haze.a * distance(world, eye)));
    result = vec4(clamp(color, 0., 1.), alpha);
}
