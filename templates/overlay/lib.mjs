// The overlay's logic, kept free of I/O so test/lib.test.mjs can check it.

/** A race.lap event's data → what the overlay shows, or null for a holeshot. */
export function toLastLap(data) {
  const lap = data?.lap ?? {};
  if (lap.number === 0 || lap.isHoleshot) return null; // the pass that starts lap 1 isn't a lap
  return {
    pilot: data?.pilot?.name ?? "Pilot",
    lap: lap.number ?? 0,
    seconds: Math.round((lap.lengthMs ?? 0) / 10) / 100,
    position: data?.position ?? null,
    personalBest: Boolean(data?.isPersonalBest),
  };
}

/** A new heat starts with an empty overlay. */
export function startsNewHeat(previousPhase, phase) {
  return phase === "running" && previousPhase !== "running";
}
