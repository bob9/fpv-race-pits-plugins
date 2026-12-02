"""My voice — an fpv-race-pits plugin (type: voice).

The voice capability: fpv-race-pits asks tts.voices for the voices, and tts.synthesize for each call ("Pilots, arm
your quads"); the answer is the audio, inline (base64) or as a file path for long audio.
Try it without the app, in this folder:  python3 ../fpv-race-pits-plugins/scripts/devhost.py . --speak "Pilots, arm your quads"
"""

import base64

import fpvracepits
from synth import SAMPLE_RATE, beeps, duration_ms

p = fpvracepits.Plugin()
VOICES = [{"id": "beep", "name": "Beep", "language": "en"}]

p.provide("voice", {"name": "My voice", "voices": VOICES})


@p.handle("tts.voices")
def voices(_params):
    return {"voices": VOICES}


@p.handle("tts.synthesize")
def synthesize(params):
    text = (params or {}).get("text", "")
    wav = beeps(text, int(p.settings.get("pitch", 660)), float((params or {}).get("rate") or 1.0))
    return {"format": "wav", "sampleRate": SAMPLE_RATE, "channels": 1,
            "audio": base64.b64encode(wav).decode("ascii"), "durationMs": duration_ms(wav)}


if __name__ == "__main__":
    p.run()
