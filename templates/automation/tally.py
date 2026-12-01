"""The automation's logic, free of I/O so tests/test_tally.py can check it."""

from typing import Any, Dict, List, Optional


class Tally:
    def __init__(self, data: Optional[Dict[str, Any]] = None) -> None:
        self.pilots: Dict[str, Dict[str, Any]] = dict((data or {}).get("pilots") or {})
        self.counted_results: List[str] = list((data or {}).get("countedResults") or [])

    def lap(self, data: Dict[str, Any], milestone: int) -> Optional[str]:
        """Count a lap; returns a message when the pilot reaches a milestone."""
        lap = data.get("lap") or {}
        if lap.get("number") == 0 or lap.get("isHoleshot"):
            return None
        pid = data.get("pilotId") or lap.get("pilotId") or "?"
        p = self.pilots.setdefault(pid, {"name": (data.get("pilot") or {}).get("name", "Pilot"), "laps": 0, "wins": 0})
        p["laps"] += 1
        if milestone and p["laps"] % milestone == 0:
            return f"{p['name']} just flew lap {p['laps']} today!"
        return None

    def result(self, data: Dict[str, Any]) -> None:
        """Count the winner of a confirmed heat, once."""
        if not data.get("confirmed") or data.get("raceId") in self.counted_results:
            return
        self.counted_results.append(data.get("raceId"))
        for r in data.get("results") or []:
            if r.get("position") == 1:
                p = self.pilots.setdefault(r.get("pilotId"), {"name": (r.get("pilot") or {}).get("name", "Pilot"), "laps": 0, "wins": 0})
                p["wins"] += 1

    def table(self) -> List[Dict[str, Any]]:
        return sorted(({"pilot": p["name"], "laps": p["laps"], "wins": p["wins"]} for p in self.pilots.values()),
                      key=lambda r: (-r["wins"], -r["laps"], r["pilot"]))

    def to_json(self) -> Dict[str, Any]:
        return {"pilots": self.pilots, "countedResults": self.counted_results[-500:]}
