# Bundled sounds

## Feedback sounds (`*.wav`)

Dedicated to the public domain under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/):

- [`cursor.wav`](cursor.wav): synthesized for Kasual Desktop by
  [`tools/sound/make_cursor.py`](../../tools/sound/make_cursor.py), with no recorded samples;
  running the script recreates the file exactly
- [`start.wav`](start.wav): synthesized for Kasual Desktop by
  [`tools/sound/make_start.py`](../../tools/sound/make_start.py), with no recorded
  samples; running the script recreates the file exactly
- [`exit.wav`](exit.wav): synthesized for Kasual Desktop by
  [`tools/sound/make_exit.py`](../../tools/sound/make_exit.py), with no recorded
  samples; running the script recreates the file exactly
- [`select.wav`](select.wav): synthesized for Kasual Desktop by
  [`tools/sound/make_select.py`](../../tools/sound/make_select.py), with no recorded
  samples; running the script recreates the file exactly
- [`popup_close.wav`](popup_close.wav): synthesized for Kasual Desktop by
  [`tools/sound/make_popup_close.py`](../../tools/sound/make_popup_close.py), with no
  recorded samples; running the script recreates the file exactly
- [`popup_open.wav`](popup_open.wav): "UI Sounds" by HaelDB
  (<https://opengameart.org/content/ui-sounds-0>); trimmed and levelled

The File Browser keeps copies of `cursor.wav` and `select.wav` in
[`apps/file_browser/sounds/`](../../apps/file_browser/sounds/).

## Background music (`bg/`)

Tracks the user can choose in Configuration → Personalization → Background sound
(listed in `src/domain/audio/background_sound.py`). Each one keeps its own
license, and carries its author, license and source in its metadata too.

### Kevin MacLeod, CC BY 4.0

- [`bg/Galactic_Rap.ogg`](bg/Galactic_Rap.ogg): "Galactic Rap"

Kevin MacLeod ([incompetech.com](https://incompetech.com/music/royalty-free/music.html)).
Licensed under Creative Commons: By Attribution 4.0 License,
<https://creativecommons.org/licenses/by/4.0/>.

Changes: the ending of the track overlaps its beginning so that it loops, its
loudness is adjusted, and it is re-encoded to Ogg Vorbis.

### Public domain, CC0 1.0

Dedicated to the public domain under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/):

- [`bg/Synthwave_15k.ogg`](bg/Synthwave_15k.ogg):
  "[Synthwave 15k](https://opengameart.org/content/calm-ambient-2-synthwave-15k)"
  by The Cynic Project ([cynicmusic.com](https://cynicmusic.com), [pixelsphere.org](https://pixelsphere.org))
- [`bg/The_Long_Pause.ogg`](bg/The_Long_Pause.ogg): "The Long Pause"
- [`bg/Low_Light_Protocol.ogg`](bg/Low_Light_Protocol.ogg): "Low Light Protocol"

"The Long Pause" and "Low Light Protocol" are AI-generated for Kasual Desktop with
[Google Gemini](https://gemini.google/overview/music-generation/): Google Lyria 3.5 (AI).

Changes: the ending of each track overlaps its beginning so that it loops, its
loudness is adjusted, and it is re-encoded to Ogg Vorbis.
