// Storangel — след удара мечом: светящаяся синяя дуга. Обычное смешивание с прозрачностью (не blend_add),
// чтобы синий был насыщенным и на светлой земле; яркость выше 1 даёт свечение (glow).
// UV.x — вдоль дуги (0 — начало взмаха, 1 — конец), UV.y — поперёк (0 — у героя, 1 — у кончика клинка).
// reveal 0→1 — дуга «прорисовывается» вслед за клинком, fade 0→1 — гаснет.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

uniform vec4 color : source_color = vec4(0.18, 0.45, 1.0, 1.0);
uniform vec4 edge_color : source_color = vec4(0.85, 0.95, 1.0, 1.0);
uniform float intensity = 1.5;
uniform float reveal : hint_range(0.0, 1.0) = 1.0;
uniform float fade : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	float t = UV.x;
	float r = UV.y;
	// Голова дуги (где сейчас клинок) яркая, хвост гаснет; дальше головы — пусто.
	float head = step(t, reveal);
	float trail = smoothstep(reveal - 0.75, reveal, t);
	// Поперёк: тонкая яркая кромка у кончика клинка и мягкий шлейф к центру.
	float band = smoothstep(0.0, 0.75, r) * (1.0 - smoothstep(0.93, 1.0, r));
	float edge = smoothstep(0.72, 0.9, r) * (1.0 - smoothstep(0.93, 1.0, r));
	// Рваные «ленты» вдоль дуги, как мазки.
	float streaks = 0.75 + 0.25 * sin(r * 40.0 + t * 6.0);
	float a = head * trail * band * streaks * (1.0 - fade);
	ALBEDO = mix(color.rgb, edge_color.rgb, edge) * intensity;
	ALPHA = clamp(a * 1.15, 0.0, 1.0);
}
