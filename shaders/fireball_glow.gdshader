// Storangel — свечение огненного шара (складывается со сценой, blend_add).
// mode 0 — оболочка: ярче по краю (fresnel); mode 1 — ленты и осколки: ровный свет;
// mode 2 — вспышка-звезда при взрыве (рисуется из UV, лицом к камере при billboard = true).
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;

uniform int mode = 0;
uniform vec4 color : source_color = vec4(1.0, 0.15, 0.3, 1.0);
uniform float intensity = 1.0;
uniform float fade : hint_range(0.0, 1.0) = 1.0;
uniform bool billboard = false;

void vertex() {
	if (billboard) {
		MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
		MODELVIEW_MATRIX = MODELVIEW_MATRIX * mat4(vec4(length(MODEL_MATRIX[0].xyz), 0.0, 0.0, 0.0), vec4(0.0, length(MODEL_MATRIX[1].xyz), 0.0, 0.0), vec4(0.0, 0.0, length(MODEL_MATRIX[2].xyz), 0.0), vec4(0.0, 0.0, 0.0, 1.0));
	}
}

void fragment() {
	float m = 1.0;
	if (mode == 0) {
		float rim = 1.0 - abs(dot(NORMAL, VIEW));
		m = pow(rim, 2.2) * 1.2 + 0.08;
	} else if (mode == 2) {
		vec2 p = (UV - 0.5) * 2.0;
		float r = length(p);
		float a = atan(p.y, p.x);
		float rays = pow(abs(cos(a * 4.0)), 18.0) * (1.0 - smoothstep(0.0, 1.0, r));
		float rays2 = pow(abs(cos(a * 4.0 + 0.39)), 30.0) * (1.0 - smoothstep(0.0, 0.7, r)) * 0.6;
		float core = 1.0 - smoothstep(0.0, 0.35, r);
		m = rays + rays2 + core * 1.5;
		ALBEDO = mix(color.rgb, vec3(1.0, 0.8, 0.85), core) * m * intensity * fade;
	}
	if (mode != 2) {
		ALBEDO = color.rgb * m * intensity * fade;
	}
}
