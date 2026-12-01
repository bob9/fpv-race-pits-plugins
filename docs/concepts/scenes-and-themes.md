# Scenes, screens and themes

Three things decide what the stream, the big screen and the app look like. Plugins can bring all three.

| | What it is | In the app | In a plugin |
| --- | --- | --- | --- |
| **Skin** (theme) | colours, fonts, corners, backgrounds, overlay frames — for every surface | Settings → Skins | `contents.skins`: a `.json` skin or a `.frpskin` |
| **Screen** (custom view) | a layout of widgets (leaderboard, clock, up next …) on a grid | Broadcast → Custom views | `contents.views`: `.frpview` files |
| **Scene source** | a page at an address that OBS or the stream director shows | Broadcast → OBS & overlays, the stream director | `contributes.sceneSources` + `sceneProfiles` |

A screen wears whatever skin the club has on, with the club's own logo and sponsors — so a scene pack and a theme
combine.

## Skins

A skin document (`format: "frpskin/1"`) holds a `look` that applies everywhere and optional per-surface overrides
(`surfaces.app`, `stream`, `bigscreen`, `phone`, `website`). Pictures and fonts travel inside it (inline, in a
`.json`) or next to it (`assets/` in a `.frpskin` zip). Every token, value and limit is in
[the theme guide](../guides/theme.md). A skin never contains the club's name, logos or sponsors.

## Screens (.frpview)

A `.frpview` is one screen, exported from **Broadcast → Custom views → Share file**: its size (`1920x1080`,
`1280x720`, `3840x2160`, `1080x1920` or `responsive`), background (`theme`, `transparent` for OBS, or a colour), a
grid, and widgets placed on it, plus any pictures and videos it uses, inline. The club puts one on air in place of
a built-in scene (**Use this screen**, in the designer under **On air**) or copies its OBS address. Widgets and
their settings are in [the scene guide](../guides/scene.md).

## Scene sources and profiles

For scenes that live at an address — your plugin's own overlay page, or a page on another website:

```json
"capabilities": ["scene-source"],
"contributes": {
  "sceneSources": [
    { "id": "board", "name": "Leaderboard", "url": "{baseUrl}/overlay/leaderboard?event={eventId}",
      "width": 600, "height": 900, "transparent": true, "slots": ["leaderboard"] }
  ],
  "sceneProfiles": [
    { "id": "finals", "name": "Finals look", "appliesTo": { "raceTypes": ["finals"] },
      "slots": { "leaderboard": "board" } }
  ]
}
```

- **URL placeholders**: `{eventId}` `{raceId}` `{roundId}` `{classId}` `{clubId}` `{heat}` `{baseUrl}` (this
  fpv-race-pits) and any variables a plugin with code returns from `scenes.variables` (its own website, an id in
  another system). A placeholder at the very start must give an http(s) address; a query parameter with no value is
  dropped; any other empty placeholder makes the scene "not ready".
- **Slots** — the moments of a race day: `starting-soon`, `up-next`, `lineup`, `race`, `results`, `leaderboard`,
  `qualifying`, `bracket`, `podium`, `break`, `ending`.
- **Profiles** say which scene to show for each slot, for some race types (`practice`, `qualifying`, `time-trials`,
  `finals`, `any`) and classes. When several apply, the most specific wins; an empty slot falls back to the built-in
  scene.

A plugin with only scene sources and profiles (and the `scene-source` capability) runs no code. `GET
/api/v1/plugin-scene-sources?eventId=…` shows them all resolved; the shape is in [PROTOCOL.md](../PROTOCOL.md) §6.
