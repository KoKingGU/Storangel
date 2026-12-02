// Storangel — контуры по силуэтам (post-process, Godot 4.3+).
// Использование: MeshInstance3D с QuadMesh (size 2x2, Flip Faces off) дочерним к Camera3D,
// материал ShaderMaterial с этим шейдером, extra_cull_margin = 16384.
// Контур строится по разрыву глубины, поэтому грани low-poly не обводятся — только силуэты.
shader_type spatial;
render_mode unshaded, fog_disabled, depth_draw_never, cull_disabled;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest, repeat_disable;
uniform vec4 outline_color : source_color = vec4(0.11, 0.16, 0.08, 1.0);
uniform float thickness : hint_range(0.5, 4.0) = 1.5;   // в пикселях
uniform float depth_threshold : hint_range(0.001, 1.0) = 0.04; // относительный скачок глубины
uniform float fade_far = 400.0;

void vertex() {
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

float lin_depth(vec2 uv, mat4 inv_proj) {
	float d = texture(depth_tex, uv).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	d = d * 2.0 - 1.0; // в Compatibility (веб) глубина NDC в диапазоне [-1, 1]
#endif
	vec4 v = inv_proj * vec4(uv * 2.0 - 1.0, d, 1.0);
	return -v.z / v.w;
}

void fragment() {
	vec2 px = thickness / VIEWPORT_SIZE;
	float c = lin_depth(SCREEN_UV, INV_PROJECTION_MATRIX);
	float e = 0.0;
	e = max(e, lin_depth(SCREEN_UV + vec2(px.x, 0.0), INV_PROJECTION_MATRIX) - c);
	e = max(e, lin_depth(SCREEN_UV - vec2(px.x, 0.0), INV_PROJECTION_MATRIX) - c);
	e = max(e, lin_depth(SCREEN_UV + vec2(0.0, px.y), INV_PROJECTION_MATRIX) - c);
	e = max(e, lin_depth(SCREEN_UV - vec2(0.0, px.y), INV_PROJECTION_MATRIX) - c);
	float edge = smoothstep(depth_threshold, depth_threshold * 1.5, e / max(c, 0.001));
	ALBEDO = outline_color.rgb;
	ALPHA = edge * outline_color.a * (1.0 - smoothstep(fade_far * 0.8, fade_far, c));
}
