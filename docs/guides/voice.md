# Make a voice

A voice plugin speaks for the race caller: fpv-race-pits sends it the words ("Heat 3, pilots arm your quads") and
plays the audio it answers. It can be an engine on the computer or a cloud text-to-speech service. Template:
[`templates/voice`](../../templates/voice) (it speaks in beeps, so it runs anywhere — swap in your engine).

## plugin.json

```json
{
  "id": "io.github.yourname.cloud-voice",
  "name": "Cloud caller voice",
  "version": "1.0.0",
  "type": "voice",
  "description": "Natural caller voices in 20 languages from a cloud text-to-speech service.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["voice"],
  "keywords": ["voice", "tts", "caller", "announcer"],
  "entry": { "run": { "windows": { "command": "python", "args": ["main.py"] }, "default": { "command": "python3", "args": ["main.py"] } } },
  "capabilities": ["voice"],
  "permissions": ["network"],
  "networkHosts": ["tts.example.com"],
  "settings": {
    "type": "object",
    "required": ["apiKey"],
    "properties": { "apiKey": { "type": "string", "format": "password", "title": "API key" } }
  }
}
```

## The two requests

| Request | Answer |
| --- | --- |
| `tts.voices {}` | `{voices: [{id, name, language: "en-AU", gender}]}` |
| `tts.synthesize {text, voice, ssml, rate, format, sampleRate, returnPath}` | `{format: "wav", sampleRate, channels, audio: <base64>, durationMs}` — or `{…, path}` for long audio written to the data folder |

`format` is `wav` (default) or `pcm_s16le`; `rate` 1.0 is normal speed. Report the capability in `initialize` with
its details, or the app won't use the voice:

```python
p.provide("voice", {"name": "Cloud caller voice", "voices": VOICES})

@p.handle("tts.voices")
def voices(_params):
    return {"voices": VOICES}

@p.handle("tts.synthesize")
def synthesize(params):
    res = p.fetch("https://tts.example.com/v1/speak", method="POST",
                  headers={"Authorization": f"Bearer {p.settings['apiKey']}", "Content-Type": "application/json"},
                  body=json.dumps({"text": params["text"], "voice": params.get("voice"), "format": "wav"}))
    if res["status"] != 200:
        raise fpvracepits.RPCError(fpvracepits.UNAVAILABLE, "the voice service didn't answer")
    audio = res.get("bodyBase64")             # binary answers come back as base64
    return {"format": "wav", "sampleRate": 24000, "channels": 1, "audio": audio}
```

## Rules for voices

- **Fast**: the caller speaks during a race. Cache phrases you've made (pilot names, "lap", numbers) in the data
  folder (`files` permission) and answer from the cache.
- **Offline at the field**: a cloud voice should say so clearly (`health.report`, 1.2) so the club can switch to a
  built-in voice.
- Keep answers short: up to a few seconds of audio inline; longer audio as a `path`.

## Test

In your plugin's folder:

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --speak "Pilots, arm your quads" --settings '{"apiKey": "…"}' --allow-network
```

prints the voices and the format, sample rate, length and size of what it made. In the app, load the folder in
developer mode and pick the voice in **Settings → Sound & voice**.
