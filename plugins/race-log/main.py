"""Race log (CSV) — a bundled example plugin for fpv-race-pits.

Appends every lap to a CSV file in the plugin's private data folder (it asks
for the "files" permission). Action "summary" reports the file and row count.
"""

import csv
import os
import threading

import fpvracepits

p = fpvracepits.Plugin()
lock = threading.Lock()
rows = 0

HEADER = ["time", "race_id", "pilot", "pilot_id", "lap", "lap_seconds", "position", "personal_best"]


def path():
    data_dir = (p.init or {}).get("plugin", {}).get("dataDir") or os.environ.get("FRP_DATA_DIR", ".")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, p.settings.get("fileName") or "laps.csv")


def delimiter():
    sep = p.settings.get("separator") or ","
    return "\t" if sep == "tab" else sep


def count_rows(file):
    try:
        with open(file, newline="", encoding="utf-8") as f:
            return max(sum(1 for _ in f) - 1, 0)
    except FileNotFoundError:
        return 0


@p.on_event("race.lap")
def on_lap(ev):
    global rows
    d = ev.get("data") or {}
    lap = d.get("lap") or {}
    if (lap.get("number") == 0 or lap.get("isHoleshot")) and not p.settings.get("includeHoleshot"):
        return
    file = path()
    with lock:
        new = not os.path.exists(file)
        with open(file, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=delimiter())
            if new:
                w.writerow(HEADER)
            w.writerow([
                ev.get("time", ""),
                d.get("raceId", ""),
                (d.get("pilot") or {}).get("name", ""),
                d.get("pilotId", ""),
                lap.get("number", ""),
                f"{(lap.get('lengthMs') or 0) / 1000:.3f}",
                d.get("position") or "",
                "yes" if d.get("isPersonalBest") else "",
            ])
        rows = count_rows(file)
    p.log("info", f"logged lap {lap.get('number')} for {(d.get('pilot') or {}).get('name', 'pilot')}", rows=rows)


@p.handle("action.summary")
def summary(_params):
    file = path()
    return {"file": file, "rows": count_rows(file)}


@p.on_ready
def ready():
    p.log("info", f"writing laps to {path()}")


if __name__ == "__main__":
    p.run()
