"""My timer — an fpv-race-pits plugin (type: timer).

The timer capability: fpv-race-pits connects to it, tells it which frequencies are on track (one per seat), starts
and stops detection, and gets a timer.detection for every gate pass. This one invents passes so you can practise;
replace the thread in start_detection with reads from your hardware (serial: ask for the "serial" permission).
Try it without the app, in this folder:  python3 ../fpv-race-pits-plugins/scripts/devhost.py . --timer 5 --settings '{"minLapSeconds": 1, "maxLapSeconds": 2}'
"""

import random
import threading

import fpvracepits

p = fpvracepits.Plugin()


class PretendTimer:
    def __init__(self) -> None:
        self.seats = []
        self.stop = threading.Event()
        self.threads = []

    # fpv-race-pits → timer
    def connect(self, params):
        p.timer_status(True, state="idle", message="pretend timer ready")

    def disconnect(self):
        self.end_detection()
        p.timer_status(False)

    def set_frequencies(self, frequencies):
        # [{seat, frequencyMHz, band, channel, pilotId}, …]: one per seat on track
        self.seats = [f for f in frequencies if f.get("frequencyMHz")]
        p.log("info", f"{len(self.seats)} seats: " + ", ".join(str(f["frequencyMHz"]) for f in self.seats))

    def start_detection(self, params):
        self.end_detection()
        self.stop = threading.Event()
        for seat in self.seats:
            t = threading.Thread(target=self.fly, args=(seat, self.stop), daemon=True)
            t.start()
            self.threads.append(t)
        p.timer_status(True, state="detecting")

    def end_detection(self):
        self.stop.set()
        for t in self.threads:
            t.join(timeout=1)
        self.threads = []

    # the "hardware": a pass every minLap..maxLap seconds per seat
    def fly(self, seat, stop):
        lo = float(p.settings.get("minLapSeconds", 18))
        hi = max(lo, float(p.settings.get("maxLapSeconds", 26)))
        while not stop.wait(random.uniform(lo, hi)):
            try:
                p.detection(seat["seat"], frequency_mhz=seat["frequencyMHz"], peak=random.randint(160, 220))
            except fpvracepits.RPCError as e:
                p.log("warn", f"detection not delivered: {e.message}")


p.serve_timer({"name": "Pretend timer", "maxChannels": 8, "features": ["frequencies", "rssi"]}, PretendTimer())

if __name__ == "__main__":
    p.run()
