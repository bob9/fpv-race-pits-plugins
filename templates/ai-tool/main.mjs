// My AI tool — an fpv-race-pits plugin (type: ai-tool).
//
// contributes.tools turns the action "last-heat" into the MCP tool "ai-tool-template__last_heat_summary": any AI
// agent connected to fpv-race-pits (Claude, ChatGPT, Gemini …) can call it. readOnly tools need only the "read"
// scope and never change anything.
// Try it without the app, in this folder:  python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --tool last_heat_summary
import { Plugin } from "./fpvracepits.mjs";
import { HeatLog } from "./lib.mjs";

const p = new Plugin();
const heat = new HeatLog();

p.onEvent("race.lap", (ev) => heat.lap(ev.data));
p.onEvent("race.result", (ev) => heat.results(ev.data));
p.handle("action.last-heat", async ({ pilot } = {}) => heat.summary(pilot));
p.onReady(() => p.log("info", "ready: agents can ask about the last heat"));

await p.run();
