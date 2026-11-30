// Lap ticker — a bundled example plugin for fpv-race-pits.
//
// It listens to race.lap / race.state, keeps the most recent laps and
// publishes the ticker on plugin.<id>.ticker. Its panel (ui/index.html) runs
// in a sandboxed frame inside fpv-race-pits and receives those messages over
// postMessage. Two actions are exposed: "snapshot" and "clear".
import { Plugin } from "./fpvracepits.mjs";

const p = new Plugin();
let laps = [];
let phase = "idle";
let total = 0;

const settings = () => ({
  title: p.settings.title ?? "Lap ticker",
  rows: Number(p.settings.rows ?? 8),
  showLapTimes: p.settings.showLapTimes ?? true,
  highlight: p.settings.highlight ?? "personal-best",
});

function state() {
  const s = settings();
  return { ...s, phase, total, laps: laps.slice(0, s.rows) };
}

async function publish() {
  try {
    await p.publish(p.topic("ticker"), state());
  } catch (e) {
    p.log("warn", `publish failed: ${e.message ?? e}`);
  }
}

p.onEvent("race.lap", async (ev) => {
  const d = ev.data ?? {};
  const lap = d.lap ?? {};
  if (lap.number === 0 || lap.isHoleshot) return; // holeshot is not a lap
  total++;
  laps.unshift({
    seq: ev.seq,
    pilot: d.pilot?.name ?? "Pilot",
    pilotId: d.pilotId ?? lap.pilotId ?? "",
    lap: lap.number ?? 0,
    lengthMs: lap.lengthMs ?? 0,
    position: d.position ?? null,
    personalBest: !!d.isPersonalBest,
    eventBest: !!d.isEventBest,
    at: ev.time,
  });
  laps = laps.slice(0, 30);
  const secs = ((lap.lengthMs ?? 0) / 1000).toFixed(2);
  p.log("info", `${d.pilot?.name ?? "pilot"} lap ${lap.number} ${secs}s${d.isPersonalBest ? " (PB)" : ""}`);
  await publish();
});

p.onEvent("race.state", async (ev) => {
  const next = ev.data?.phase ?? phase;
  if (next === phase) return;
  if (next === "running" && phase !== "running") {
    laps = [];
    total = 0;
  }
  phase = next;
  await publish();
});

p.onSettingsChanged(async () => {
  p.log("info", "settings changed");
  await publish();
});

p.handle("action.snapshot", async () => state());
p.handle("action.clear", async () => {
  laps = [];
  total = 0;
  await publish();
  p.log("info", "ticker cleared");
  return { cleared: true };
});

p.onReady(async () => {
  p.log("info", `ready — showing ${settings().rows} laps`);
  await publish();
});

await p.run();
