// Storangel — сиреневая бездна под островом (как AbyssGlow в HadesArena.blend):
// под островом темнее, к краям светлеет до цвета фона.
shader_type spatial;
render_mode unshaded, cull_disabled, fog_disabled, shadows_disabled;

uniform vec2 center = vec2(0.0);
uniform float radius = 60.0;
uniform vec4 deep = vec4(0.44, 0.41, 0.68, 1.0);
uniform vec4 edge = vec4(0.58, 0.56, 0.86, 1.0);

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float d = length(wpos.xz - center) / radius;
	ALBEDO = mix(deep.rgb, edge.rgb, smoothstep(0.2, 1.4, d));
}
