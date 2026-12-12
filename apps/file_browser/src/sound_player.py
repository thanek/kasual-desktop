"""The file browser's UI sounds, shared by every screen of the app."""

from pathlib import Path

from kasual_kit.sound_clips import SoundClips

_clips = SoundClips(Path(__file__).parent.parent / "sounds", ("cursor", "select"))

init = _clips.load
play = _clips.play
