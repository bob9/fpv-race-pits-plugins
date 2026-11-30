// Lap logger: logs every lap and publishes a running count on
// plugin.<id>.laps. Ship fpvracepits.mjs next to this file (the import below
// falls back to the SDK checkout for development).
let Plugin;
try {
  ({ Plugin } = await import("./fpvracepits.mjs"));
} catch {
  ({ Plugin } = await import("../../fpvracepits.mjs"));
}

const p = new Plugin();
let laps = 0;

p.onEvent("race.lap", async (ev) => {
  laps++;
  const lap = ev.data ?? {};
  p.log("info", `${p.settings.prefix ?? ""}lap ${lap.number} by ${lap.pilotId} (${laps} total)`);
  await p.publish(p.topic("laps"), { count: laps, seq: ev.seq });
});

p.onEvent("race.start", () => {
  laps = 0;
  console.log("race started; counter reset"); // goes to stderr -> plugin log
});

await p.run();
