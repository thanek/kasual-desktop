#!/usr/bin/env python3
"""Synthesizes select.wav, a bright two-note confirmation (C4 -> G4)."""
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
# Usage: python3 make_select.py [output.wav]   (standard library only)

import math
import sys

from dsp import SR, Vibrato, Voice, echo, ensemble, fade_out, mix, reverb, strike_with_tail, write_stereo_wav

LENGTH = 2.5
PEAK_DBFS = -19.5
FADE_OUT_S = 0.3
SECOND_NOTE_S = 0.04

N = int(SR * LENGTH)

C4, G4 = 261.63, 392.00

C4_PARTIALS = [(1, 0, None), (2, 2, 0.25), (3, -4, 0.12), (4, -14, 0.07), (5, -20, 0.05), (6, -26, 0.04)]
G4_PARTIALS = [(1, 0, None), (2, 4, 0.20), (3, -6, 0.10), (4, -16, 0.06), (5, -22, 0.05), (6, -28, 0.04)]

GENTLE_STEREO = [Voice(0, -0.5, Vibrato(1.3, 2, 0.0)), Voice(0, 0.5, Vibrato(1.3, 2, math.pi))]

dry_l, dry_r = mix(
    ensemble(N, C4, GENTLE_STEREO, C4_PARTIALS, 0.0, strike_with_tail(0.08, 0.15, -9), 0, pan=0.25),
    ensemble(N, G4, GENTLE_STEREO, G4_PARTIALS, SECOND_NOTE_S, strike_with_tail(0.10, 0.25, -14), -1, pan=-0.25),
)

echo_l = echo(dry_l, 0.170, 0.45, 3500, 0.10)
echo_r = echo(dry_r, 0.178, 0.45, 3500, 0.10)
rev_in = [(l + r) * 0.5 + 0.5 * (el + er) for l, r, el, er in zip(dry_l, dry_r, echo_l, echo_r)]
rev_l = reverb(rev_in, rt60=3.0, damp=0.35, spread=0)
rev_r = reverb(rev_in, rt60=3.0, damp=0.35, spread=23)

REV_WET = 0.12
L = [d + e + REV_WET * r for d, e, r in zip(dry_l, echo_l, rev_l)]
R = [d + e + REV_WET * r for d, e, r in zip(dry_r, echo_r, rev_r)]

fade_out(L, R, FADE_OUT_S)

out = sys.argv[1] if len(sys.argv) > 1 else "select_synth.wav"
write_stereo_wav(out, L, R, PEAK_DBFS)
print(f"wrote {out}: {N} frames, {LENGTH:.2f} s, peak {PEAK_DBFS} dBFS")
