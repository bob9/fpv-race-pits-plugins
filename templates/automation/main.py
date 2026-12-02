"""My automation — an fpv-race-pits plugin (type: automation).

Counts laps and heat wins per pilot as racing happens, saves the tally in the plugin's own data folder (the "files"
permission) so a restart doesn't lose it, and announces milestones (the "notifications" permission).
Try it without the app, in this folder:  python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action tally
"""

import json
import os
import threading

import fpvracepits
from tally import Tally

p = fpvracepits.Plugin()
lock = threading.Lock()
tally = Tally()


def data_file() -> str:
    d = ((p.init or {}).get("plugin") or {}).get("dataDir") or os.environ.get("FRP_DATA_DIR", ".")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "tally.json")


def save() -> None:
    tmp = data_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(tally.to_json(), f)
    os.replace(tmp, data_file())


@p.on_ready
def ready():
    global tally
    try:
        with open(data_file(), encoding="utf-8") as f:
            tally = Tally(json.load(f))
    except (FileNotFoundError, ValueError):
        tally = Tally()
    p.log("info", f"ready: {len(tally.pilots)} pilots in today's tally")


@p.on_event("race.lap")
def on_lap(ev):
    with lock:
        msg = tally.lap(ev.get("data") or {}, int(p.settings.get("milestone", 50) or 0))
        save()
    if msg:
        try:
            p.notify_user(msg, level="success", title="Milestone")
        except fpvracepits.RPCError as e:
            p.log("warn", f"couldn't announce it: {e.message}")


@p.on_event("race.result")
def on_result(ev):
    with lock:
        tally.result(ev.get("data") or {})
        save()


@p.handle("action.tally")
def show(_params):
    with lock:
        return {"pilots": tally.table()}


@p.handle("action.reset")
def reset(_params):
    global tally
    with lock:
        tally = Tally()
        save()
    p.log("info", "tally cleared")
    return {"cleared": True}


if __name__ == "__main__":
    p.run()
