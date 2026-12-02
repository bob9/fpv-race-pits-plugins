# Make a scene pack

A scene pack brings stream and big-screen **screens** — layouts of live widgets made in the app's screen designer —
and, optionally, URL **scene sources** with profiles that say which scene to show when. A pack of screens is
**content only**: no code, no permissions. Example: [`bob9/fpv-race-pits-plugin-finals-screens`](https://github.com/bob9/fpv-race-pits-plugin-finals-screens);
template: [`templates/scene`](../../templates/scene).

## The folder

```
your-plugin/
  plugin.json               "type": "scene", "contents": {"views": ["views/<screen>.frpview", …]}
  views/<screen>.frpview    one file per screen (up to 24)
  screenshots/<screen>.png  required: at least one
  README.md  CHANGELOG.md
```

```json
{
  "id": "io.github.yourname.finals-pack",
  "name": "Finals pack",
  "version": "1.0.0",
  "type": "scene",
  "description": "Three screens for finals: the race over video, the bracket between heats, the podium.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["streaming", "screens"],
  "keywords": ["finals", "bracket", "podium", "obs"],
  "screenshots": ["screenshots/race.png", "screenshots/bracket.png"],
  "contents": { "views": ["views/race.frpview", "views/bracket.frpview", "views/podium.frpview"] }
}
```

Turned on, each screen appears in **Broadcast → Custom views**, wearing the club's skin, logo and sponsors. The club
puts it on air in place of a built-in scene (open it, then under **On air** press **Use this screen**), or copies its
OBS address. Turned off, the screens go again.

## Making the screens

Design them in the app: **Broadcast → Custom views → New screen**, drag widgets onto it, **Save**, then **Share
file** to download the `.frpview`. Put it in `views/`. That's all — the file holds the screen and any pictures or
videos it uses.

By hand, a `.frpview` looks like this:

```json
{
  "format": "fpv-race-pits-view",
  "version": 1,
  "exportedAt": "2026-12-01T00:00:00Z",
  "view": {
    "name": "Finals: race",
    "description": "See-through, for OBS over the pilot cameras.",
    "size": "1920x1080",
    "background": "transparent",
    "theme": { "look": "pro" },
    "grid": { "columns": 12, "rows": 12, "gap": 16, "padding": 32 },
    "widgets": [
      { "id": "board", "type": "leaderboard", "col": 1, "row": 3, "colSpan": 3, "rowSpan": 6, "props": { "mode": "heat", "rows": 6 } },
      { "id": "clock", "type": "race-clock", "col": 10, "row": 3, "colSpan": 3, "rowSpan": 2, "props": { "size": "xl" } }
    ],
    "eventId": null,
    "scene": true
  },
  "assets": []
}
```

| Field | Values |
| --- | --- |
| `size` | `1920x1080`, `1280x720`, `3840x2160`, `1080x1920` (portrait), any `WxH` from 320x240 to 3840x3840, or `responsive` |
| `background` | `theme` (the club's broadcast background), `transparent` (for OBS over video), or `#RRGGBB` |
| `theme.look` | `pro` (TV graphics) or `classic`; `theme.accent` a colour |
| `grid` | 1–48 columns and rows; `gap` 0–200 and `padding` 0–400 px |
| `widgets` | up to 60, each on the grid (`col`, `row`, `colSpan`, `rowSpan`, from 1) or placed freely (`rect: {x, y, w, h, unit: "px"\|"%"}`) |
| `eventId` | always `null` in a shared screen: it shows the club's active event |

Each widget can also have `style` (colours, radius, padding, opacity, font, shadow, blur), `animation` (`in`/`out`:
`fade`, `slide-up`, `zoom`, `pop`, `wipe` …) and `showWhen` (`always`, `racing`, `staged`, `results`,
`between-heats`, `not-racing`).

### Widgets

| Type | Shows | Props |
| --- | --- | --- |
| `leaderboard` | positions in the heat, or the standings | `mode` (`auto`, `heat`, `standings`), `rows`, `showBestLap`, `showLastLap`, `showLaps`, `showGap`, `showChannels` |
| `race-clock` | the race clock | `showHeat`, `showPhase`, `precision`, `size`, `style` |
| `header` | a bar with the title and clock | `title`, `subtitle`, `showLogo`, `showClubName`, `showClock` |
| `lap-table` | every lap of the heat | `maxLaps`, `highlightBest` |
| `lap-ticker` | the latest laps | `items`, `onlyPersonalBests`, `direction` |
| `standings` | class standings | |
| `qualifying-board` | the qualifying board | |
| `results` | a heat's results | `raceId`, `showLaps`, `rows` |
| `bracket` | the bracket | `style`, `bracketId`, `slot`, `heading` |
| `up-next` | who flies next | `which` (`next` …), `showPhotos`, `showChannels`, `layout`, `showTitle` |
| `schedule` | the running order | |
| `countdown` | time to the next heat or a time | `to`, `mode`, `label`, `doneText` |
| `fastest-lap` | the fastest lap | `scope` (`event` …), `label`, `showPhoto` |
| `lap-callout` | a pop-up for fastest laps and PBs | `show`, `holdSeconds` |
| `position-change` | an overtake banner | `topOnly`, `holdSeconds` |
| `pilot-card` | one pilot | `position`, `seat` or `pilot` |
| `pilot-cameras`, `pilot-camera` | live pilot video | |
| `flight-paths` | the flight-path map | |
| `scene` | a built-in scene inside your screen | `key` (required) |
| `sponsors`, `logo`, `social` | the club's own | `mode`, `everySeconds` / `showName` |
| `text` | your words, with live tokens like `{next.name}` | `text` (required), `size`, `style`, `align`, `valign`, `weight`, `color` … |
| `image`, `video`, `qr-code` | a picture, a loop, a QR code | `url` (required) |
| `shape`, `time-of-day` | a box; the clock on the wall | |

The full list, every prop and its limits is what the app's screen designer offers (and its MCP tool
`list_view_widgets`). The validator checks the widget types and the grid; the app checks every prop on import —
loading the pack in developer mode is the real test.

## Pictures

At least one screenshot. Wireframes from the layout (in your plugin's folder):

```sh
python3 ../fpv-race-pits-plugins/scripts/make-preview.py views/race.frpview -o screenshots/race.png
```

A real screenshot from the designer's preview is much better.

## URL scenes and profiles

To offer scenes that live at an address — the app's own overlays with your settings, or your website's — use
`contributes.sceneSources` and `sceneProfiles` with the `scene-source` capability. Without an `entry` that's still
content only. See [scenes, screens and themes](../concepts/scenes-and-themes.md).

## Check and try

```sh
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone
```

Then **Settings → Plugins → Developer mode → Load a folder**, turn it on, and open **Broadcast → Custom views**.
