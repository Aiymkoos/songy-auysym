#version 130
// Модели Poly Haven (PBR): передаёт базис касательного пространства для карты рельефа.
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec3 p3d_Normal;
in vec4 p3d_Tangent;
in vec2 p3d_MultiTexCoord0;
out vec3 world;
out vec4 tint;
out vec2 uv;
out mat3 tbn;
void main(){
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    world = (p3d_ModelMatrix * p3d_Vertex).xyz;
    mat3 to_world = mat3(p3d_ModelMatrix);
    vec3 n = normalize(to_world * p3d_Normal);
    vec3 t = to_world * p3d_Tangent.xyz;
    t = length(t) > 1e-4 ? normalize(t - n * dot(n, t)) : vec3(1., 0., 0.);
    vec3 b = cross(n, t) * (p3d_Tangent.w < 0. ? -1. : 1.);
    tbn = mat3(t, b, n);
    tint = p3d_Color;
    uv = p3d_MultiTexCoord0;
}
