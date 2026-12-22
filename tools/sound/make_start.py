#!/usr/bin/env python3
"""Synthesizes start.wav, a warm C major greeting: a swelling pad under a quick C-D-E-G run."""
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
# Usage: python3 make_start.py [output.wav]   (standard library only)

import math
import sys

from dsp import SR, Vibrato, Voice, ensemble, fade_out, mix, reverb, swell_then_decay, write_stereo_wav

LENGTH = 4.0
PEAK_DBFS = -20.0
FADE_OUT_S = 1.0

N = int(SR * LENGTH)

C2, C3, G3, C4, D4, E4, G4 = 65.41, 130.81, 196.00, 261.63, 293.66, 329.63, 392.00

PAD_PARTIALS = [(1, 0, None), (2, -9, None), (3, -20, None), (4, -28, None)]
BELL_PARTIALS = [(1, 0, None), (2, -1, 0.12), (3, -12, 0.07), (4, -20, 0.05), (5, -24, 0.04), (6, -28, 0.03), (7, -32, 0.025)]

CHORUS = [Voice(0, -0.85, Vibrato(0.23, 5, 0.0)), Voice(0, 0.85, Vibrato(0.23, 5, math.pi))]
NARROW_ENSEMBLE = [Voice(-4, -0.3), Voice(4, 0.3)]

pad = mix(
    ensemble(N, C2, CHORUS, PAD_PARTIALS, 0.00, swell_then_decay(1.10, 1.9, from_db=-4), -11),
    ensemble(N, C3, CHORUS, PAD_PARTIALS, 0.00, swell_then_decay(0.90, 1.25, from_db=-4), -5),
)

run = mix(
    ensemble(N, G3, NARROW_ENSEMBLE, BELL_PARTIALS, 0.000, swell_then_decay(0.004, 0.30), -10, pan=0.1),
    ensemble(N, C4, NARROW_ENSEMBLE, BELL_PARTIALS, 0.000, swell_then_decay(0.004, 0.28), 0, pan=0.0),
    ensemble(N, D4, NARROW_ENSEMBLE, BELL_PARTIALS, 0.030, swell_then_decay(0.006, 0.45), -5, pan=-0.25),
    ensemble(N, E4, NARROW_ENSEMBLE, BELL_PARTIALS, 0.105, swell_then_decay(0.008, 0.30), -8, pan=0.25),
    ensemble(N, G4, NARROW_ENSEMBLE, BELL_PARTIALS, 0.165, swell_then_decay(0.008, 0.50), -6, pan=-0.1),
)

dry_l, dry_r = mix(pad, run)

rev_in = [(l + r) * 0.5 for l, r in zip(*run)]
rev_l = reverb(rev_in, rt60=2.4, damp=0.55, spread=0)
rev_r = reverb(rev_in, rt60=2.4, damp=0.55, spread=23)

REV_WET = 0.18
L = [d + REV_WET * r for d, r in zip(dry_l, rev_l)]
R = [d + REV_WET * r for d, r in zip(dry_r, rev_r)]

fade_out(L, R, FADE_OUT_S)

out = sys.argv[1] if len(sys.argv) > 1 else "start_synth.wav"
write_stereo_wav(out, L, R, PEAK_DBFS)
print(f"wrote {out}: {N} frames, {LENGTH:.2f} s, peak {PEAK_DBFS} dBFS")
