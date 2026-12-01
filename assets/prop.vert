#version 130
// Вершинный шейдер для отдельных предметов: постеры, надписи, вентилятор,
// фигура, пальто, следы. Передаёт цвет вершины вместе с альфой.
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec3 p3d_Normal;
in vec2 p3d_MultiTexCoord0;
out vec3 world, normal;
out vec4 tint;
out vec2 uv;
void main(){
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    world = (p3d_ModelMatrix * p3d_Vertex).xyz;
    normal = mat3(p3d_ModelMatrix) * p3d_Normal;
    tint = p3d_Color;
    uv = p3d_MultiTexCoord0;
}
