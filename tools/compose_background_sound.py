"""Composes Kasual Desktop's background sound: single, slow piano notes over a drifting harmony in a warm hall full of shimmer, rendered as a seamless loop."""

import argparse
import mmap
import re
import struct
import subprocess
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

RATE = 48000
_NOTE_NAMES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9,
               "A#": 10, "B": 11}
_SAMPLE_NAME = re.compile(r"^([A-G]#?)(\d)v(\d+)_([LR])$")
_SHDR = "<20sIIIIIBbHH"
_LAYERS = 16
_BLOCK = 1 << 18
_PEDAL_LIFT_S = 0.7
_SHORTEST_RING_S = 4.0
_GLOW_LINGER_S = 3.0
_GLOW_HIGHEST_HZ = 5000.0
_GLOW_FULL_UP_TO_HZ = 500.0
_GLOW_TILT = 0.5
_GLOW_SOFTENED_ABOVE_HZ = 2500.0
_GLOW_DETUNE = 2 ** (4 / 1200)
_GLOW_DECAYS_PER_RING = 3.0
_GLOW_LEVEL = 0.3
_QUIETER_BELOW = 60
_QUIETER_DB_PER_SEMITONE = 0.4
_ECHO_CHANCE = 1 / 20
_ECHO_DELAY_S = (0.5, 0.9)
_ECHO_REPEATS = 4
_ECHO_FEEDBACK = 0.45
_ECHO_DARKENS_FROM_HZ = 3500.0
_ECHO_PAN = 0.7
_LOUDNESS_HOP_S = 0.25
_QUIET_START_S = 4.0
_PHRASE = 4

_D, _E, _FS, _G, _A, _B, _CS = 2, 4, 6, 7, 9, 11, 1
_PENTATONIC = (_D, _E, _FS, _A, _B)
CHORDS = {
    "Dmaj9": (_D, (_D, _FS, _A, _CS, _E)),
    "Bm11": (_B, (_B, _D, _FS, _A, _E)),
    "Gmaj9": (_G, (_G, _B, _D, _FS, _A)),
    "Asus2": (_A, (_A, _B, _E, _CS)),
    "Em9": (_E, (_E, _G, _B, _D, _FS)),
    "F#m7": (_FS, (_FS, _A, _CS, _E)),
}
PROGRESSIONS = (
    ("Dmaj9", "Bm11", "Gmaj9", "Asus2"),
    ("Gmaj9", "Dmaj9", "Em9", "Asus2"),
    ("Bm11", "Gmaj9", "Dmaj9", "Asus2"),
    ("Dmaj9", "F#m7", "Gmaj9", "Em9"),
    ("Gmaj9", "Asus2", "Bm11", "Dmaj9"),
)
_BASS = range(31, 43)
_VOICE = range(57, 103)
PAUSES = {
    "close": (0.15, 0.6, 1.35),
    "medium": (0.55, 2.1, 3.75),
    "distant": (0.30, 5.0, 8.3),
}
_SHIMMER_SWELLS_PER_LOOP = (2, 3, 5, 8)
_SHIMMER_FLOOR = 0.25
_CHORD_TONE_PULL = 3
_BASS_CHANCE = 0.6


@dataclass(frozen=True)
class Note:
    at_s: float
    until_s: float
    midi: int
    velocity: float
    pan: float
    echo_s: float = 0.0


@dataclass(frozen=True)
class Mix:
    dry: float = 0.85
    hall: float = 0.55
    shimmer: float = 0.7
    shimmer_again: float = 0.63
    hall_s: float = 8.0
    shimmer_hall_s: float = 11.0
    brightness_hz: float = 3000.0


class Piano:
    def __init__(self, soundfont: Path) -> None:
        file = soundfont.open("rb")
        self._data = mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ)
        chunks = _sub_chunks(self._data)
        self._samples_at = chunks[b"smpl"][0]
        self._ranges: dict[tuple[int, int], dict[str, tuple[int, int, int]]] = {}
        headers_at, headers_size = chunks[b"shdr"]
        size = struct.calcsize(_SHDR)
        for index in range(headers_size // size):
            name, start, end, _ls, _le, rate, *_rest = struct.unpack_from(
                _SHDR, self._data, headers_at + index * size)
            match = _SAMPLE_NAME.match(name.split(b"\0")[0].decode("latin1"))
            if match is not None:
                pitch, octave, layer, side = match.groups()
                root = 12 * (int(octave) + 1) + _NOTE_NAMES[pitch]
                self._ranges.setdefault((root, int(layer)), {})[side] = (start, end, rate)
        self._roots = np.array(sorted({root for root, _layer in self._ranges}))

    @cache
    def note(self, midi: int, layer: int) -> np.ndarray:
        root = int(self._roots[np.argmin(np.abs(self._roots - midi))])
        sides = self._ranges[(root, layer)]
        return np.stack([_resampled(self._read(*sides[side]), RATE / sides[side][2]
                                    * 2 ** ((root - midi) / 12)) for side in ("L", "R")])

    def _read(self, start: int, end: int, _rate: int) -> np.ndarray:
        return np.frombuffer(self._data, dtype="<i2", count=end - start,
                             offset=self._samples_at + 2 * start).astype(np.float32) / 32768


def _sub_chunks(data) -> dict[bytes, tuple[int, int]]:
    found = {}
    offset = 12
    while offset < len(data):
        _chunk_id, size = struct.unpack_from("<4sI", data, offset)
        inner = offset + 12
        while inner < offset + 8 + size:
            sub_id, sub_size = struct.unpack_from("<4sI", data, inner)
            found[sub_id] = (inner + 8, sub_size)
            inner += 8 + sub_size + (sub_size & 1)
        offset += 8 + size + (size & 1)
    return found


def _resampled(signal: np.ndarray, ratio: float) -> np.ndarray:
    length = int(len(signal) * ratio)
    return np.interp(np.arange(length) / ratio, np.arange(len(signal)), signal).astype(np.float32)


def _in_range(pitch_classes, keys: range) -> list[int]:
    return [midi for midi in keys if midi % 12 in pitch_classes]


def compose(seed: int, phrases: int, harmony_s: float) -> list[Note]:
    rng = np.random.default_rng(seed)
    echoes = np.random.default_rng(seed + 2)
    harmonies = [name for _phrase in range(phrases)
                 for name in PROGRESSIONS[int(rng.integers(len(PROGRESSIONS)))]]
    notes = []
    degree = None
    heard_harmony = None
    at = rng.uniform(0.2, 1.0)
    while at < len(harmonies) * harmony_s:
        harmony = int(at // harmony_s)
        bass, tones = CHORDS[harmonies[harmony]]
        until = max((harmony + 1) * harmony_s, at + _SHORTEST_RING_S) + _PEDAL_LIFT_S
        if harmony != heard_harmony and rng.random() < _BASS_CHANCE:
            notes.append(Note(at, until, _in_range({bass}, _BASS)[0], rng.uniform(0.24, 0.32), 0.0))
        else:
            ladder, weights = _voice_ladder(tones)
            degree = _next_degree(rng, ladder, weights, degree)
            echo_s = echoes.uniform(*_ECHO_DELAY_S) if echoes.random() < _ECHO_CHANCE else 0.0
            notes.append(Note(at, until, ladder[degree], rng.uniform(0.22, 0.42),
                              rng.uniform(-0.3, 0.3), echo_s))
        heard_harmony = harmony
        at += _pause(rng)
    return notes


def _pause(rng: np.random.Generator) -> float:
    chances = np.array([chance for chance, _shortest, _longest in PAUSES.values()])
    _chance, shortest, longest = list(PAUSES.values())[rng.choice(len(PAUSES), p=chances)]
    return float(rng.uniform(shortest, longest))


def _voice_ladder(tones) -> tuple[list[int], np.ndarray]:
    ladder = _in_range(set(_PENTATONIC) | set(tones), _VOICE)
    weights = np.array([_CHORD_TONE_PULL if midi % 12 in tones else 1 for midi in ladder], float)
    return ladder, weights


def _next_degree(rng: np.random.Generator, ladder: list[int], weights: np.ndarray,
                 degree: int | None) -> int:
    degree = len(ladder) // 2 if degree is None else min(degree, len(ladder) - 1)
    reach = range(max(0, degree - 3), min(len(ladder), degree + 4))
    nearby = np.array([weights[index] for index in reach])
    nearby[list(reach).index(degree)] *= 0.2
    return int(rng.choice(list(reach), p=nearby / nearby.sum()))


def glow(notes: list[Note], semitones: int, delay_s: float, attack_s: float,
         length: int) -> np.ndarray:
    out = np.zeros((2, length), dtype=np.float32)
    for note in notes:
        frequency = 440 * 2 ** ((note.midi + semitones - 69) / 12)
        if note.midi not in _VOICE or frequency > _GLOW_HIGHEST_HZ:
            continue
        start = int((note.at_s + delay_s) * RATE)
        ring = min(length - start, int((note.until_s - note.at_s + _GLOW_LINGER_S) * RATE))
        if ring <= 0:
            continue
        time = np.arange(ring) / RATE
        level = _GLOW_LEVEL * note.velocity * _glow_gain(frequency)
        envelope = np.exp(-time * _GLOW_DECAYS_PER_RING / time[-1])
        swell = min(int(attack_s * RATE), ring)
        envelope[:swell] *= (1 - np.cos(np.linspace(0, np.pi, swell))) / 2
        envelope[-swell:] *= np.linspace(1, 0, swell)
        for side, detune in enumerate((1 / _GLOW_DETUNE, _GLOW_DETUNE)):
            out[side, start:start + ring] += level * envelope * np.sin(
                2 * np.pi * frequency * detune * time + side)
    return out


def _glow_gain(frequency: float) -> float:
    tilt = min(1.0, (_GLOW_FULL_UP_TO_HZ / frequency) ** _GLOW_TILT)
    return tilt * float(_lowpass(_GLOW_SOFTENED_ABOVE_HZ)(frequency))


def _low_note_gain(midi: int) -> float:
    return 10 ** (-max(0, _QUIETER_BELOW - midi) * _QUIETER_DB_PER_SEMITONE / 20)


def play(notes: list[Note], piano: Piano, length: int) -> np.ndarray:
    out = np.zeros((2, length), dtype=np.float32)
    lift = int(_PEDAL_LIFT_S * RATE)
    for note in notes:
        layer = int(np.clip(round(note.velocity * _LAYERS), 1, _LAYERS))
        start = int(note.at_s * RATE)
        ring = min(int(note.until_s * RATE) - start, piano.note(note.midi, layer).shape[1])
        sound = piano.note(note.midi, layer)[:, :ring].copy()
        fade = min(lift, ring)
        sound[:, ring - fade:] *= np.linspace(1, 0, fade) ** 2
        sound *= np.array([[np.sqrt(0.5 - note.pan / 2)], [np.sqrt(0.5 + note.pan / 2)]]) * np.sqrt(2)
        sound *= _low_note_gain(note.midi)
        _place(out, sound, start)
        if note.echo_s:
            _echo(out, sound, start, note.echo_s)
    return out


def _place(out: np.ndarray, sound: np.ndarray, start: int) -> None:
    end = min(out.shape[1], start + sound.shape[1])
    if start < end:
        out[:, start:end] += sound[:, :end - start]


def _echo(out: np.ndarray, sound: np.ndarray, start: int, delay_s: float) -> None:
    mono = sound.mean(axis=0, keepdims=True)
    for repeat in range(1, _ECHO_REPEATS + 1):
        side = _ECHO_PAN if repeat % 2 else -_ECHO_PAN
        pan = np.array([[np.sqrt(0.5 - side / 2)], [np.sqrt(0.5 + side / 2)]]) * np.sqrt(2)
        darker = filtered(mono, _lowpass(_ECHO_DARKENS_FROM_HZ / repeat))
        _place(out, darker * pan * _ECHO_FEEDBACK ** repeat, start + int(repeat * delay_s * RATE))


def filtered(signal: np.ndarray, gain_of) -> np.ndarray:
    spectrum = np.fft.rfft(signal, axis=1)
    spectrum *= gain_of(np.fft.rfftfreq(signal.shape[1], 1 / RATE))
    return np.fft.irfft(spectrum, n=signal.shape[1], axis=1).astype(np.float32)


def _lowpass(cutoff_hz: float):
    return lambda frequencies: 1 / np.sqrt(1 + (frequencies / cutoff_hz) ** 4)


def hall(seconds: float, rng: np.random.Generator) -> np.ndarray:
    length = int(seconds * 1.6 * RATE)
    time = np.arange(length) / RATE
    noise = rng.standard_normal((2, length)).astype(np.float32)
    bands = [(0, 250, 0.5, 0.9), (250, 2000, 1.0, 1.0), (2000, 6000, 0.6, 0.6),
             (6000, RATE / 2, 0.25, 0.3)]
    response = np.zeros((2, length), dtype=np.float32)
    for low, high, gain, decay in bands:
        band = filtered(noise, lambda f, low=low, high=high: (f >= low) & (f < high)) * gain
        response += band * np.exp(-6.9 * time / (seconds * decay)).astype(np.float32)
    response *= np.minimum(1, time / 0.06).astype(np.float32)
    response = np.pad(response, ((0, 0), (int(0.02 * RATE), 0)))
    return response / np.sqrt(np.sum(response ** 2) / 2)


def convolved(signal: np.ndarray, response: np.ndarray) -> np.ndarray:
    length = signal.shape[1]
    size = 1 << int(np.ceil(np.log2(_BLOCK + response.shape[1])))
    response_spectrum = np.fft.rfft(response, n=size, axis=1)
    out = np.zeros((2, length + size), dtype=np.float32)
    for start in range(0, length, _BLOCK):
        block = signal[:, start:start + _BLOCK]
        if np.any(block):
            out[:, start:start + size] += np.fft.irfft(
                np.fft.rfft(block, n=size, axis=1) * response_spectrum, n=size, axis=1)
    return out[:, :length]


def looped(signal: np.ndarray, length: int) -> np.ndarray:
    loop = np.zeros((2, length), dtype=np.float32)
    for start in range(0, signal.shape[1], length):
        part = signal[:, start:start + length]
        loop[:, :part.shape[1]] += part
    return loop


def swells(rng: np.random.Generator, length: int, total: int) -> np.ndarray:
    phase = np.arange(total) / length * 2 * np.pi
    wave = sum(np.sin(cycles * phase + rng.uniform(0, 2 * np.pi)) / cycles ** 0.5
               for cycles in _SHIMMER_SWELLS_PER_LOOP)
    wave = (wave - wave.min()) / (wave.max() - wave.min())
    return (_SHIMMER_FLOOR + (1 - _SHIMMER_FLOOR) * wave ** 1.5).astype(np.float32)


def starting_quietly(loop: np.ndarray) -> np.ndarray:
    hop = int(_LOUDNESS_HOP_S * RATE)
    frames = loop[:, :loop.shape[1] // hop * hop].reshape(2, -1, hop)
    energy = np.mean(frames ** 2, axis=(0, 2))
    ahead = int(_QUIET_START_S / _LOUDNESS_HOP_S)
    upcoming = np.convolve(np.concatenate([energy, energy[:ahead]]), np.ones(ahead), "valid")
    return np.roll(loop, -int(np.argmin(upcoming[:len(energy)])) * hop, axis=1)


def render(piano: Piano, seed: int, phrases: int, harmony_s: float, mix: Mix) -> np.ndarray:
    rng = np.random.default_rng(seed + 1)
    length = int(phrases * _PHRASE * harmony_s * RATE)
    tail = int((mix.shimmer_hall_s * 2 + mix.hall_s) * 2 * RATE)
    notes = compose(seed, phrases, harmony_s)
    dry = play(notes, piano, length + tail)
    wet = convolved(dry, hall(mix.hall_s, rng))
    shimmer_hall = hall(mix.shimmer_hall_s, rng)
    octave = glow(notes, 12, 0.3, 2.5, length + tail)
    two_octaves = glow(notes, 24, 0.8, 4.0, length + tail)
    shimmer = convolved(octave * swells(rng, length, dry.shape[1]), shimmer_hall)
    shimmer_again = convolved(two_octaves * swells(rng, length, dry.shape[1]), shimmer_hall)
    warm = filtered(mix.dry * dry + mix.hall * wet, _lowpass(mix.brightness_hz))
    loop = starting_quietly(
        looped(warm + mix.shimmer * shimmer + mix.shimmer_again * shimmer_again, length))
    return loop / np.max(np.abs(loop)) * 10 ** (-1.5 / 20)


def save(signal: np.ndarray, path: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:",
         "-c:a", "libopus", "-b:a", "128k", str(path)],
        input=np.ascontiguousarray(signal.T, dtype="<f4").tobytes(), check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--soundfont", type=Path, required=True,
                        help="Salamander Grand Piano SF2 from freepats.zenvoid.org")
    parser.add_argument("--seed", type=int, default=3)
    parser.add_argument("--phrases", type=int, default=5)
    parser.add_argument("--harmony", type=float, default=11.7,
                        help="seconds each harmony lasts before it drifts on")
    parser.add_argument("--shimmer", type=float, default=Mix.shimmer)
    parser.add_argument("--hall", type=float, default=Mix.hall_s)
    parser.add_argument("--brightness", type=float, default=Mix.brightness_hz)
    args = parser.parse_args()
    mix = Mix(shimmer=args.shimmer, shimmer_again=args.shimmer * 0.9, hall_s=args.hall,
              brightness_hz=args.brightness)
    save(render(Piano(args.soundfont), args.seed, args.phrases, args.harmony, mix), args.output)


if __name__ == "__main__":
    main()
