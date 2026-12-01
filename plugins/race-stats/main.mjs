// Race stats for AI agents — an fpv-race-pits plugin (type: ai-tool).
//
// It listens to every lap and answers three read-only tools any AI agent connected to fpv-race-pits can call
// (as race-stats__fastest_laps, race-stats__pilot_stats and race-stats__consistency_ranking):
//   "What were the five fastest laps today?"  "How is Zippy doing?"  "Who flies the most consistent laps?"
// It keeps today's laps in memory: a restart starts the count again.
// Try it without the app:  python3 scripts/devhost.py plugins/race-stats --race --tool consistency_ranking
import { Plugin } from "./fpvracepits.mjs";
import { Stats } from "./lib.mjs";

const p = new Plugin();
let stats = new Stats();

p.onEvent("race.lap", (ev) => stats.lap(ev.data));

p.handle("action.fastest-laps", async (params = {}) => stats.fastest(params));
p.handle("action.pilot-stats", async (params = {}) => {
  if (!params.pilot) throw new Error("give the pilot's name");
  return stats.pilot(params);
});
p.handle("action.consistency", async (params = {}) => stats.consistency(params));
p.handle("action.reset", async () => {
  stats = new Stats();
  p.log("info", "today's laps cleared");
  return { cleared: true };
});

p.onReady(() => p.log("info", "ready: counting today's laps for AI agents"));
await p.run();
