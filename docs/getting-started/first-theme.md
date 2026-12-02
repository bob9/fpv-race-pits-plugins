# Your first theme (no code)

Five minutes to a new look for the operator app, the stream, the big screen and pilot phones. A theme is
**content only**: a skin file, no code, so it needs no permissions and clubs can install it without a second thought.
You need Python 3.9+ (for the tools) and this repository cloned.

## 1. Start from the template

```sh
python3 scripts/new-plugin.py --type theme --id io.github.yourname.sunset --name "Sunset" \
  --author "Your club" --github yourname --description "Warm sunset oranges on deep purple, for evening racing."
```

You get `../sunset/`, next to this repository, as its own git repository:

```
sunset/
  plugin.json                   type "theme", contents.skins → the skin file
  skins/sunset.json             the skin: design tokens (colours, fonts, corners, background …)
  screenshots/preview.png       what Browse plugins shows
  README.md, CHANGELOG.md
  LICENSE                       MIT, with your name
  .github/workflows/check.yml   the registry's check, on every push to GitHub
```

The rest of this page runs in that folder: `cd ../sunset`.

## 2. Make it yours

Open `skins/sunset.json` and change the colours. The ones that matter most:

| Token | What it colours |
| --- | --- |
| `bg`, `surface`, `raised`, `border` | the page, panels, cards on panels, lines |
| `text`, `muted` | words, quieter words |
| `brand`, `accent` | your main colour, and the highlight (buttons, the leader) |
| `live`, `pb` | "on air" and personal bests |
| `lanes` | eight colours, one per pilot seat |

Each mode (`dark`, `light`) has its own palette; `"mode": "dark"` picks which one the skin starts in. Fonts
(`inter`, `barlow`, `bebas`, `archivo`, `space-grotesk`, `jetbrains`, `system`), corners (`radius`), `density`,
`shadow`, `background` and the rest are in [the theme guide](../guides/theme.md).

Easier still: design it in the app (**Settings → Skins → More → Duplicate & edit**), then **More → Export
(.frpskin)**, put the file in `skins/` and list it in `plugin.json` → `contents.skins` instead.

## 3. A picture

```sh
python3 ../fpv-race-pits-plugins/scripts/make-preview.py skins/sunset.json -o screenshots/preview.png
```

draws a mock race screen in your colours. A real screenshot is better: in the app, **Settings → Skins → Try it**,
then take a screenshot (16:9, 1 MB or less).

## 4. Check it

```sh
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone
```

It checks every token against what the app accepts, that colours are colours, that fonts exist, and that the
folder carries no code.

## 5. Try it in the app

**Settings → Plugins → Developer mode → Load a folder** → your `sunset` folder. Turn it on: the skin appears in
**Settings → Skins** (nothing changes until you press **Try it** or **Apply**). Turn the plugin off and the skin
goes again.

## 6. Publish

Commit, push it to a public GitHub repository, and publish a release tagged `v1.0.0`. Then open a pull request here
that adds `"yourname/sunset"` to `plugins.json` ([publishing](../publishing.md)). The bot comments with how it will
look in Browse plugins.
