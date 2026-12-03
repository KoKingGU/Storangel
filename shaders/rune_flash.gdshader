// Storangel — вспышка руны при ударе гримуаром: круг заклинания из колец, лучей и ромбов.
// Рисуется прямо из UV (без текстуры), светится поверх сцены (blend_add), гаснет по параметру fade.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec4 color : source_color = vec4(1.0, 0.32, 0.22, 1.0);   // малиновый
uniform vec4 core : source_color = vec4(1.0, 0.78, 0.38, 1.0);    // золото
uniform float fade : hint_range(0.0, 1.0) = 1.0;
uniform float spin = 0.0;                                           // поворот узора, оборотов

float band(float x, float c, float w) { return 1.0 - smoothstep(0.0, w, abs(x - c)); }

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float r = length(p);
	float a = atan(p.y, p.x) + spin * 6.2831;
	float ring = band(r, 0.92, 0.035) + band(r, 0.78, 0.02) + band(r, 0.38, 0.03);
	float rays = band(fract(a / 6.2831 * 8.0), 0.5, 0.03) * step(0.38, r) * step(r, 0.78);
	// ромбы между кольцами
	float k = fract(a / 6.2831 * 8.0 + 0.5) - 0.5;
	float dia = 1.0 - smoothstep(0.05, 0.08, abs(k) * 2.2 + abs(r - 0.85) * 1.6);
	// маленький «глаз» в центре
	float eye = 1.0 - smoothstep(0.13, 0.16, length(vec2(p.x * 0.7, p.y * 1.4)));
	float m = clamp(ring + rays + dia, 0.0, 1.0);
	vec3 c = color.rgb * m + core.rgb * (eye + band(r, 0.38, 0.03));
	float glow = exp(-r * 2.5) * 0.25;
	ALBEDO = (c + color.rgb * glow) * 1.6 * fade * step(r, 1.0);
	ALPHA = 1.0;
}
