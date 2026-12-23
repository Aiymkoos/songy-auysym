#version 130
// Лёгкая «пыльная дымка» в свете лампы: края конуса тают, вблизи камеры конус исчезает.
uniform float level;                 // яркость лампы 0..1 (мерцание, отключение)
uniform mat4 p3d_ViewMatrixInverse;
in vec3 world, normal;
in vec4 tint;
out vec4 result;
void main(){
    vec3 eye = p3d_ViewMatrixInverse[3].xyz;
    vec3 V = normalize(eye - world);
    float edge = smoothstep(.0, .75, abs(dot(normalize(normal), V)));
    float near = smoothstep(.35, 1.8, distance(eye, world));
    float far = 1. - smoothstep(7., 17., distance(eye, world));
    result = vec4(tint.rgb * tint.a * edge * near * far * level, 1.);
}
