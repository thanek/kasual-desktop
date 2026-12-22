#!/usr/bin/env python3
"""Synthesizes cursor.wav, a soft two-note chime (C4 -> G4), from formulas alone."""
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
# Usage: python3 make_cursor.py [output.wav]   (standard library only)

import math
import sys

from dsp import SR, db, echo, fade_out, pan_gains, reverb, write_stereo_wav

LENGTH = 2.55
PEAK_DBFS = -22.0
HOLD_SAG_DB = 2.5
HARMONIC_MELLOWING_PER_S = 4.0
SILENT_ENVELOPE = 1e-5
CENTRE_GAIN = 0.7071

N = int(SR * LENGTH)


def note(f0, harmonics, start, attack, hold, release, n):
    out = [0.0] * n
    amps = [(k, db(l)) for k, l in harmonics]
    i0 = int(start * SR)
    for i in range(i0, n):
        t = (i - i0) / SR
        if t < attack:
            e = t / attack
        elif t < attack + hold:
            e = db(-HOLD_SAG_DB * (t - attack) / hold)
        else:
            e = db(-HOLD_SAG_DB) * math.exp(-(t - attack - hold) / release)
            if e < SILENT_ENVELOPE:
                break
        s = 0.0
        for k, a in amps:
            s += a * math.exp(-t * (k - 1) * HARMONIC_MELLOWING_PER_S) * math.sin(2 * math.pi * f0 * k * t)
        out[i] = e * s
    return out


C4, G4 = 261.63, 392.00
n1 = note(C4, [(1, 0), (2, -8), (3, -12), (4, -19)],
          start=0.000, attack=0.002, hold=0.062, release=0.006, n=N)
n2 = note(G4, [(1, 0), (2, -14), (3, -10), (4, -27)],
          start=0.045, attack=0.006, hold=0.068, release=0.011, n=N)

gl2, gr2 = pan_gains(-0.35)
dry_l = [a * CENTRE_GAIN + b * gl2 for a, b in zip(n1, n2)]
dry_r = [a * CENTRE_GAIN + b * gr2 for a, b in zip(n1, n2)]

mono_dry = [(l + r) * 0.5 for l, r in zip(dry_l, dry_r)]
echo_l = echo(dry_l, 0.170, 0.45, 3500, 0.05)
echo_r = echo(dry_r, 0.178, 0.45, 3500, 0.05)
rev_in = [m + 0.5 * (el + er) for m, el, er in zip(mono_dry, echo_l, echo_r)]
rev_l = reverb(rev_in, rt60=3.0, damp=0.35, spread=0)
rev_r = reverb(rev_in, rt60=3.0, damp=0.35, spread=23)

REV_WET = 0.045
L = [d + e + REV_WET * r for d, e, r in zip(dry_l, echo_l, rev_l)]
R = [d + e + REV_WET * r for d, e, r in zip(dry_r, echo_r, rev_r)]

fade_out(L, R, 0.30)

out = sys.argv[1] if len(sys.argv) > 1 else "c_synth.wav"
write_stereo_wav(out, L, R, PEAK_DBFS)
print(f"wrote {out}: {N} frames, {LENGTH:.2f} s, peak {PEAK_DBFS} dBFS")
