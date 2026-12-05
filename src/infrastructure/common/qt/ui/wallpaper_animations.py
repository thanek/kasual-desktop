"""The library of animated wallpapers: each a fragment shader lit by a palette of five lights over a dark ground."""

from domain.appearance.wallpaper import Animation

_DRIFTING_LIGHTS = """
uniform float time;
uniform vec2 size;
uniform vec3 ground;
uniform vec3 lights[5];

float dither(vec2 pixel) {
  return fract(sin(dot(pixel, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
}

void main() {
  float aspect = size.x / size.y;
  vec2 here = vec2(gl_FragCoord.x / size.y, gl_FragCoord.y / size.y);
  vec3 tint = vec3(0.0);
  float field = 0.0;
  for (int i = 0; i < 5; i++) {
    float k = float(i);
    vec2 drift = vec2(sin(time * (0.031 + 0.009 * k) + k * 1.9),
                      cos(time * (0.023 + 0.007 * k) + k * 2.7));
    vec2 centre = vec2(aspect * (0.5 + 0.42 * drift.x), 0.5 + 0.40 * drift.y);
    float radius = (0.20 + 0.03 * k) * (1.0 + 0.12 * sin(time * 0.05 + k * 4.1));
    vec2 away = here - centre;
    float glow = exp(-dot(away, away) / (2.0 * radius * radius));
    tint += lights[i] * glow;
    field += glow;
  }
  vec3 light = tint / max(field, 0.0001);
  vec3 color = mix(ground, light, 1.0 - exp(-1.8 * field));
  gl_FragColor = vec4(color + dither(gl_FragCoord.xy) / 255.0, 1.0);
}
"""

FRAGMENTS: dict[Animation, str] = {Animation.DRIFTING_LIGHTS: _DRIFTING_LIGHTS}
