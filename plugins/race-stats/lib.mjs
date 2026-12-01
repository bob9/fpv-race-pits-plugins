// Today's laps, and the answers to the three tools (tested in test/lib.test.mjs).

const round = (ms) => Math.round(ms) / 1000;

export class Stats {
  constructor() {
    this.pilots = new Map(); // pilotId → { name, laps: [{ ms, raceId }], pbs, races: Set }
  }

  lap(data) {
    const lap = data?.lap ?? {};
    if (lap.number === 0 || lap.isHoleshot || lap.valid === false || !(lap.lengthMs > 0)) return;
    const id = data.pilotId ?? lap.pilotId;
    if (!id) return;
    const p = this.pilots.get(id) ?? { name: data?.pilot?.name ?? "Pilot", laps: [], pbs: 0, races: new Set() };
    if (data?.pilot?.name) p.name = data.pilot.name;
    p.laps.push({ ms: lap.lengthMs, raceId: data.raceId });
    if (data.isPersonalBest) p.pbs++;
    if (data.raceId) p.races.add(data.raceId);
    this.pilots.set(id, p);
  }

  find(name) {
    const want = String(name ?? "").trim().toLowerCase();
    for (const p of this.pilots.values()) if (p.name.toLowerCase() === want) return p;
    for (const p of this.pilots.values()) if (p.name.toLowerCase().includes(want)) return p;
    return null;
  }

  /** fastest_laps: the quickest laps today, optionally of one pilot. */
  fastest({ limit = 5, pilot } = {}) {
    const n = Math.max(1, Math.min(50, Number(limit) || 5));
    let pool = [...this.pilots.values()];
    if (pilot) {
      const p = this.find(pilot);
      if (!p) return { laps: [], note: `No laps from ${pilot} today.` };
      pool = [p];
    }
    const laps = pool.flatMap((p) => p.laps.map((l) => ({ pilot: p.name, seconds: round(l.ms) })));
    laps.sort((a, b) => a.seconds - b.seconds);
    return { laps: laps.slice(0, n), lapsToday: laps.length };
  }

  /** pilot_stats: one pilot's day. */
  pilot({ pilot } = {}) {
    const p = this.find(pilot);
    if (!p) return { pilot: pilot ?? null, note: `No laps from ${pilot} today.`, known: [...this.pilots.values()].map((x) => x.name) };
    const ms = p.laps.map((l) => l.ms);
    const sorted = [...ms].sort((a, b) => a - b);
    const mean = ms.reduce((a, b) => a + b, 0) / ms.length;
    return {
      pilot: p.name,
      laps: ms.length,
      heats: p.races.size,
      bestSeconds: round(sorted[0]),
      averageSeconds: round(mean),
      medianSeconds: round(sorted[Math.floor((sorted.length - 1) / 2)]),
      spreadSeconds: round(stdev(ms)),
      personalBests: p.pbs,
    };
  }

  /** consistency_ranking: who flies the most even laps (smallest spread), with enough laps to count. */
  consistency({ limit = 5, minLaps = 3 } = {}) {
    const need = Math.max(2, Number(minLaps) || 3);
    const rows = [...this.pilots.values()]
      .filter((p) => p.laps.length >= need)
      .map((p) => {
        const ms = p.laps.map((l) => l.ms);
        return { pilot: p.name, laps: ms.length, spreadSeconds: round(stdev(ms)), averageSeconds: round(ms.reduce((a, b) => a + b, 0) / ms.length) };
      })
      .sort((a, b) => a.spreadSeconds - b.spreadSeconds || a.averageSeconds - b.averageSeconds);
    return {
      ranking: rows.slice(0, Math.max(1, Math.min(50, Number(limit) || 5))),
      note: rows.length ? "spreadSeconds is the standard deviation of the pilot's lap times: smaller is steadier." : `Nobody has ${need} laps yet today.`,
    };
  }
}

export function stdev(xs) {
  if (xs.length < 2) return 0;
  const m = xs.reduce((a, b) => a + b, 0) / xs.length;
  return Math.sqrt(xs.reduce((a, x) => a + (x - m) ** 2, 0) / (xs.length - 1));
}
