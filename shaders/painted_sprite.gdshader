// Storangel — рисованный спрайт-«картонка» (2.5D) для модулей, которые всегда видны с одного ракурса.
// Картинка запечена с ракурса игровой камеры, поэтому совпадает с 3D-моделью.
// Те же ручки палитры, что и у toon_vertex_color: tint / saturation / brightness —
// смена настроения локации красит и 3D, и спрайты одинаково.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_opaque;

uniform sampler2D sprite : source_color, filter_linear_mipmap, repeat_disable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float saturation : hint_range(0.0, 2.0) = 1.0;
uniform float brightness : hint_range(0.0, 2.0) = 1.0;
uniform float alpha_cut : hint_range(0.0, 1.0) = 0.5;

void fragment() {
	vec4 t = texture(sprite, UV);
	vec3 c = t.rgb * tint.rgb * brightness;
	float l = dot(c, vec3(0.299, 0.587, 0.114));
	ALBEDO = mix(vec3(l), c, saturation);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_cut;
}
