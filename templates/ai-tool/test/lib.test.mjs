import { test } from "node:test";
import assert from "node:assert/strict";
import { HeatLog } from "../lib.mjs";

const lap = (pilotId, name, number, lengthMs, pb = false) =>
  ({ raceId: "r1", pilotId, pilot: { name }, lap: { number, lengthMs, isHoleshot: number === 0 }, isPersonalBest: pb });

test("no heat yet", () => {
  assert.equal(new HeatLog().summary().heat, null);
});

test("laps and results become a summary", () => {
  const h = new HeatLog();
  h.lap(lap("a", "Zippy", 0, 1200));
  h.lap(lap("a", "Zippy", 1, 21430, true));
  h.lap(lap("b", "Blade", 1, 21990, true));
  h.lap(lap("a", "Zippy", 2, 20980, true));
  h.results({ raceId: "r1", confirmed: true, results: [
    { pilotId: "a", position: 1, pilot: { name: "Zippy" } }, { pilotId: "b", position: 2, pilot: { name: "Blade" } }] });
  const s = h.summary();
  assert.equal(s.status, "confirmed");
  assert.deepEqual(s.pilots[0], { position: 1, pilot: "Zippy", laps: 2, bestLapSeconds: 20.98, personalBests: 2 });
  assert.equal(h.summary("blade").pilots.length, 1);
  assert.match(h.summary("Nobody").note, /didn't fly/);
});

test("a new heat starts a new log", () => {
  const h = new HeatLog();
  h.lap(lap("a", "Zippy", 1, 21000));
  h.lap({ ...lap("a", "Zippy", 1, 22000), raceId: "r2" });
  assert.equal(h.summary().heat, "r2");
  assert.equal(h.summary().pilots[0].laps, 1);
});
