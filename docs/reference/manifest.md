# plugin.json reference

Every plugin's folder has a `plugin.json` at its top. The machine-readable version of this page is
[plugin.schema.json](../plugin.schema.json) (JSON Schema 2020-12): add
`"$schema": "https://fpv-race-pits.com/schemas/plugin.schema.json"` and your editor checks the file as you type.
`python3 scripts/validate.py <folder>` checks everything below, and more.

## Who it is

| Field | Required | Rules |
| --- | --- | --- |
| `id` | yes | lowercase reverse-DNS of something you own, ≤ 128 characters: `com.yourclub.lap-board`, `io.github.yourname.lap-board`. Never changes. `dev.fpvracepits.*`, `com.fpvracepits.*` and `au.org.aufpv.*` are reserved. |
| `name` | yes | what the app shows; the registry wants ≤ 40 characters |
| `version` | yes | semver: `1.0.0`, `1.2.0-beta.1`. Raise it for every change you publish. |
| `type` | registry: yes | `theme`, `scene`, `overlay`, `integration`, `timer`, `voice`, `ai-tool`, `automation`, `other` ([types](../concepts/plugin-types.md)) |
| `description` | registry: yes | 20–300 characters: what it does for a club |
| `author` | registry: yes | you or your club |
| `license` | registry: yes | an SPDX id: `MIT`, `Apache-2.0`, `GPL-3.0-only` … Not MIT? Add a `LICENSE` file too. |
| `manifestVersion` | no | `1` |
| `$schema` | no | the schema's address, for editors |

## Finding it (Browse plugins)

| Field | Rules |
| --- | --- |
| `categories` | 1–3 ids from [categories.json](../../categories.json): `streaming`, `screens`, `timing`, `race-formats`, `results`, `club-platforms`, `notifications`, `voice`, `ai`, `branding`, `data`, `pilots`, `video`, `examples` |
| `keywords` | ≤ 12 lowercase words people search for (≤ 32 characters each) |
| `screenshots` | ≤ 8: png, jpg or webp files in the folder (≤ 1 MB each; 16:9 is best) or `https://` addresses. The first is the card picture. Required for themes and scene packs. |
| `icon` | a square png or svg in the folder, ≤ 256 KB, no scripts in an svg |
| `homepage` | where people learn more |
| `sourceUrl` | where the source lives; the registry sets it to your repository, at the release it lists |

## What it needs

| Field | Rules |
| --- | --- |
| `minAppVersion` | the oldest fpv-race-pits it runs on (semver). `minHostVersion` is its older name; give either. |
| `protocol` | `"1"`, `"1.1"` or `"1.2"`: the newest protocol it needs. Set `"1.2"` when you use `apiScopes`, KV, slots, commands, destinations or hidden actions. |

## How it runs (code plugins)

| Field | Rules |
| --- | --- |
| `entry.run` | the command per platform. Keys, most specific first: `"<os>-<arch>"` (`darwin-arm64`), `"<os>"` (`windows`, `darwin`, `linux`), `"default"`. A value is `"bin/name"` or `{"command": "node", "args": ["main.mjs"]}`. `${pluginDir}`, `${dataDir}`, `${os}`, `${arch}` are expanded. |
| `entry.args`, `entry.env` | added to every command |
| `transport` | `stdio` (default) or `websocket` (the plugin runs elsewhere and connects) |
| `capabilities` | what it provides: `events`, `ui`, `timer`, `race-format`, `points`, `voice`, `ai`, `audio`, `video-source`, `video-processor`, `platform`, `hardware`, `event-sync`, `scene-source`. Code plugins list at least one. |
| `bundledBinaries` | registry only: compiled files committed in the folder, each `{path, sourceUrl, sha256, why}`; anything compiled that isn't listed is refused |

In the registry, `entry.run` uses `node`, `python3`/`python`, `deno` or `bun`, or `bin/<name>` for a Go plugin with
its `go.mod` (built here for every platform). See [plugin types](../concepts/plugin-types.md#how-code-runs-in-the-registry).

## What it may do

| Field | Rules |
| --- | --- |
| `permissions` | `store.read`, `notifications`, `network`, `sync.write`, `files`, `serial`, `video`, `audio`, `store.write` ([permissions](../concepts/permissions.md)) |
| `networkHosts` | the hosts `net.fetch` may reach: `example.com`, `*.example.com`, `192.168.1.20:5000` — no scheme or path. Needs `network`; `network` needs at least one. |
| `apiScopes` | 1.2: REST scopes for the plugin's own token: `read`, `stream`, `events:write`, `pilots:write`, `race-control`, `laps:write`, `results:write`, `timers`, `video`, `broadcast`, `audio`, `ai`, `elrs`, `sync`, `settings` |
| `subscribe` | bus topic patterns delivered from the start: `race.lap`, `race.*` ([events](../concepts/events.md)) |
| `publish` | topic patterns it may publish outside `plugin.<id>.*` (never `race`, `timer`, `plugins`, `plugin`, `store`, `settings`, `system`, `video`, `host`) |
| `adopt` | 1.2, fpv-race-pits team only: data a built-in predecessor kept |

## What it adds

| Field | What |
| --- | --- |
| `settings` | a JSON Schema subset; the app draws the form ([settings](../concepts/settings.md)) |
| `actions` | `[{name, title, description, paramsSchema, hidden}]`: buttons, REST and AI tools ([actions](../concepts/actions-and-ai-tools.md)) |
| `ui` | `{static, panels: [{id, title, path \| url, placement, width, height, icon}]}` ([panels](../concepts/ui-panels-and-pages.md)); panels need the `ui` capability |
| `contributes.pages` | `[{id, title, icon, section, path \| action + form, description}]` |
| `contributes.tools` | `[{name, title, description, action, scope, readOnly, destructive, consent}]` |
| `contributes.feeds` | `[{id, name, description, schema}]` |
| `contributes.webhooks` | `[{id, title, description}]` |
| `contributes.sceneSources` | `[{id, name, description, url, width, height, transparent, slots, tags, params}]`; needs `scene-source` |
| `contributes.sceneProfiles` | `[{id, name, description, appliesTo: {raceTypes, classes}, slots: {<slot>: <sceneSourceId>}}]` |
| `contributes.syncProvider` | `{name, description, remoteNoun, pushesResults}`; needs `event-sync` |
| `contributes.slots`, `commands`, `sources`, `destinations` | 1.2 ([PROTOCOL.md](../PROTOCOL.md) §5) |
| `contents` | content-only plugins (theme, scene, overlay with no `entry`): `{skins: ["skins/x.json" \| "skins/x.frpskin"], views: ["views/x.frpview"]}` |

## Per-type rules

| Type | Must | Must not |
| --- | --- | --- |
| `theme` | `contents.skins`; a screenshot | `entry`, permissions, hosts, scopes, actions, settings, topics, panels, tools, webhooks, feeds; code files |
| `scene` | `contents.views` or `contributes.sceneSources` (or an `entry`, for scenes with variables) | without `entry`: as theme |
| `overlay` | a panel, page, feed, scene source — or `contents.views` | — |
| `timer` | `entry`; `capabilities` has `timer` | — |
| `voice` | `entry`; `capabilities` has `voice` | — |
| `ai-tool` | `entry`; `contributes.tools` | — |
| `automation` | `entry`; `subscribe` or `contributes.webhooks` | — |
| `integration`, `other` | `entry` (or `"transport": "websocket"`) | — |

## A full example

```json
{
  "$schema": "https://fpv-race-pits.com/schemas/plugin.schema.json",
  "id": "io.github.yourname.discord-podium",
  "name": "Discord podium",
  "version": "1.2.0",
  "type": "integration",
  "description": "Posts the podium of every confirmed race to your Discord channel, and lets AI agents post one on request.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["notifications", "results"],
  "keywords": ["discord", "podium", "chat"],
  "screenshots": ["screenshots/discord.png"],
  "minAppVersion": "2.0.0",
  "protocol": "1.1",
  "entry": { "run": { "default": { "command": "node", "args": ["main.mjs"] } } },
  "capabilities": ["events"],
  "permissions": ["network", "notifications", "store.read"],
  "networkHosts": ["discord.com", "discordapp.com"],
  "subscribe": ["race.result"],
  "settings": {
    "type": "object",
    "required": ["webhookUrl"],
    "properties": {
      "webhookUrl": { "type": "string", "format": "password", "title": "Discord webhook address" },
      "onlyFinals": { "type": "boolean", "title": "Only post finals", "default": false }
    }
  },
  "actions": [
    { "name": "post-podium", "title": "Post a podium now",
      "paramsSchema": { "type": "object", "properties": { "raceId": { "type": "string", "title": "Race id (optional)" } } } }
  ],
  "contributes": {
    "tools": [
      { "name": "post_podium", "description": "Post the podium of a race (default: the last confirmed race) to the club's Discord channel.",
        "action": "post-podium", "scope": "broadcast", "consent": true }
    ]
  }
}
```
