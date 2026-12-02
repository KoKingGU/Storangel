// Storangel — рисованный шейдер для персонажей (Godot 4.x, работает и в вебе).
// Свет тот же, что в toon_vertex_color.gdshader (держать light() одинаковым): 3 тона,
// холодная сиреневая тень, тёплый свет, ambient не используется.
// Отличия: цвет из параметра albedo (цвет материала из .glb, sRGB как на экране), а не из вершин;
// нет «акварельных» пятен и рваной границы тени по мировым координатам — на движущемся
// персонаже они бы «плыли»; двусторонний (юбка и перепонки крыльев видны с изнанки).
shader_type spatial;
render_mode cull_disabled, specular_disabled, ambient_light_disabled;

uniform vec4 albedo = vec4(1.0);                        // sRGB, как на экране
uniform vec4 tint : source_color = vec4(1.0);
uniform float saturation : hint_range(0.0, 2.0) = 1.0;
uniform float brightness : hint_range(0.0, 2.0) = 1.0;

uniform vec3 shadow_tint = vec3(0.36, 0.32, 0.54);
uniform vec3 lit_tint = vec3(1.06, 1.02, 0.92);
uniform float light_gain = 2.2;
uniform float band_low = 0.3;
uniform float band_high = 0.85;
uniform float mid_mix = 0.55;

void fragment() {
	vec3 c = albedo.rgb * tint.rgb * brightness;
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	ALBEDO = mix(vec3(l), c, saturation);
	ROUGHNESS = 1.0;
}

void light() {
	if (LIGHT_IS_DIRECTIONAL) {
		float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * ATTENUATION;
		float t = light_gain * ndl + 0.05;
		float aa = 0.015;
		float f = mid_mix * smoothstep(band_low - aa, band_low + aa, t)
		        + (1.0 - mid_mix) * smoothstep(band_high - aa, band_high + aa, t);
		DIFFUSE_LIGHT += pow(mix(shadow_tint, lit_tint, f), vec3(1.0 / 2.2));
	}
}
