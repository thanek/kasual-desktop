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

_LIGHT_WAVES = """
uniform float time;
uniform vec2 size;
uniform vec3 ground;
uniform vec3 lights[5];

const int RIBBONS = 4;
const int STRANDS = 14;
const float SPEED = 0.15;
const float HEIGHT = 0.5;
const float AMPLITUDE = 0.15;
const float FAN = 0.235;
const float STRAND_WIDTH = 0.0033;
const float STRAND_BRIGHTNESS = 0.3;
const float HALO = 0.81;
const float SPARKLES = 0.82;
const float SPARKLE_CELLS = 28.0;
const float SPARKLE_SIZE = 0.001;
const float SPARKLE_SPEED = 0.6;
const float EXPOSURE = 1.65;

float hash(vec2 cell) {
  return fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
}

float dither(vec2 pixel) {
  return fract(sin(dot(pixel, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
}

float course(float x, float k, float t) {
  return 0.55 * sin(x * 1.10 + t * 0.23 + k * 1.70)
       + 0.30 * sin(x * 2.30 - t * 0.17 + k * 4.30)
       + 0.15 * sin(x * 4.70 + t * 0.31 + k * 2.10);
}

vec3 sparkle(vec2 here, float t, float nearness) {
  vec2 drifting = here + vec2(t * 0.015, 0.008 * sin(t * 0.2 + here.x * 3.0));
  vec2 cell = floor(drifting * SPARKLE_CELLS);
  float chance = hash(cell);
  if (chance > SPARKLES * 0.35) return vec3(0.0);
  vec2 spot = (cell + 0.2 + 0.6 * vec2(hash(cell + 7.1), hash(cell + 3.7))) / SPARKLE_CELLS;
  vec2 away = (drifting - spot) / SPARKLE_SIZE;
  float twinkle = 0.5 + 0.5 * sin(t * (1.0 + 2.0 * hash(cell + 1.3)) + chance * 60.0);
  return vec3(exp(-dot(away, away)) * twinkle * twinkle * (0.25 + 0.75 * nearness));
}

void main() {
  float aspect = size.x / size.y;
  vec2 here = gl_FragCoord.xy / size.y;
  float t = time * SPEED;
  float x = here.x - 0.5 * aspect;

  vec3 palette[6];
  for (int i = 0; i < 5; i++) palette[i] = lights[i];
  palette[5] = lights[0];

  vec3 light = vec3(0.0);
  float nearness = 0.0;
  for (int i = 0; i < RIBBONS; i++) {
    float k = float(i);
    float centre = HEIGHT + (k - 0.5 * float(RIBBONS - 1)) * 0.05 + AMPLITUDE * course(x, k, t);
    float opening = FAN * sin(x * 0.9 + t * 0.13 + k * 2.4);
    float travel = 0.55 + 0.45 * sin(x * 1.4 - t * 0.35 + k * 3.1);
    float across = here.y - centre;
    float reach = abs(opening) * 0.5 + 0.02;

    nearness = max(nearness, exp(-across * across / (reach * reach * 4.0)));
    light += mix(palette[i], palette[i + 1], 0.5) * HALO * exp(-across * across / (reach * reach * 2.0));

    for (int j = 0; j < STRANDS; j++) {
      float place = float(j) / float(STRANDS - 1) - 0.5;
      float wobble = 0.006 * sin(x * 3.0 + place * 9.0 + t * 0.6 + k);
      float off = (across - place * opening - wobble) / STRAND_WIDTH;
      float line = exp(-off * off);
      vec3 hue = mix(palette[i], palette[i + 1], place + 0.5);
      light += (hue + 0.35 * line) * line * STRAND_BRIGHTNESS * travel;
    }
  }

  light += sparkle(here, time * SPARKLE_SPEED, nearness) * mix(vec3(1.0), palette[0] * 2.0, 0.3);

  vec3 sky = ground * (0.75 + 0.5 * here.y);
  vec3 color = sky + (1.0 - exp(-light * EXPOSURE));
  gl_FragColor = vec4(color + dither(gl_FragCoord.xy) / 255.0, 1.0);
}
"""

FRAGMENTS: dict[Animation, str] = {Animation.DRIFTING_LIGHTS: _DRIFTING_LIGHTS,
                                     Animation.LIGHT_WAVES: _LIGHT_WAVES}
