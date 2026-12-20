"""The library of animated wallpapers: each a fragment shader lit by a palette of five lights over a dark ground, with its settings as shares of the animation as made."""

from domain.appearance.wallpaper import Animation

_DRIFTING_LIGHTS = """
uniform float time;
uniform vec2 size;
uniform vec3 ground;
uniform vec3 lights[5];
uniform float tuned_size;
uniform float tuned_glow;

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
    float radius = tuned_size * (0.20 + 0.03 * k) * (1.0 + 0.12 * sin(time * 0.05 + k * 4.1));
    vec2 away = here - centre;
    float glow = exp(-dot(away, away) / (2.0 * radius * radius));
    tint += lights[i] * glow;
    field += glow;
  }
  vec3 light = tint / max(field, 0.0001);
  vec3 color = mix(ground, light, 1.0 - exp(-1.8 * tuned_glow * field));
  gl_FragColor = vec4(color + dither(gl_FragCoord.xy) / 255.0, 1.0);
}
"""

_LIGHT_WAVES = """
uniform float time;
uniform vec2 size;
uniform vec3 ground;
uniform vec3 lights[5];
uniform float tuned_waves;
uniform float tuned_glow;
uniform float tuned_sparkles;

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
  if (chance > SPARKLES * tuned_sparkles * 0.35) return vec3(0.0);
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
    float centre = HEIGHT + (k - 0.5 * float(RIBBONS - 1)) * 0.05 + AMPLITUDE * tuned_waves * course(x, k, t);
    float opening = FAN * sin(x * 0.9 + t * 0.13 + k * 2.4);
    float travel = 0.55 + 0.45 * sin(x * 1.4 - t * 0.35 + k * 3.1);
    float across = here.y - centre;
    float reach = abs(opening) * 0.5 + 0.02;

    nearness = max(nearness, exp(-across * across / (reach * reach * 4.0)));
    light += mix(palette[i], palette[i + 1], 0.5) * HALO * tuned_glow * exp(-across * across / (reach * reach * 2.0));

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

_NEBULA = """
uniform float time;
uniform vec2 size;
uniform vec3 ground;
uniform vec3 lights[5];
uniform float tuned_size;
uniform float tuned_swirl;
uniform float tuned_contrast;

const float SPEED = 0.1;
const float SCALE = 0.8;
const float SCALE_PULSE = 0.06;
const float WARP = 6.0;
const float WARP_DRIFT = 0.25;
const float CONTRAST = 1.25;

float hash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float noise(vec2 p) {
  vec2 cell = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(cell), hash(cell + vec2(1.0, 0.0)), f.x),
             mix(hash(cell + vec2(0.0, 1.0)), hash(cell + vec2(1.0, 1.0)), f.x),
             f.y);
}

float fbm(vec2 p) {
  float value = 0.0;
  float amplitude = 0.5;
  for (int i = 0; i < 5; i++) {
    value += amplitude * noise(p);
    p = p * 2.0 + vec2(17.1, 9.2);
    amplitude *= 0.5;
  }
  return value;
}

float breathing_scale(float seconds) {
  float swell = 0.65 * sin(seconds * 0.21) + 0.35 * sin(seconds * 0.13 + 1.7);
  return SCALE / tuned_size * (1.0 + SCALE_PULSE * swell);
}

float drifting_warp(float seconds) {
  float drift = 0.6 * sin(seconds * 0.031) + 0.4 * sin(seconds * 0.019 + 2.3);
  return WARP * tuned_swirl + WARP_DRIFT * drift;
}

vec2 warped(vec2 p, float t, float warp) {
  vec2 q = vec2(fbm(p + vec2(0.0, t * 0.08)),
                fbm(p + vec2(5.2, 1.3) - t * 0.06));
  vec2 r = vec2(fbm(p + warp * q + vec2(1.7, 9.2)),
                fbm(p + warp * q + vec2(8.3, 2.8)));
  return p + 2.0 * r;
}

float lightness(vec3 color) {
  return max(max(color.r, color.g), color.b) + min(min(color.r, color.g), color.b);
}

vec3 gradient(float t, vec3 a, vec3 b, vec3 c, vec3 d) {
  return mix(mix(a, b, smoothstep(0.0, 0.55, t)),
             mix(c, d, smoothstep(0.45, 1.0, t)),
             smoothstep(0.35, 0.8, t));
}

vec3 darkest_to_brightest(float t) {
  vec3 low = lights[0];
  vec3 middle = lights[1];
  vec3 high = lights[2];
  vec3 swap;
  if (lightness(low) > lightness(middle)) { swap = low; low = middle; middle = swap; }
  if (lightness(middle) > lightness(high)) { swap = middle; middle = high; high = swap; }
  if (lightness(low) > lightness(middle)) { swap = low; low = middle; middle = swap; }
  return gradient(t, ground, low, middle, high);
}

float dither(vec2 pixel) {
  return fract(sin(dot(pixel, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
}

void main() {
  vec2 centre = 0.5 * size / size.y;
  vec2 here = (gl_FragCoord.xy / size.y - centre) * breathing_scale(time) + centre * SCALE / tuned_size;
  float field = fbm(warped(here, time * SPEED, drifting_warp(time)));
  field = clamp((field - 0.5) * CONTRAST * tuned_contrast + 0.5, 0.0, 1.0);
  gl_FragColor = vec4(darkest_to_brightest(field) + dither(gl_FragCoord.xy) / 255.0, 1.0);
}
"""

FRAGMENTS: dict[Animation, str] = {Animation.DRIFTING_LIGHTS: _DRIFTING_LIGHTS,
                                     Animation.LIGHT_WAVES: _LIGHT_WAVES,
                                     Animation.NEBULA: _NEBULA}
