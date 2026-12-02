# Make an automation

An automation does something by itself when racing happens: log every lap to a spreadsheet, announce a pilot's
50th lap, back up results after each heat, light the gate LEDs for the leader, answer a webhook. Examples:
[`bob9/fpv-race-pits-plugin-race-log`](https://github.com/bob9/fpv-race-pits-plugin-race-log) (a CSV of every lap) and [`templates/automation`](../../templates/automation)
(a tally saved in its own folder, with milestones).

## The shape

```json
{
  "type": "automation",
  "entry": { "run": { "windows": { "command": "python", "args": ["main.py"] }, "default": { "command": "python3", "args": ["main.py"] } } },
  "capabilities": ["events"],
  "permissions": ["files", "notifications"],
  "subscribe": ["race.lap", "race.result"]
}
```

An automation must listen to something: `subscribe` topics, or `contributes.webhooks` for calls from outside.

```python
@p.on_event("race.result")
def on_result(ev):
    data = ev["data"]
    if not data["confirmed"]:
        return
    ...
```

## Triggers

| When | Topic |
| --- | --- |
| a lap | `race.lap` (skip `lap.isHoleshot`) |
| the race starts, ends, is confirmed | `race.state` (`phase`) |
| results are in / confirmed | `race.result` (`confirmed`) |
| the next heat is on the line | `heat.staged` |
| standings or the bracket changed | `standings.updated`, `bracket.updated` |
| a record was set | `record.set` |
| offline mode went on or off | `network.mode` |
| another system calls you | `contributes.webhooks: [{"id": "strava"}]` → the request `webhook.strava` |

All topics and payloads: [events](../concepts/events.md).

## Webhooks in

```json
"contributes": { "webhooks": [{ "id": "checkin", "title": "Check-in desk", "description": "The check-in tablet posts here." }] }
```

The club finds the secret address under **Settings → Plugins → the plugin → Webhooks**
(`/api/plugin-hooks/<id>/checkin?key=…`; they can make a new key). A POST there (1 MB or less) reaches your plugin:

```js
p.handle("webhook.checkin", async ({ method, headers, query, body }) => {
  // body is what was posted; what you return is the HTTP answer
  return { ok: true };
});
```

## Rules for automations

- **Idempotent**: results arrive twice (in review, then confirmed); events can repeat after a restart. Remember
  what you've done (`raceId`s) and don't do it twice.
- **Don't flood**: `ui.notify` is limited to 10 a minute; say what matters.
- **Persist** what must survive a restart (files with the `files` permission, or KV with protocol 1.2).
- **Quick handlers**: hand long work to a thread or a promise; the next event waits for this one.

## Test

In your plugin's folder:

```sh
python3 -m unittest discover -s tests
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action tally
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --webhook checkin='{"pilot": "Zippy"}'
```
