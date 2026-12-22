"""Building blocks shared by the UI sound synthesizers in this folder."""
#
# Copyright (C) 2026 Kasual Desktop contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import math
import struct
import wave
from typing import NamedTuple

SR = 48000
FREEVERB_SR = 44100
FREEVERB_COMBS = (1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617)
FREEVERB_ALLPASSES = (556, 441, 341, 225)
ALLPASS_FEEDBACK = 0.5
DITHER_SEED = 12345
SILENT_ENVELOPE = 1e-4
ATTACK_GRACE_S = 0.1
VOICE_PHASE_STEP = 1.7
PLINK_ATTACK_S = 0.0008
MALLET_DECAY_S = 0.002
MALLET_Q = 1.5
IN_PHASE = 0.0


class Vibrato(NamedTuple):
    rate_hz: float
    depth_cents: float
    phase: float


class Voice(NamedTuple):
    detune_cents: float
    spread: float
    vibrato: Vibrato | None = None


GLOCKENSPIEL_SHIMMER = [Voice(-2, -0.4, Vibrato(1.3, 1, 0.0)), Voice(2, 0.4, Vibrato(1.3, 1, math.pi))]


def db(x):
    return 10 ** (x / 20)


def pan_gains(pan):
    angle = (pan + 1) * math.pi / 4
    return math.cos(angle), math.sin(angle)


def cents(f, c):
    return f * 2 ** (c / 1200)


def swell_then_decay(attack, decay, from_db=None):
    floor = db(from_db) if from_db is not None else 0.0

    def envelope(t):
        if t < attack:
            return floor + (1 - floor) * math.sin(0.5 * math.pi * t / attack) ** 2
        return math.exp(-(t - attack) / decay)
    return envelope


def strike_with_tail(fast, slow, tail_db, attack=0.004):
    tail = db(tail_db)

    def envelope(t):
        if t < attack:
            return t / attack
        after = t - attack
        return (1 - tail) * math.exp(-after / fast) + tail * math.exp(-after / slow)
    return envelope


def tone(n, f0, partials, start, envelope, phase, vibrato=None):
    out = [0.0] * n
    amps = [(k, db(level), fade) for k, level, fade in partials]
    vibrato_radians = (cents(f0, vibrato.depth_cents) - f0) / vibrato.rate_hz if vibrato else 0.0
    i0 = int(start * SR)
    for i in range(i0, n):
        t = (i - i0) / SR
        e = envelope(t)
        if t > ATTACK_GRACE_S and e < SILENT_ENVELOPE:
            break
        cycle = 2 * math.pi * f0 * t + phase
        if vibrato_radians:
            cycle += vibrato_radians * math.sin(2 * math.pi * vibrato.rate_hz * t + vibrato.phase)
        s = 0.0
        for k, a, fade in amps:
            mellowing = math.exp(-t / fade) if fade else 1.0
            s += a * mellowing * math.sin(k * cycle)
        out[i] = e * s
    return out


def ensemble(n, f0, voices, partials, start, envelope, level_db, pan=0.0, phase_step=VOICE_PHASE_STEP):
    left, right = [0.0] * n, [0.0] * n
    gain = db(level_db) / len(voices)
    for index, voice in enumerate(voices):
        gl, gr = pan_gains(max(-1.0, min(1.0, pan + voice.spread)))
        samples = tone(n, cents(f0, voice.detune_cents), partials, start, envelope,
                       phase_step * index, voice.vibrato)
        for i, v in enumerate(samples):
            left[i] += gain * gl * v
            right[i] += gain * gr * v
    return left, right


class _BandPass:
    def __init__(self, centre_hz, q):
        w0 = 2 * math.pi * centre_hz / SR
        alpha = math.sin(w0) / (2 * q)
        a0 = 1 + alpha
        self._b0, self._b2 = alpha / a0, -alpha / a0
        self._a1, self._a2 = -2 * math.cos(w0) / a0, (1 - alpha) / a0
        self._x1 = self._x2 = self._y1 = self._y2 = 0.0

    def __call__(self, x):
        y = self._b0 * x + self._b2 * self._x2 - self._a1 * self._y1 - self._a2 * self._y2
        self._x2, self._x1 = self._x1, x
        self._y2, self._y1 = self._y1, y
        return y


def mallet_click(n, start, decay, level_db, centre_hz, q, seed):
    out = [0.0] * n
    noise = _UniformNoise(seed)
    first, second = _BandPass(centre_hz, q), _BandPass(centre_hz, q)
    gain = db(level_db)
    i0 = int(start * SR)
    for i in range(i0, n):
        t = (i - i0) / SR
        e = math.exp(-t / decay)
        if t > ATTACK_GRACE_S and e < SILENT_ENVELOPE:
            break
        out[i] = gain * second(first(e * (2 * noise() - 1)))
    return out, list(out)


def glockenspiel_drop(n, f0, partials, start, plink_decay, bloom_delay, bloom_attack, bloom_decay, bloom_db,
                      level_db, pan, mallet_pitch, mallet_db):
    return mix(
        mallet_click(n, start, MALLET_DECAY_S, level_db + mallet_db, mallet_pitch * f0, MALLET_Q, seed=int(f0)),
        ensemble(n, f0, GLOCKENSPIEL_SHIMMER, partials, start,
                 swell_then_decay(PLINK_ATTACK_S, plink_decay), level_db, pan, IN_PHASE),
        ensemble(n, f0, GLOCKENSPIEL_SHIMMER, partials, start + bloom_delay,
                 swell_then_decay(bloom_attack, bloom_decay), level_db + bloom_db, pan, IN_PHASE),
    )


def mix(*layers):
    n = len(layers[0][0])
    left, right = [0.0] * n, [0.0] * n
    for layer_left, layer_right in layers:
        for i in range(n):
            left[i] += layer_left[i]
            right[i] += layer_right[i]
    return left, right


def echo(x, delay, feedback, lp_hz, wet):
    d = int(delay * SR)
    a = math.exp(-2 * math.pi * lp_hz / SR)
    buf = [0.0] * len(x)
    lp = 0.0
    for i in range(len(x)):
        fb = buf[i - d] if i >= d else 0.0
        lp = (1 - a) * fb + a * lp
        buf[i] = x[i] + feedback * lp
    return [wet * (buf[i - d] if i >= d else 0.0) for i in range(len(x))]


def reverb(x, rt60, damp, spread):
    k = SR / FREEVERB_SR
    comb_d = [int((d + spread) * k) for d in FREEVERB_COMBS]
    ap_d = [int((d + spread) * k) for d in FREEVERB_ALLPASSES]
    n = len(x)
    y = [0.0] * n
    for d in comb_d:
        g = 10 ** (-3 * d / (rt60 * SR))
        buf = [0.0] * d
        idx, lp = 0, 0.0
        for i in range(n):
            out = buf[idx]
            lp = out * (1 - damp) + lp * damp
            buf[idx] = x[i] + g * lp
            idx = (idx + 1) % d
            y[i] += out
    for d in ap_d:
        buf = [0.0] * d
        idx = 0
        for i in range(n):
            b = buf[idx]
            buf[idx] = y[i] + ALLPASS_FEEDBACK * b
            y[i] = b - y[i]
            idx = (idx + 1) % d
    return [v / len(comb_d) for v in y]


def fade_out(left, right, seconds):
    n = len(left)
    fade = int(seconds * SR)
    for i in range(n - fade, n):
        g = (n - i) / fade
        left[i] *= g
        right[i] *= g


class _UniformNoise:
    def __init__(self, seed=DITHER_SEED):
        self._state = seed

    def __call__(self):
        self._state = (1103515245 * self._state + 12345) & 0x7FFFFFFF
        return self._state / 0x7FFFFFFF


def write_stereo_wav(path, left, right, peak_dbfs):
    peak = max(max(abs(v) for v in left), max(abs(v) for v in right))
    gain = db(peak_dbfs) / peak
    noise = _UniformNoise()

    def quantize_with_triangular_dither(v):
        return max(-32768, min(32767, round(v * gain * 32767 + noise() - noise())))

    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<hh", quantize_with_triangular_dither(l), quantize_with_triangular_dither(r)) for l, r in zip(left, right)))
