import { test } from "node:test";
import assert from "node:assert/strict";
import { toPayload, problemFor } from "../lib.mjs";

test("a confirmed result becomes the website's payload", () => {
  const payload = toPayload({
    raceId: "r1",
    results: [
      { position: 1, pilotId: "p1", pilot: { name: "Zippy" }, lapsFinished: 3, timeMs: 63530, bestLapMs: 20980 },
      { position: 2, pilotId: "p2", pilot: { name: "Blade" }, lapsFinished: 2, timeMs: null, dnf: true },
      { position: 3, pilotId: "p3", valid: false },
    ],
  }, "2026");
  assert.equal(payload.season, "2026");
  assert.equal(payload.results.length, 2);
  assert.deepEqual(payload.results[0], { position: 1, pilot: "Zippy", pilotId: "p1", laps: 3, timeSeconds: 63.53, bestLapSeconds: 20.98, dnf: false });
  assert.equal(payload.results[1].dnf, true);
});

test("HTTP answers in plain words", () => {
  assert.equal(problemFor(201), null);
  assert.match(problemFor(401), /API key/);
  assert.match(problemFor(503), /problem/);
});
