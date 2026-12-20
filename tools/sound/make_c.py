#!/usr/bin/env python3
# make_c.py - procedurally synthesizes a soft two-note chime (C4 -> G4) with
# echo and stereo reverb, a UI sound for Kasual Desktop. No recorded samples
# are used: every sample of the output is computed from the formulas below.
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
#
# Usage: python3 make_c.py [output.wav]   (standard library only)

import math
import struct
import sys
import wave

SR = 48000
LENGTH = 2.55           # seconds
PEAK_DBFS = -22.0       # final peak level (a quiet, background chime)

N = int(SR * LENGTH)


def db(x):
    return 10 ** (x / 20)


def note(f0, harmonics, start, attack, hold, release, n):
    """Additive tone. harmonics: list of (multiple, level_dB).
    Envelope: linear attack, gentle 'hold' sag, then exponential release."""
    out = [0.0] * n
    amps = [(k, db(l)) for k, l in harmonics]
    i0 = int(start * SR)
    for i in range(i0, n):
        t = (i - i0) / SR
        if t < attack:
            e = t / attack
        elif t < attack + hold:
            e = db(-2.5 * (t - attack) / hold)     # sags 2.5 dB while held
        else:
            e = db(-2.5) * math.exp(-(t - attack - hold) / release)
            if e < 1e-5:
                break
        s = 0.0
        for k, a in amps:
            # higher harmonics fade a bit faster -> the tone mellows
            s += a * math.exp(-t * (k - 1) * 4.0) * math.sin(2 * math.pi * f0 * k * t)
        out[i] = e * s
    return out


# --- Dry arpeggio ---------------------------------------------------------
C4, G4 = 261.63, 392.00
n1 = note(C4, [(1, 0), (2, -8), (3, -12), (4, -19)],
          start=0.000, attack=0.002, hold=0.062, release=0.006, n=N)
n2 = note(G4, [(1, 0), (2, -14), (3, -10), (4, -27)],
          start=0.045, attack=0.006, hold=0.068, release=0.011, n=N)

# C4 centred, G4 slightly to the left (constant-power pan)
pan2 = -0.35
gl2, gr2 = math.cos((pan2 + 1) * math.pi / 4), math.sin((pan2 + 1) * math.pi / 4)
dry_l = [a * 0.7071 + b * gl2 for a, b in zip(n1, n2)]
dry_r = [a * 0.7071 + b * gr2 for a, b in zip(n1, n2)]


# --- Echo: ~170 ms feedback delay, darkened on every repeat ---------------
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


# --- Reverb: Schroeder/Freeverb-style (8 damped combs + 4 allpasses) ------
def reverb(x, rt60, damp, spread):
    k = SR / 44100
    comb_d = [int((d + spread) * k) for d in (1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617)]
    ap_d = [int((d + spread) * k) for d in (556, 441, 341, 225)]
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
            buf[idx] = y[i] + 0.5 * b
            y[i] = b - y[i]
            idx = (idx + 1) % d
    return [v / len(comb_d) for v in y]


mono_dry = [(l + r) * 0.5 for l, r in zip(dry_l, dry_r)]
echo_l = echo(dry_l, 0.170, 0.45, 3500, 0.05)
echo_r = echo(dry_r, 0.178, 0.45, 3500, 0.05)
rev_in = [m + 0.5 * (el + er) for m, el, er in zip(mono_dry, echo_l, echo_r)]
rev_l = reverb(rev_in, rt60=3.0, damp=0.35, spread=0)
rev_r = reverb(rev_in, rt60=3.0, damp=0.35, spread=23)

REV_WET = 0.045
L = [d + e + REV_WET * r for d, e, r in zip(dry_l, echo_l, rev_l)]
R = [d + e + REV_WET * r for d, e, r in zip(dry_r, echo_r, rev_r)]

# --- Fade the very end, normalize, write ----------------------------------
fade = int(0.30 * SR)
for i in range(N - fade, N):
    g = (N - i) / fade
    L[i] *= g
    R[i] *= g

peak = max(max(abs(v) for v in L), max(abs(v) for v in R))
gain = db(PEAK_DBFS) / peak
# TPDF dither: the signal is quiet, so plain rounding would add audible grit
lcg = 12345


def rnd():
    global lcg
    lcg = (1103515245 * lcg + 12345) & 0x7FFFFFFF
    return lcg / 0x7FFFFFFF


def q(v):
    return max(-32768, min(32767, round(v * gain * 32767 + rnd() - rnd())))


out = sys.argv[1] if len(sys.argv) > 1 else "c_synth.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(b"".join(struct.pack("<hh", q(l), q(r)) for l, r in zip(L, R)))
print(f"wrote {out}: {N} frames, {LENGTH:.2f} s, peak {PEAK_DBFS} dBFS")
