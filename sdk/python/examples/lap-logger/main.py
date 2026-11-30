"""Lap logger: logs every lap and publishes a running count on
plugin.<id>.laps. Ship fpvracepits.py next to this file."""

import os
import sys

try:
    import fpvracepits
except ImportError:  # running from the SDK checkout
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import fpvracepits

p = fpvracepits.Plugin()
laps = 0


@p.on_event("race.lap")
def on_lap(ev):
    global laps
    laps += 1
    lap = ev.get("data") or {}
    prefix = p.settings.get("prefix", "")
    p.log("info", f"{prefix}lap {lap.get('number')} by {lap.get('pilotId')} ({laps} total)")
    p.publish(p.topic("laps"), {"count": laps, "seq": ev["seq"]})


@p.on_event("race.start")
def on_start(ev):
    global laps
    laps = 0
    print("race started; counter reset")  # goes to stderr -> plugin log


if __name__ == "__main__":
    p.run()
