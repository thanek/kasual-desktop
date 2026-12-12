"""The `Feedback` port's sound adapter: the bundled UI cues as in-memory clips."""

from domain.shared.feedback import Cue, Feedback
from infrastructure.common.bundled import asset_dir
from kasual_kit.sound_clips import SoundClips


class SoundFeedback(SoundClips, Feedback):
    def __init__(self) -> None:
        super().__init__(asset_dir("sounds"), (c.value for c in Cue))

    def init(self) -> None:
        self.load()
