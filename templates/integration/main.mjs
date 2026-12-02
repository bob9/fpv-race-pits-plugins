// My integration — an fpv-race-pits plugin (type: integration).
//
// Sends every confirmed heat's results to a results website. It reaches the internet only through fpv-race-pits
// (p.fetch), only to the host in plugin.json networkHosts, and keeps the API key in a secret setting.
// Try it without the app, in this folder:  python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action test
import { Plugin } from "./fpvracepits.mjs";
import { API, toPayload, problemFor } from "./lib.mjs";

const p = new Plugin();
const sent = new Set(); // race ids already sent this session

function headers() {
  const key = p.settings.apiKey;
  if (!key) throw new Error("add the API key in the plugin's settings first");
  return { Authorization: `Bearer ${key}`, Accept: "application/json" };
}

async function send(result) {
  const res = await p.fetch(`${API}/results`, { method: "POST", headers: headers(), body: toPayload(result, p.settings.season) });
  const problem = problemFor(res.status);
  if (problem) throw new Error(problem);
  sent.add(result.raceId);
  p.log("info", `sent the results of race ${result.raceId}`);
}

p.onEvent("race.result", async (ev) => {
  const result = ev.data ?? {};
  if (!result.confirmed || sent.has(result.raceId)) return; // only confirmed heats, once
  try {
    await send(result);
  } catch (e) {
    p.log("error", `results not sent: ${e.message ?? e}`);
    await p.notifyUser(`Results not sent: ${e.message ?? e}`, { level: "warning", title: "My integration" }).catch(() => {});
  }
});

p.handle("action.test", async () => {
  const res = await p.fetch(`${API}/me`, { headers: headers() });
  const problem = problemFor(res.status);
  if (problem) throw new Error(problem);
  return { ok: true, account: JSON.parse(res.body || "{}").name ?? "connected" };
});

p.handle("action.resend", async ({ raceId } = {}) => {
  if (!raceId) throw new Error("give the race id");
  const race = await p.store("getRace", { id: raceId });
  const results = await p.store("listResults", { id: race.eventId }); // the event's results
  await send({ raceId, confirmed: true, results: (results ?? []).filter((r) => r.raceId === raceId) });
  return { sent: true };
});

p.onReady(() => p.log("info", p.settings.apiKey ? "ready" : "ready — add the API key in Settings to start sending"));

await p.run();
