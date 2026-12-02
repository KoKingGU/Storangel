// Storangel — toon-шейдер для персонажей (Godot 4.x).
// Свет тот же, что в toon_vertex_color.gdshader (light() держать одинаковым), чтобы персонаж
// и локация освещались одними тонами. Отличие: цвет берётся из параметра albedo
// (цвет материала из .glb персонажа), а не из вершин.
// Двусторонний: у юбки и перепонок крыльев видна изнанка.
shader_type spatial;
render_mode cull_disabled, specular_disabled;

uniform vec4 albedo : source_color = vec4(1.0);
uniform vec4 tint : source_color = vec4(1.0);          // общий оттенок биома
uniform float saturation : hint_range(0.0, 2.0) = 1.0;
uniform float brightness : hint_range(0.0, 2.0) = 1.0;
uniform float band_mid : hint_range(0.0, 1.0) = 0.12;   // граница тень/свет
uniform float band_high : hint_range(0.0, 1.0) = 0.6;   // граница свет/блик
uniform float band_softness : hint_range(0.001, 0.2) = 0.03;
uniform float mid_level : hint_range(0.0, 1.0) = 0.7;   // яркость среднего тона
uniform float rim_strength : hint_range(0.0, 1.0) = 0.25;
uniform vec4 rim_color : source_color = vec4(1.0, 0.93, 0.7, 1.0);

void fragment() {
	vec3 c = albedo.rgb * tint.rgb * brightness;
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	ALBEDO = mix(vec3(l), c, saturation);
	ROUGHNESS = 1.0;
}

void light() {
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * ATTENUATION;
	float lit = mid_level * smoothstep(band_mid - band_softness, band_mid + band_softness, ndl)
	          + (1.0 - mid_level) * smoothstep(band_high - band_softness, band_high + band_softness, ndl);
	DIFFUSE_LIGHT += lit * LIGHT_COLOR / PI;
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	DIFFUSE_LIGHT += step(0.5, rim) * rim_strength * lit * rim_color.rgb * LIGHT_COLOR / PI;
}
