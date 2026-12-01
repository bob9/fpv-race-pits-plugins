# Race stats for AI agents

Lets an AI agent connected to fpv-race-pits — Claude, ChatGPT, Gemini or any MCP client — answer questions about
today's racing. It is also the example of an **ai-tool** plugin: actions that become MCP tools.

Ask your agent:

- *"What were the five fastest laps today?"*
- *"How is Zippy doing today?"*
- *"Who's flying the most consistent laps?"*

## What it adds

| Tool for AI agents | Answers |
| --- | --- |
| `race-stats__fastest_laps` | the fastest laps today, or one pilot's (`limit`, `pilot`) |
| `race-stats__pilot_stats` | one pilot's laps, heats, best/average/median lap, spread and PBs (`pilot`) |
| `race-stats__consistency_ranking` | pilots ranked by how even their laps are (`limit`, `minLaps`) |

All three only read, so an agent with the **read** scope can use them. The same answers are buttons in
**Settings → Plugins → Race stats for AI agents**, plus **Start a new day**.

It counts laps from when it starts: turn it on at the start of the day.

## Permissions

None: it only listens to laps (`race.lap`).

## Try it

```sh
node --test plugins/race-stats/test/
python3 scripts/devhost.py plugins/race-stats --race --tool fastest_laps='{"limit": 3}' --tool pilot_stats='{"pilot": "Zippy"}'
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
