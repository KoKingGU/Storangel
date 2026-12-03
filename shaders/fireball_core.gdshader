// Storangel — гранёное ядро огненного шара (как рубин): каждая грань своего оттенка,
// светлые блики на гранях, повёрнутых к камере. Нормаль грани считается по производным,
// поэтому даже гладкая сфера выглядит гранёной. Не зависит от освещения (светится сама).
shader_type spatial;
render_mode unshaded, cull_back, shadows_disabled;

uniform vec3 deep = vec3(0.30, 0.0, 0.05);
uniform vec3 mid = vec3(0.85, 0.05, 0.18);
uniform vec3 hot = vec3(1.0, 0.45, 0.6);
uniform float brightness = 1.15;

float hash(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }

void fragment() {
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	float facing = abs(n.z);
	float h = hash(floor(n * 6.0));
	vec3 c = mix(deep, mid, smoothstep(0.1, 0.8, facing * 0.7 + h * 0.5));
	c = mix(c, hot, smoothstep(0.9, 0.98, facing) * 0.8 + step(0.93, h) * 0.6);
	ALBEDO = c * brightness;
}
