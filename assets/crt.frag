#version 130
// Изображение камеры наблюдения: усиление ночной съёмки, чёрно-белый люминофор,
// строки развёртки, зерно и полоса помех (damage = 1 на «аномальном» канале).
uniform sampler2D p3d_Texture0;
uniform float tick, damage;
uniform float jam;               // 1 — канал забит помехами («Последний час»)
in vec2 uv;
out vec4 result;
void main(){
    float band = step(.974, sin(uv.y*40. + tick*2.5));
    vec2 p = uv + vec2(damage*band*.012, 0.);
    // Камеры видят в темноте лучше глаза: сигнал усиливается с мягким пределом.
    vec3 raw = texture(p3d_Texture0, p).rgb;
    vec3 c = 1. - exp(-raw * 4.2);
    float y = dot(c, vec3(.27, .62, .11));
    float grain = fract(sin(dot(floor(uv*vec2(480, 288)) + floor(tick*12.), vec2(12.9898, 78.233))) * 43758.5453);
    float lines = .94 + .06*cos(uv.y*1250.)*(1. - smoothstep(.002, .008, fwidth(uv.y)));
    float vig = 1. - .26*dot(uv - .5, uv - .5)*2.;
    vec3 color = vec3(.42, .44, .45)*(y + .035) + c*.42 + grain*(.03 + .05*damage);
    float roll = .75 + .25*sin(uv.y*9. - tick*6.);
    color = mix(color, vec3(.29, .32, .33)*(.25 + grain)*roll + color*.10, jam);
    result = vec4(color*lines*vig, 1.);
}
