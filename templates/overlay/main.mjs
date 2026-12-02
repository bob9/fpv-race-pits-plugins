// My overlay — an fpv-race-pits plugin (type: overlay).
//
// Listens to race.lap and race.state, keeps the last lap of the heat, and shares it two ways:
//   - on plugin.<id>.last-lap, which its panel (ui/index.html) shows, sandboxed, on the stream;
//   - as the data feed "last-lap" (contributes.feeds), which custom screens can bind to.
// Try it without the app, in this folder:  python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action current
import { Plugin } from "./fpvracepits.mjs";
import { toLastLap, startsNewHeat } from "./lib.mjs";

const p = new Plugin();
let last = null;
let phase = "idle";

const view = () => ({
  title: p.settings.title ?? "Last lap",
  showPosition: p.settings.showPosition ?? true,
  phase,
  last,
});

async function share() {
  try {
    await p.publish(p.topic("last-lap"), view()); // the panel listens to this
    await p.publishFeed("last-lap", last ?? {});  // custom screens bind to this
  } catch (e) {
    p.log("warn", `couldn't share the lap: ${e.message ?? e}`);
  }
}

p.onEvent("race.lap", async (ev) => {
  const lap = toLastLap(ev.data);
  if (!lap) return;
  last = lap;
  await share();
});

p.onEvent("race.state", async (ev) => {
  const next = ev.data?.phase ?? phase;
  if (startsNewHeat(phase, next)) last = null;
  phase = next;
  await share();
});

p.onSettingsChanged(share);
p.handle("action.current", async () => view());
p.onReady(async () => {
  p.log("info", "ready");
  await share();
});

await p.run();
