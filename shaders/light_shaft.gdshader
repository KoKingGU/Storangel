// Storangel — луч света сквозь листву (как LightShaft в HadesArena.blend):
// мягкая полоса sin² поперёк, тает к земле и к верху. Складывается с картинкой (add).
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled, shadows_disabled;

uniform vec4 color : source_color = vec4(1.0, 0.95, 0.78, 1.0);
uniform float strength = 0.4;

void fragment() {
	float across = sin(UV.x * PI);
	across *= across;
	// UV.y = 0 вверху (у солнца), 1 внизу (у земли).
	float along = smoothstep(0.0, 0.35, UV.y) * (1.0 - smoothstep(0.55, 1.0, UV.y));
	ALBEDO = color.rgb * across * along * strength;
}
