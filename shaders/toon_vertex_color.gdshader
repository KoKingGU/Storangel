// Storangel — общий toon-шейдер для всех модулей (Godot 4.x).
// Цвет берётся из вершинных цветов (COLOR_0 из .glb), свет квантуется в 2–3 тона.
// Смена настроения локации: меняй tint / saturation / shadow-цвет в WorldEnvironment,
// формы и модули остаются те же — игра выглядит цельно.
shader_type spatial;
render_mode cull_back, specular_disabled;

uniform vec4 tint : source_color = vec4(1.0);          // общий оттенок биома
uniform float saturation : hint_range(0.0, 2.0) = 1.1;
uniform float brightness : hint_range(0.0, 2.0) = 1.0;
uniform float band_mid : hint_range(0.0, 1.0) = 0.12;   // граница тень/свет
uniform float band_high : hint_range(0.0, 1.0) = 0.6;   // граница свет/блик
uniform float band_softness : hint_range(0.001, 0.2) = 0.03;
uniform float mid_level : hint_range(0.0, 1.0) = 0.7;   // яркость среднего тона
uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_strength = 0.0;
uniform float rim_strength : hint_range(0.0, 1.0) = 0.15;
uniform vec4 rim_color : source_color = vec4(1.0, 0.93, 0.7, 1.0);

void fragment() {
	// Godot при импорте .glb ещё раз переводит вершинные цвета из sRGB в линейные,
	// а в файле они уже линейные. Возвращаем исходные значения палитры.
	vec3 c = pow(COLOR.rgb, vec3(1.0 / 2.2)) * tint.rgb * brightness;
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	ALBEDO = mix(vec3(l), c, saturation);
	ROUGHNESS = 1.0;
	EMISSION = emission_color.rgb * emission_strength;
}

void light() {
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * ATTENUATION;
	float lit = mid_level * smoothstep(band_mid - band_softness, band_mid + band_softness, ndl)
	          + (1.0 - mid_level) * smoothstep(band_high - band_softness, band_high + band_softness, ndl);
	DIFFUSE_LIGHT += lit * LIGHT_COLOR / PI;
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	DIFFUSE_LIGHT += step(0.5, rim) * rim_strength * lit * rim_color.rgb * LIGHT_COLOR / PI;
}
