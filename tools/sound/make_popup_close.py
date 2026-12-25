#!/usr/bin/env python3
"""Synthesizes popup_close.wav, two falling glockenspiel drops (G6 -> F6): a mallet tap, a plink and a bloom."""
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
# Usage: python3 make_popup_close.py [output.wav]   (standard library only)

import sys

from dsp import SR, echo, fade_out, glockenspiel_drop, mix, reverb, write_stereo_wav

LENGTH = 1.5
PEAK_DBFS = -16.0
FADE_OUT_S = 0.4
SECOND_NOTE_S = 0.068

N = int(SR * LENGTH)

F6, G6 = 1396.91, 1567.98

GLOCKENSPIEL_PARTIALS = [(1, 0, None), (2, -12, 0.03), (3, -32, 0.015)]

MALLET_PITCH = 1.5
MALLET_DB = 5


def drop(f0, start, plink_decay, bloom_delay, bloom_attack, bloom_decay, bloom_db, level_db, pan):
    return glockenspiel_drop(N, f0, GLOCKENSPIEL_PARTIALS, start, plink_decay, bloom_delay, bloom_attack,
                             bloom_decay, bloom_db, level_db, pan, MALLET_PITCH, MALLET_DB)


dry_l, dry_r = mix(
    drop(G6, 0.0, plink_decay=0.005, bloom_delay=0.012, bloom_attack=0.020, bloom_decay=0.07, bloom_db=-11, level_db=0, pan=-0.25),
    drop(F6, SECOND_NOTE_S, plink_decay=0.010, bloom_delay=0.020, bloom_attack=0.035, bloom_decay=0.06, bloom_db=-12, level_db=-4, pan=0.55),
)

echo_l = echo(dry_l, 0.170, 0.45, 3500, 0.04)
echo_r = echo(dry_r, 0.178, 0.45, 3500, 0.04)
rev_in = [(l + r) * 0.5 + 0.5 * (el + er) for l, r, el, er in zip(dry_l, dry_r, echo_l, echo_r)]
rev_l = reverb(rev_in, rt60=2.0, damp=0.35, spread=0)
rev_r = reverb(rev_in, rt60=2.0, damp=0.35, spread=23)

REV_WET = 0.07
L = [d + e + REV_WET * r for d, e, r in zip(dry_l, echo_l, rev_l)]
R = [d + e + REV_WET * r for d, e, r in zip(dry_r, echo_r, rev_r)]

fade_out(L, R, FADE_OUT_S)

out = sys.argv[1] if len(sys.argv) > 1 else "popup_close_synth.wav"
write_stereo_wav(out, L, R, PEAK_DBFS)
print(f"wrote {out}: {N} frames, {LENGTH:.2f} s, peak {PEAK_DBFS} dBFS")
