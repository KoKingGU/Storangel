shader_type canvas_item;
// Поверх живой сцены мира в меню: слева тёмная полоса под кнопки (плавно переходит в прозрачность),
// медленно текущие бирюзовые и золотые ленты, кольца и золотая пыль.

uniform float aspect = 1.7778;
uniform float left_dark = 0.93;   // затемнение у левого края
uniform float right_dark = 0.18;  // затемнение справа (сцена мира видна)
uniform float panel_end = 0.42;   // где кончается тёмная полоса (доля ширины)
uniform float fade = 1.0;         // общая прозрачность (для появления меню)

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float ribbon(vec2 p, float y0, float amp, float freq, float phase, float width) {
	float y = y0 + amp * sin(p.x * freq + phase) + amp * 0.4 * sin(p.x * freq * 2.3 - phase * 1.3);
	float d = abs(p.y - y);
	return exp(-d * d / (width * width));
}

void fragment() {
	vec2 uv = UV;
	vec2 p = vec2(uv.x * aspect, uv.y);
	float t = TIME;

	vec3 ink = vec3(0.012, 0.03, 0.045);
	float dark = mix(left_dark, right_dark, smoothstep(panel_end * 0.55, panel_end + 0.2, uv.x));
	// Мягкая виньетка сверху и снизу.
	dark = max(dark, 0.55 * smoothstep(0.62, 1.0, length((uv - vec2(0.55, 0.5)) * vec2(1.0, 1.5))));

	vec3 col = ink;
	float a = dark;

	// Ленты: идут по диагонали, медленно колышутся.
	vec2 q = vec2(p.x * 0.8 + p.y * 0.55, p.y - p.x * 0.35);
	float r1 = ribbon(q, 0.45, 0.07, 2.2, t * 0.18, 0.05);
	float r2 = ribbon(q, 0.62, 0.05, 2.9, -t * 0.14 + 1.7, 0.022);
	float r3 = ribbon(q, 0.25, 0.06, 1.7, t * 0.11 + 3.1, 0.012);
	vec3 teal = vec3(0.3, 0.78, 0.8);
	vec3 gold = vec3(1.0, 0.8, 0.42);
	float left = 1.0 - smoothstep(0.1, 0.75, uv.x);
	col += teal * (r1 * 0.22 + r3 * 0.35) * (0.4 + 0.6 * left);
	col += gold * r2 * 0.3 * (0.4 + 0.6 * left);
	a = max(a, (r1 * 0.25 + r2 * 0.3 + r3 * 0.35) * (0.35 + 0.5 * left));

	// Тонкие кольца (как на референсе), почти незаметные.
	vec2 c1 = vec2(0.1 * aspect, 0.18);
	vec2 c2 = vec2(0.36 * aspect, 0.86);
	float ring1 = abs(length(p - c1) - 0.09 - 0.003 * sin(t));
	float ring2 = abs(length(p - c1) - 0.06);
	float ring3 = abs(length(p - c2) - 0.12);
	float rings = smoothstep(0.0025, 0.0, ring1) + smoothstep(0.002, 0.0, ring2) * 0.6 + smoothstep(0.0025, 0.0, ring3) * 0.7;
	col += gold * rings * 0.25;

	// Золотая пыль: медленно всплывает вверх.
	vec2 g = vec2(p.x * 26.0, (p.y + t * 0.012) * 26.0);
	vec2 cell = floor(g);
	float h = hash(cell);
	vec2 star = vec2(hash(cell + 1.3), hash(cell + 7.1));
	float tw = 0.5 + 0.5 * sin(t * (1.0 + h * 2.0) + h * 30.0);
	float s = smoothstep(0.08, 0.0, length(fract(g) - star)) * step(0.82, h) * tw;
	col += mix(gold, teal, step(0.93, h)) * s * 0.9;
	a = max(a, s * 0.8);

	COLOR = vec4(col, a * fade);
}
