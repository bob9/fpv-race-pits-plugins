// Keeps what the plugin heard about the current heat and answers the tool (tested in test/lib.test.mjs).

export class HeatLog {
  constructor() { this.reset(); }

  reset() {
    this.raceId = null;
    this.laps = new Map(); // pilotId → { name, laps: [ms], pbs }
    this.result = null;
  }

  lap(data) {
    const lap = data?.lap ?? {};
    if (data?.raceId && data.raceId !== this.raceId) { this.reset(); this.raceId = data.raceId; }
    if (lap.number === 0 || lap.isHoleshot) return;
    const id = data.pilotId ?? lap.pilotId;
    const p = this.laps.get(id) ?? { name: data?.pilot?.name ?? "Pilot", laps: [], pbs: 0 };
    p.laps.push(lap.lengthMs ?? 0);
    if (data.isPersonalBest) p.pbs++;
    this.laps.set(id, p);
  }

  results(data) {
    if (data?.raceId !== this.raceId) { this.reset(); this.raceId = data?.raceId ?? null; }
    this.result = data;
  }

  /** The tool's answer: plain data an agent can read out. */
  summary(pilot) {
    if (!this.raceId) return { heat: null, note: "No heat has run since the plugin started." };
    const rows = [];
    const order = (this.result?.results ?? []).map((r) => [r.pilotId, r]);
    const ids = order.length ? order.map(([id]) => id) : [...this.laps.keys()];
    for (const id of ids) {
      const p = this.laps.get(id);
      const r = order.find(([x]) => x === id)?.[1];
      const name = r?.pilot?.name ?? p?.name ?? "Pilot";
      const laps = p?.laps ?? [];
      rows.push({
        position: r?.position ?? null,
        pilot: name,
        laps: laps.length,
        bestLapSeconds: laps.length ? Math.min(...laps) / 1000 : null,
        personalBests: p?.pbs ?? 0,
      });
    }
    const filtered = pilot ? rows.filter((r) => r.pilot.toLowerCase() === String(pilot).toLowerCase()) : rows;
    return {
      heat: this.raceId,
      status: this.result ? (this.result.confirmed ? "confirmed" : "in review") : "racing",
      pilots: filtered,
      note: pilot && !filtered.length ? `${pilot} didn't fly in the last heat.` : undefined,
    };
  }
}
