import { test } from "node:test";
import assert from "node:assert/strict";
import { Stats, stdev } from "../lib.mjs";

const lap = (pilotId, name, number, lengthMs, extra = {}) =>
  ({ raceId: "r1", pilotId, pilot: { name }, lap: { number, lengthMs, isHoleshot: number === 0 }, ...extra });

function day() {
  const s = new Stats();
  s.lap(lap("a", "Zippy", 0, 1200));
  [21430, 20980, 21120].forEach((ms, i) => s.lap(lap("a", "Zippy", i + 1, ms, { isPersonalBest: i < 2 })));
  [22010, 21550, 20870].forEach((ms, i) => s.lap(lap("b", "Mosquito", i + 1, ms)));
  [25000, 21000].forEach((ms, i) => s.lap(lap("c", "Turbo", i + 1, ms)));
  return s;
}

test("fastest laps, all and one pilot", () => {
  const s = day();
  assert.deepEqual(s.fastest({ limit: 2 }).laps, [{ pilot: "Mosquito", seconds: 20.87 }, { pilot: "Zippy", seconds: 20.98 }]);
  assert.equal(s.fastest({ pilot: "zip" }).laps.length, 3);
  assert.match(s.fastest({ pilot: "Nobody" }).note, /No laps/);
  assert.equal(s.fastest().lapsToday, 8);
});

test("one pilot's day", () => {
  const z = day().pilot({ pilot: "Zippy" });
  assert.equal(z.laps, 3);
  assert.equal(z.bestSeconds, 20.98);
  assert.equal(z.personalBests, 2);
  assert.equal(z.heats, 1);
});

test("consistency needs enough laps and ranks the steadiest first", () => {
  const r = day().consistency({ minLaps: 3 });
  assert.deepEqual(r.ranking.map((x) => x.pilot), ["Zippy", "Mosquito"]);
  assert.match(new Stats().consistency().note, /Nobody/);
});

test("holeshots and invalid laps don't count", () => {
  const s = new Stats();
  s.lap(lap("a", "Zippy", 0, 1200));
  s.lap({ ...lap("a", "Zippy", 1, 20000), lap: { number: 1, lengthMs: 20000, valid: false } });
  assert.equal(s.fastest().lapsToday, 0);
});

test("stdev", () => {
  assert.equal(stdev([1]), 0);
  assert.equal(Math.round(stdev([2, 4, 4, 4, 5, 5, 7, 9]) * 1000) / 1000, 2.138);
});
