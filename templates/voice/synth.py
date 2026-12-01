"""Makes the audio. Replace beeps() with your engine: a local one, or a cloud service through p.fetch (the
"network" permission and its host in networkHosts; send bodyBase64 back as audio)."""

import io
import math
import struct
import wave

SAMPLE_RATE = 22050


def beeps(text: str, pitch: int = 660, rate: float = 1.0) -> bytes:
    """A WAV with one short beep per word."""
    words = max(1, len(text.split()))
    beep, gap = int(0.12 * SAMPLE_RATE / rate), int(0.08 * SAMPLE_RATE / rate)
    frames = bytearray()
    for _ in range(words):
        for i in range(beep):
            fade = min(1.0, i / 200, (beep - i) / 200)
            frames += struct.pack("<h", int(9000 * fade * math.sin(2 * math.pi * pitch * i / SAMPLE_RATE)))
        frames += b"\x00\x00" * gap
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(bytes(frames))
    return out.getvalue()


def duration_ms(wav: bytes) -> int:
    with wave.open(io.BytesIO(wav)) as w:
        return int(w.getnframes() * 1000 / w.getframerate())
