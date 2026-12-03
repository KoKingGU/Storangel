// Storangel — пятно света от огня на полу подземелья (дешёвая замена настоящим источникам света).
// Все пятна этажа — один MultiMesh: цвет пятна — цвет экземпляра, альфа — случайное зерно мерцания.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform float intensity = 0.5;

varying vec4 inst;

void vertex() {
	inst = INSTANCE_CUSTOM;
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float fall = 1.0 - smoothstep(0.0, 1.0, r);
	fall *= fall;
	float seed = inst.a * 61.0;
	float flick = 0.86 + 0.09 * sin(TIME * 7.3 + seed) + 0.05 * sin(TIME * 13.1 + seed * 2.3);
	ALBEDO = inst.rgb * fall * intensity * flick;
}
