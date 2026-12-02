# Make a theme

A theme gives every screen a new look — the operator app, the stream overlays, the big screen, pilot phones and the
club website — from one set of design tokens. It's **content only**: no code, no permissions. Example:
[`bob9/fpv-race-pits-plugin-carbon-theme`](https://github.com/bob9/fpv-race-pits-plugin-carbon-theme); template: [`templates/theme`](../../templates/theme).

## The folder

```
your-plugin/
  plugin.json             "type": "theme", "contents": {"skins": ["skins/<skin>.json"]}
  skins/<skin>.json       a skin document — or skins/<skin>.frpskin, exported from the app
  screenshots/preview.png required: what Browse plugins shows
  README.md  CHANGELOG.md
```

```json
{
  "id": "io.github.yourname.sunset",
  "name": "Sunset",
  "version": "1.0.0",
  "type": "theme",
  "description": "Warm sunset oranges on deep purple, for evening racing.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["branding"],
  "keywords": ["sunset", "orange", "purple", "dark"],
  "screenshots": ["screenshots/preview.png"],
  "contents": { "skins": ["skins/sunset.json"] }
}
```

A theme may carry up to 12 skins (a light and a dark one, say). Each becomes a skin in **Settings → Skins** when the
plugin is turned on; the club presses **Try it**, then **Apply**.

## Two ways to make the skin

1. **In the app** (easiest for pictures and fonts): **Settings → Skins → More → Duplicate & edit**, design it, then
   **More → Export (.frpskin)…** (untick stream screens unless you mean to ship them). Put the `.frpskin` in
   `skins/` and list it. The validator unpacks it and checks everything inside.
2. **By hand**: a `.json` skin document, below. Readable on GitHub, which reviewers like.

## The skin document

```json
{
  "format": "frpskin/1",
  "id": "sunset",
  "name": "Sunset",
  "author": "Your club",
  "version": "1.0.0",
  "description": "Warm sunset oranges on deep purple.",
  "tags": ["dark", "warm"],
  "look": {
    "mode": "dark",
    "colors": {
      "dark":  { "brand": "#FF7A1A", "accent": "#FFC23D", "bg": "#1A0F24", "surface": "#24162F", "text": "#FBF5FF", "muted": "#C2A9CF" },
      "light": { "brand": "#C2410C", "accent": "#9A3412", "bg": "#FFF7F0", "surface": "#FFFFFF", "text": "#2A1630", "muted": "#6B4F73" }
    },
    "fonts": { "display": "bebas", "body": "inter", "mono": "jetbrains" },
    "radius": 12, "density": "comfortable", "shadow": "glow", "motion": "normal", "panels": "glass",
    "headings": "upper", "background": "gradient", "overlayLook": "pro"
  },
  "surfaces": {
    "stream": { "background": "glow" },
    "website": { "mode": "auto" }
  }
}
```

`id` is 1–48 lowercase letters, digits and dashes (not `night-race` or `broadcast-tv`: those are built in).
Every token is optional: anything you leave out comes from the defaults (or from the skin named in `basedOn`).

### Tokens

| Token | Values |
| --- | --- |
| `mode` | `dark`, `light`, `auto` (follows the device) |
| `colors.dark`, `colors.light` | a palette per mode (below) |
| `fonts.display`, `fonts.body`, `fonts.mono` | `inter`, `barlow`, `jetbrains`, `archivo`, `bebas`, `space-grotesk`, `system`, or the `family` of one of the skin's own fonts |
| `textScale` | 0.85–1.3 |
| `headings` | `normal`, `upper` |
| `radius` | corner radius, 0–28 px |
| `density` | `comfortable`, `compact` |
| `spacing` | 0.8–1.3 |
| `panels` | `glass`, `solid`, `outline` |
| `shadow` | `soft`, `flat`, `deep`, `glow`, `hard` |
| `background` | `glow`, `plain`, `gradient`, `grid`, `carbon`, `stripes`, `scanlines`, or `asset:<file>` |
| `backgroundDim` | 0–0.95 (darkens a picture background) |
| `backgroundFit` | `cover`, `contain`, `tile` |
| `backgroundBlur` | 0–24 px |
| `backgrounds`, `backgroundRotate` | several `asset:` pictures, rotated every N minutes (0–60; big screen and stream) |
| `motion` | `normal`, `calm`, `snappy`, `off` |
| `overlayLook` | `pro` (TV graphics), `classic` |
| `overlayFrame` | `asset:<file>`: a frame drawn around overlays |
| `css` | extra CSS (sanitised: no imports, no other websites, no scripts) |

### Colours

Each `#RRGGBB`. Text that would be hard to read on its background is fixed by the app (contrast 4.5:1).

| Token | Colours |
| --- | --- |
| `bg` | the page |
| `surface`, `raised` | panels, and cards on panels |
| `border` | lines and outlines |
| `text`, `muted` | words, quieter words |
| `brand`, `onBrand` | your main colour, and text on it |
| `accent`, `onAccent` | highlights: buttons, the leader, the clock |
| `success`, `warning`, `danger`, `info` | states |
| `live` | "on air", racing now |
| `pb` | personal bests |
| `lanes` | eight colours, one per seat: `["#E0302B", "#D06A00", …]` |

### Surfaces

`surfaces.app`, `stream`, `bigscreen`, `phone` and `website` each take any of the tokens above, overriding `look`
on that surface only — a busier background on the stream, `auto` mode on the website.

### Pictures and fonts

Up to 24 files, 3 MB each and 8 MB together: pictures (png, jpg, webp, gif) and fonts (woff2, woff, ttf, otf; up to
6) — never SVG, HTML or programs. In a `.json` skin they go inline:

```json
"assets": { "grid.webp": "data:image/webp;base64,UklGR…" },
"fonts": [{ "family": "Club Sans", "asset": "clubsans.woff2", "weight": "100 900" }],
"look": { "background": "asset:grid.webp", "fonts": { "display": "Club Sans" } }
```

In a `.frpskin` they're files in `assets/`. Mind the licence of any font you ship.

## The picture

`screenshots/preview.png` is required. Draw one from the skin (in your plugin's folder):

```sh
python3 ../fpv-race-pits-plugins/scripts/make-preview.py skins/sunset.json -o screenshots/preview.png
```

or, better, take a screenshot in the app after **Try it** (16:9, 1 MB or less). More screenshots — the stream, a
phone — help people choose.

## Check and try

```sh
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone
```

Then **Settings → Plugins → Developer mode → Load a folder**, turn it on, and **Settings → Skins → Try it**.

## Don'ts

- No club names, logos or sponsors: each club's own are shown on top of your skin.
- No code, web pages or SVG in a theme folder — the registry refuses them.
- Don't reuse another theme's skin `id`: a club with both would see one replace the other.
