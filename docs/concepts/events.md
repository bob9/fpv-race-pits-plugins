# Events

Everything that happens in fpv-race-pits is published on its **bus** as a topic with data. A plugin lists the topics
it wants in `plugin.json` → `subscribe` (or subscribes at run time), and gets each one as an `event`:

```json
{ "seq": 18231, "time": "2026-12-02T09:41:07.312Z", "topic": "race.lap", "eventId": "…", "data": { … } }
```

```js
p.onEvent("race.lap", async (ev) => { /* ev.data */ });         // JavaScript
```
```python
@p.on_event("race.result")                                       # Python
def on_result(ev): ...
```
```go
p.OnEvent("race.*", func(ctx context.Context, ev fpvracepits.Event) { /* ev.Data */ })  // Go
```

Patterns: an exact topic (`race.lap`), everything under a prefix (`race.*`), or everything (`*`, rarely what you
want). Events arrive in order, one at a time — a slow handler holds up the next one, so hand long work off.

## The topics

| Area | Topics |
| --- | --- |
| Race | `race.state`, `race.countdown`, `race.detection`, `race.lap`, `race.sector`, `race.positions`, `race.pilot-status`, `race.incident`, `race.result`, `race.updated` |
| Race control | `heat.staged`, `heat.called`, `queue.updated`, `race-control.auto-advance`, `race-control.log` |
| Results | `standings.updated`, `bracket.updated`, `record.set`, `flag.raised`, `flag.resolved` |
| Event data | `event.updated`, `registration.updated`, `pilot.updated`, `media.clip`, `job.updated`, `import.updated` |
| Timing | `timer.status` (and, only when named exactly, the high-rate `timer.rssi`, `timer.detection`) |
| Video | `video.health`, `recording.status`, `replay.state` |
| Broadcast | `scene.changed`, `broadcast.state`, `obs.status`, `stream.status`, `feed.viewers`, `feeds.changed` |
| Audio and AI | `audio.spoken`, `ai.commentary`, `ai.cue` |
| Integrations | `elrs.delivery`, `sync.status`, `sync.lap-correction`, `plugin.event`, `plugins.status` |
| System | `network.mode` (offline mode on/off), `system.health`, `settings.changed`, `theme.changed` |

High-rate topics (`timer.rssi`, `timer.detection`, `vision.detection`, `log.entry`) are only delivered when you name
them exactly — `*` and `timer.*` don't include them.

## The ones most plugins need

**`race.state`** — race control moved on: `idle` → `loaded` → `staged` → `armed` → `countdown` → `running` →
(`paused`) → `finishing` → `review` → `confirmed` (or `emergency-stopped`).

```json
{ "raceId": "c0ffee00-…", "phase": "running", "previousPhase": "countdown", "revision": 4 }
```

**`race.lap`** — a lap. Lap 0 (`isHoleshot: true`) is the pass that starts lap 1: most plugins skip it.

```json
{
  "raceId": "c0ffee00-…", "pilotId": "1111…", "position": 1, "lapsRemaining": 2,
  "isPersonalBest": true, "isEventBest": false,
  "pilot": { "id": "1111…", "name": "Zippy", "clubName": "Sample FPV Club", "country": "AU" },
  "lap": { "id": "…", "number": 1, "lengthMs": 21430, "valid": true, "isHoleshot": false,
           "isPersonalBest": true, "isEventBest": false, "isRaceBest": false }
}
```

**`race.result`** — results computed (`confirmed: false`, in review) and again when confirmed (`confirmed: true`).
Act on confirmed results.

```json
{
  "raceId": "c0ffee00-…", "status": "confirmed", "confirmed": true,
  "resultLine": "1. Zippy · 2. Mosquito · 3. Blade · 4. Turbo",
  "results": [
    { "position": 1, "pilotId": "1111…", "pilot": { "name": "Zippy" }, "lapsFinished": 3, "timeMs": 63530,
      "bestLapMs": 20980, "points": 4, "valid": true, "dnf": false, "eventId": "…", "roundId": "…", "classId": "…" }
  ]
}
```

**`heat.staged`** — the next heat is on the line: `{ "raceId": "…", "race": { "name": "Heat 3", "roundName": …,
"className": …, "raceType": "qualifying", "seats": [{ "seat": 0, "pilot": {…}, "frequencyMHz": 5658 }] } }`.

The stand-in app plays all of these: `python3 scripts/devhost.py <folder> --race` sends a whole heat, and
`--event race.result` sends one sample (`--event race.result=@mine.json` sends yours). Exact shapes of every topic
are in the app's API reference (`GET /api/v1/stream/topics`).

## Publishing your own

A plugin may always publish under its own namespace, `plugin.<id>.<anything>`:

```js
await p.publish(p.topic("ticker"), { laps });   // plugin.com.yourclub.lap-board.ticker
```

Its own pages hear these (see [panels and pages](ui-panels-and-pages.md)), and everything else sees them as
`plugin.event`. To publish another topic, list its pattern in `plugin.json` → `publish`; the app's own namespaces
(`race`, `timer`, `plugins`, `plugin`, `store`, `settings`, `system`, `video`, `host`) are never allowed.

## Data feeds for custom screens

For data a custom screen should show, declare a feed and publish its latest value:

```json
"contributes": { "feeds": [{ "id": "last-lap", "name": "Last lap", "description": "…" }] }
```
```js
await p.publishFeed("last-lap", { pilot: "Zippy", seconds: 20.98 });
```

The latest value of every feed is at `GET /api/v1/plugin-feeds` and on the realtime topic `plugins.feed` (256 KB at
most per value).
