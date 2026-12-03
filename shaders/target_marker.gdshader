// Метка захваченной цели: кольцо на земле с четырьмя вращающимися засечками, пульсирует.
shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, shadows_disabled, depth_draw_never;

uniform vec4 color : source_color = vec4(1.0, 0.25, 0.35, 1.0);
uniform float spin = 1.2;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float a = atan(p.y, p.x) + TIME * spin;
	float pulse = 0.5 + 0.5 * sin(TIME * 5.0);
	float ring = smoothstep(0.035, 0.0, abs(r - 0.78)) ;
	float ticks = step(0.86, cos(a * 4.0)) * smoothstep(0.06, 0.0, abs(r - 0.92));
	float glow = smoothstep(0.25, 0.0, abs(r - 0.78)) * 0.25 * (0.6 + 0.4 * pulse);
	float m = max(max(ring, ticks), glow);
	ALBEDO = mix(color.rgb, vec3(1.0, 0.85, 0.7), ring * 0.35 * pulse);
	ALPHA = clamp(m, 0.0, 1.0) * color.a;
}
