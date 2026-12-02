# Make an integration

An integration links fpv-race-pits to another system: a club or national platform, a results website, Discord or
Slack, a league, an event registration site. Template: [`templates/integration`](../../templates/integration);
also see `sdk/js/examples/discord-podium` and, for everything protocol 1.2 offers, `sdk/go/examples/sync-demo`.

## What it can do

| To… | Use | Asks for |
| --- | --- | --- |
| send results, laps or messages out | `race.result` / `race.lap` events + `p.fetch` | `network` + `networkHosts` |
| tell the race director something went wrong | `p.notifyUser` | `notifications` |
| read events, pilots, races, results | `p.store("listResults", {id})` | `store.read` |
| do anything the REST API can (create pilots, change results …) | `p.api(method, path, body)` (1.2) | `apiScopes` |
| receive calls from the other system | `contributes.webhooks` → `webhook.<id>` | — |
| import an event from the other system and keep it in sync | `contributes.syncProvider` + `sync.*` | `event-sync` capability, `sync.write` |
| sign in to the other system in the browser | `auth.loopback` (1.2) | — |
| choose per event where results go | `contributes.destinations` (1.2) | — |
| show its state in the app | `health.report`, `sync.report` (1.2) | — |

Ask only for what you use — every one is a question the club has to answer.

## plugin.json

```json
{
  "id": "io.github.yourname.results-site",
  "name": "Results to our website",
  "version": "1.0.0",
  "type": "integration",
  "description": "Sends the results of every confirmed heat to the club's results website.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["results", "club-platforms"],
  "keywords": ["results", "website", "api"],
  "entry": { "run": { "default": { "command": "node", "args": ["main.mjs"] } } },
  "capabilities": ["events"],
  "permissions": ["network", "notifications"],
  "networkHosts": ["api.yourclub.org"],
  "subscribe": ["race.result"],
  "settings": {
    "type": "object",
    "required": ["apiKey"],
    "properties": {
      "apiKey": { "type": "string", "format": "password", "title": "API key", "description": "From the website: Account → API keys." }
    }
  },
  "actions": [{ "name": "test", "title": "Check the connection" }]
}
```

## The code

```js
import { Plugin } from "./fpvracepits.mjs";
const p = new Plugin();

p.onEvent("race.result", async (ev) => {
  if (!ev.data.confirmed) return;                       // only confirmed results
  const res = await p.fetch("https://api.yourclub.org/v1/results", {
    method: "POST",
    headers: { Authorization: `Bearer ${p.settings.apiKey}` },
    body: { raceId: ev.data.raceId, results: ev.data.results.map((r) => ({ position: r.position, pilot: r.pilot?.name })) },
  });
  if (res.status >= 300) await p.notifyUser(`Results not sent (${res.status})`, { level: "warning" });
});

p.handle("action.test", async () => {
  const res = await p.fetch("https://api.yourclub.org/v1/me", { headers: { Authorization: `Bearer ${p.settings.apiKey}` } });
  if (res.status !== 200) throw new Error("the website refused the API key");
  return { ok: true };
});

p.run();
```

`p.fetch` returns `{status, headers, body}` (body as text; `JSON.parse` it). It only reaches `networkHosts`, so a
typo in a URL fails loudly instead of leaking data somewhere.

## Rules that matter for integrations

- **Secrets are settings** with `"format": "password"` — never in code, logs or the README. The registry refuses
  folders containing anything that looks like a token or webhook address.
- **Never block the race.** Send in the background, retry later, and tell the race director only when it matters.
  The event handler returns quickly.
- **Offline is normal at a field.** Check `p.offline` (1.2) or handle errors from `p.fetch`; send what waited on
  `netmode.resume`.
- **Send only what the other system needs**: pilot names and results, not the whole event.
- **Event sync** must never reshuffle heats that are under way or have run; mark those changes `skipped` with a
  `reason` ([PROTOCOL.md](../PROTOCOL.md) §4).

## Test

In your plugin's folder:

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --settings '{"apiKey": "test"}'
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --action test --settings '{"apiKey": "…"}' --allow-network
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --webhook strava='{"hello": 1}'
```

Without `--allow-network`, `net.fetch` is refused (after checking the permission and host), so you see exactly what
it would send. Keep the payload-building in a pure function (`lib.mjs`) with unit tests, as the template does.

## Platforms like AUFPV

A national or club platform (AUFPV is one) is the biggest kind of integration: sign-in, event sync, publishing
results, its own stream scenes, tools for agents. Such a plugin is usually Go, uses protocol 1.2, and may ship as a
signed download built elsewhere, listed here like any other plugin.
