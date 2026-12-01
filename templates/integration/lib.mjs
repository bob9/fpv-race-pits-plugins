// Pure helpers (tested in test/lib.test.mjs): what we send, and what the website's answer means.

export const API = "https://api.example.com/v1"; // its host is in plugin.json networkHosts

/** A confirmed race.result → the website's results payload. */
export function toPayload(result, season = "") {
  return {
    raceId: result.raceId,
    season: season || undefined,
    results: (result.results ?? [])
      .filter((r) => r.valid !== false)
      .map((r) => ({
        position: r.position,
        pilot: r.pilot?.name ?? "",
        pilotId: r.pilotId,
        laps: r.lapsFinished ?? 0,
        timeSeconds: r.timeMs != null ? r.timeMs / 1000 : null,
        bestLapSeconds: r.bestLapMs != null ? r.bestLapMs / 1000 : null,
        dnf: Boolean(r.dnf),
      })),
  };
}

/** A plain-words problem for an HTTP status, or null when it worked. */
export function problemFor(status) {
  if (status >= 200 && status < 300) return null;
  if (status === 401 || status === 403) return "the website refused the API key: check it in the plugin's settings";
  if (status === 429) return "the website asked us to slow down; it will be sent again with the next heat";
  if (status >= 500) return `the website had a problem (${status}); try "Send a heat again" later`;
  return `the website answered ${status}`;
}
