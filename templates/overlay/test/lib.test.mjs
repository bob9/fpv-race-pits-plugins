// Run with: node --test test/   (CI runs it on every pull request)
import { test } from "node:test";
import assert from "node:assert/strict";
import { toLastLap, startsNewHeat } from "../lib.mjs";

test("a lap becomes what the overlay shows", () => {
  const shown = toLastLap({ lap: { number: 2, lengthMs: 20984 }, pilot: { name: "Zippy" }, position: 1, isPersonalBest: true });
  assert.deepEqual(shown, { pilot: "Zippy", lap: 2, seconds: 20.98, position: 1, personalBest: true });
});

test("the holeshot isn't a lap", () => {
  assert.equal(toLastLap({ lap: { number: 0, lengthMs: 1200, isHoleshot: true }, pilot: { name: "Zippy" } }), null);
});

test("a heat starts when the race starts running", () => {
  assert.equal(startsNewHeat("countdown", "running"), true);
  assert.equal(startsNewHeat("running", "running"), false);
  assert.equal(startsNewHeat("running", "finishing"), false);
});
