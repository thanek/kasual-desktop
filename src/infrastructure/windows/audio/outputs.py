"""AudioOutputs for Windows: the active playback devices, switched by making one the default."""

import logging

from domain.audio.output import AudioOutput, AudioOutputs
from infrastructure.windows.audio import endpoints

logger = logging.getLogger(__name__)


class WindowsAudioOutputs(AudioOutputs):
    def available(self) -> list[AudioOutput]:
        try:
            return [AudioOutput(device_id, name)
                    for device_id, name in endpoints.playing_devices().items()]
        except Exception as exc:
            logger.warning("Cannot list audio outputs: %s", exc)
            return []

    def active(self) -> str | None:
        try:
            return endpoints.default_device_id()
        except Exception as exc:
            logger.warning("Cannot read the active audio output: %s", exc)
            return None

    def activate(self, output_id: str) -> None:
        try:
            endpoints.make_default(output_id)
        except Exception as exc:
            logger.error("Cannot switch the audio output: %s", exc)
