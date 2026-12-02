# Make a timer

A timer plugin connects lap-timing hardware (or a timing service) to race control: fpv-race-pits tells it which
frequencies are on track, starts and stops detection, and gets a **detection** for every gate pass; it turns passes
into laps itself. Template (Python, a pretend gate): [`templates/timer`](../../templates/timer); in Go:
`sdk/go/examples/fake-timer`.

## plugin.json

```json
{
  "id": "io.github.yourname.gatebox",
  "name": "GateBox timer",
  "version": "1.0.0",
  "type": "timer",
  "description": "Times races with a GateBox 8-way receiver on USB.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["timing"],
  "keywords": ["timer", "gatebox", "usb", "rssi"],
  "entry": { "run": { "windows": { "command": "python", "args": ["main.py"] }, "default": { "command": "python3", "args": ["main.py"] } } },
  "capabilities": ["timer"],
  "permissions": ["serial"],
  "settings": {
    "type": "object",
    "properties": {
      "port": { "type": "string", "format": "serial-port", "title": "USB port" }
    }
  }
}
```

`"format": "serial-port"` gives a picker of the computer's serial ports. A timer on the network asks for `network`
with its address in `networkHosts` (an address on the club's network must be listed exactly, e.g.
`192.168.1.50:5000`).

## The conversation

| The app sends | When | Your timer |
| --- | --- | --- |
| `timer.connect {role}` | the timer is chosen (`primary`, `split` or `raceControl`) | open the port; report `timer.status {connected: true}` |
| `timer.setFrequencies {frequencies: [{seat, frequencyMHz, band, channel, pilotId}]}` | pilots are seated | tune each receiver |
| `timer.startDetection {}` | the race starts | start reporting passes |
| `timer.endDetection` | the race ends | stop |
| `timer.disconnect` | another timer is chosen, or the app stops | close the port |

| The timer sends | |
| --- | --- |
| `timer.detection {seat, frequencyMHz, peak, time}` | every gate pass; `time` is when it happened (RFC 3339), not when you sent it |
| `timer.status {connected, state, message, rssi: [{seat, value}], voltage}` | connection changes, and RSSI for the setup screen |

And in `initialize`, report the capability with its details — the app won't use a timer that doesn't:

```python
p.serve_timer({"name": "GateBox 8-way", "maxChannels": 8, "features": ["rssi", "frequencies"]}, MyTimer())
```

`features`: `rssi`, `frequencies` (the app may set them), `raceControl` (it can start races itself), `voltage`,
`split` (it can be a sector gate), `manual`.

## Code

```python
import fpvracepits

p = fpvracepits.Plugin()


class MyTimer:
    def connect(self, params):            # open the hardware
        p.timer_status(True, state="idle")

    def disconnect(self):
        p.timer_status(False)

    def set_frequencies(self, frequencies):
        self.seats = frequencies          # [{seat, frequencyMHz, …}]

    def start_detection(self, params):
        ...                               # start a thread that reads passes and calls:
        # p.detection(seat, frequency_mhz=5658, peak=180, time="2026-12-02T09:41:07.312Z")

    def end_detection(self):
        ...


p.serve_timer({"name": "My timer", "maxChannels": 8, "features": ["rssi", "frequencies"]}, MyTimer())

if __name__ == "__main__":
    p.run()
```

## Rules for timers

- **Time stamps come from the hardware's moment of the pass**, as precisely as you can — laps are measured between
  them. If the hardware has its own clock, send `timerTimeMs` too.
- **Never block** in `start_detection`: read in a thread, return at once.
- **Reconnect by yourself** after a USB hiccup, and report it with `timer.status`.
- No pass filtering by lap time: the app applies the club's minimum lap time. Report every pass.

## Test

In your plugin's folder:

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --timer 10           # connect, detect for 10 s, stop
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke
```

The stand-in app prints every detection and status. Then in the app: load the folder in developer mode, choose the
timer in **Settings → Timers → Add timer**, and run a practice heat.
