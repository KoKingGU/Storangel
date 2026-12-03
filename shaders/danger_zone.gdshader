// Область атаки на земле (врагов и босса): круг с ярким краем, заливка растёт к моменту удара.
// mode 0 — область удара (красно-оранжевая): fill 0..1 — сколько осталось до удара, flash — вспышка «сейчас ударит».
// mode 1 — «другое пространство» (нырок босса): тёмно-фиолетовый водоворот.
shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, shadows_disabled, depth_draw_never;

uniform int mode = 0;
uniform vec4 color : source_color = vec4(1.0, 0.32, 0.12, 1.0);
uniform vec4 inner_color : source_color = vec4(1.0, 0.75, 0.3, 1.0);
uniform float fill : hint_range(0.0, 1.0) = 0.0;
uniform float flash : hint_range(0.0, 1.0) = 0.0;
uniform float alpha : hint_range(0.0, 1.0) = 1.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	if (r > 1.0) discard;
	float a = atan(p.y, p.x);
	if (mode == 0) {
		float pulse = 0.5 + 0.5 * sin(TIME * 12.0);
		float edge = smoothstep(0.08, 0.0, abs(r - 0.94));
		float ticks = step(0.7, cos(a * 10.0 - TIME * 3.0)) * smoothstep(0.05, 0.0, abs(r - 0.84));
		float body = 0.18 + 0.12 * pulse;
		float grow = step(r, fill) * 0.35 + smoothstep(0.04, 0.0, abs(r - fill)) * 0.6;
		vec3 c = mix(color.rgb, inner_color.rgb, grow + flash);
		ALBEDO = c;
		ALPHA = clamp(max(max(edge, ticks), body + grow) + flash * 0.4, 0.0, 1.0) * alpha;
	} else {
		float swirl = sin(a * 5.0 + r * 14.0 - TIME * 6.0) * 0.5 + 0.5;
		float hole = smoothstep(1.0, 0.2, r);
		vec3 c = mix(vec3(0.05, 0.0, 0.1), color.rgb, swirl * (1.0 - hole * 0.6));
		c += vec3(0.6, 0.3, 1.0) * smoothstep(0.08, 0.0, abs(r - 0.92));
		ALBEDO = c;
		ALPHA = clamp(hole + smoothstep(0.1, 0.0, abs(r - 0.92)), 0.0, 1.0) * alpha;
	}
}
