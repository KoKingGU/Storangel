// Storangel — общий рисованный шейдер для всех модулей (Godot 4.x, работает и в вебе).
// Повторяет материалы из HadesArena.blend (Art):
//   1) цвет из вершин (палитра по ролям) × крупные «акварельные» пятна (3 оттенка);
//   2) свет квантуется в 3 тона: тень / полутень / свет, граница тона рваная (мелкий шум);
//   3) тень не просто темнее, а холодная сиреневая/сине-зелёная, свет тёплый.
// Освещение окружения (ambient) не используется: весь вид задаётся этими ручками.
// Цвета палитры и ручки — линейные, как в Blender. Рендерер Compatibility (веб) выводит
// ALBEDO × DIFFUSE_LIGHT на экран как есть (уже как sRGB), поэтому множители света
// переводятся в sRGB степенью 1/2.2: (a·b)^(1/2.2) = a^(1/2.2)·b^(1/2.2).
shader_type spatial;
render_mode cull_back, specular_disabled, ambient_light_disabled;

uniform sampler2D noise_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
// Цвет вместо вершинного (для облаков и т.п.), если use_base_color.
uniform bool use_base_color = false;
uniform vec4 base_color = vec4(1.0);  // sRGB, как на экране
uniform vec4 tint : source_color = vec4(1.0);          // общий оттенок биома
uniform float saturation : hint_range(0.0, 2.0) = 1.0;
uniform float brightness : hint_range(0.0, 2.0) = 1.0;

// Тон света: тень / полутень / свет (как градиентная карта в Blender).
uniform vec3 shadow_tint_stone = vec3(0.36, 0.32, 0.54);  // камень, земля, дерево
uniform vec3 shadow_tint_leaf = vec3(0.24, 0.35, 0.45);   // листва и трава
uniform vec3 lit_tint = vec3(1.06, 1.02, 0.92);
uniform float light_gain = 2.2;        // яркость солнца в формуле Blender
uniform float band_low = 0.3;          // граница тень → полутень
uniform float band_high = 0.85;        // граница полутень → свет
uniform float mid_mix = 0.55;          // полутень = смесь тени и света
uniform float edge_noise = 0.35;       // рваность границы тени
uniform float edge_noise_scale = 1.4;  // частота рваности, 1/м

// Пятна-«мазки» цвета.
uniform float mottle_scale = 0.13;     // частота, 1/м
uniform float mottle_low = 0.34;
uniform float mottle_high = 0.68;
uniform vec3 mottle_dark = vec3(0.88, 0.88, 0.906);
uniform vec3 mottle_light = vec3(1.12, 1.109, 1.053);

uniform vec4 emission_color : source_color = vec4(0.0, 0.0, 0.0, 1.0);
uniform float emission_strength = 0.0;

varying float v_edge;
varying float v_leaf;

vec2 plane_uv(vec3 p, vec3 n) {
	vec3 a = abs(n);
	if (a.y >= a.x && a.y >= a.z) return p.xz;
	if (a.x >= a.z) return p.zy + vec2(17.3, 0.0);
	return p.xy + vec2(0.0, 31.7);
}

void fragment() {
	vec3 wpos = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec2 uv = plane_uv(wpos, wn);

	// Godot при импорте .glb переводит вершинные цвета из sRGB ещё раз; pow возвращает значения палитры.
	vec3 c = use_base_color ? base_color.rgb : pow(COLOR.rgb, vec3(1.0 / 2.2));  // = цвет палитры в sRGB
	c *= tint.rgb * brightness;
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	c = mix(vec3(l), c, saturation);

	float m = texture(noise_tex, uv * mottle_scale).r;
	c *= pow(m < mottle_low ? mottle_dark : (m > mottle_high ? mottle_light : vec3(1.0)), vec3(1.0 / 2.2));

	v_edge = (texture(noise_tex, uv * edge_noise_scale + vec2(0.37, 0.71)).g - 0.5) * edge_noise;
	v_leaf = clamp((c.g - max(c.r, c.b)) * 6.0, 0.0, 1.0);
	ALBEDO = c;
	ROUGHNESS = 1.0;
	EMISSION = emission_color.rgb * emission_strength;
}

void light() {
	if (LIGHT_IS_DIRECTIONAL) {
		float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * ATTENUATION;
		float t = light_gain * ndl + 0.05 + v_edge;
		float aa = 0.015;
		float f = mid_mix * smoothstep(band_low - aa, band_low + aa, t)
		        + (1.0 - mid_mix) * smoothstep(band_high - aa, band_high + aa, t);
		vec3 sh = mix(shadow_tint_stone, shadow_tint_leaf, v_leaf);
		DIFFUSE_LIGHT += pow(mix(sh, lit_tint, f), vec3(1.0 / 2.2));
	}
}
