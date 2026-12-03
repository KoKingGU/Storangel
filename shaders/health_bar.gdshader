// Полоска здоровья над целью: квадрат всегда смотрит в камеру, рамка + заливка + «след» урона.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_test_disabled, blend_mix, shadows_disabled;

uniform float value : hint_range(0.0, 1.0) = 1.0;   // текущее здоровье
uniform float lag : hint_range(0.0, 1.0) = 1.0;     // светлый след, догоняет value
uniform float alpha : hint_range(0.0, 1.0) = 1.0;
uniform vec4 fill_color : source_color = vec4(0.86, 0.12, 0.22, 1.0);
uniform vec4 lag_color : source_color = vec4(1.0, 0.85, 0.6, 1.0);
uniform vec4 back_color : source_color = vec4(0.08, 0.05, 0.1, 0.85);
uniform vec4 frame_color : source_color = vec4(0.95, 0.78, 0.45, 1.0);
uniform vec2 size = vec2(1.0, 0.12);

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}

void fragment() {
	vec2 px = UV * size;
	float border = 0.018;
	bool frame = px.x < border || px.y < border || px.x > size.x - border || px.y > size.y - border;
	vec4 c = back_color;
	float x = (px.x - border) / (size.x - 2.0 * border);
	if (x < lag) c = lag_color;
	if (x < value) c = fill_color * vec4(vec3(1.0 + 0.25 * (1.0 - UV.y)), 1.0);
	if (frame) c = frame_color;
	ALBEDO = c.rgb;
	ALPHA = c.a * alpha;
}
