# My scene pack

Stream screens for [fpv-race-pits](https://fpv-race-pits.com) (replace this with what your pack is for):

| Screen | When | Looks like |
| --- | --- | --- |
| **Race: leaderboard over video** | while a heat races (see-through, for OBS over the video) | ![race](screenshots/race.png) |
| **Up next** | between heats | ![up next](screenshots/up-next.png) |

## What it adds

- **2 custom screens** in **Broadcast → Custom views**. Put one on air for a moment (Starting soon, Up next, Race,
  Results …) with **Use this screen** (in the designer, under **On air**), or copy its OBS address. They wear whichever skin the club uses, with the
  club's own logo and sponsors.

## Permissions

None. A scene pack is content only: no code runs.

## Make it yours

- Design screens in the app's screen designer, then **Share file** (in **Broadcast → Custom views**) and put the files in `views/`
  (list them in `plugin.json` → `contents.views`).
- Draw stand-in pictures with `python3 scripts/make-preview.py templates/scene/views/race.frpview -o templates/scene/screenshots/race.png`,
  or better, take screenshots from the designer's preview.
- The widgets and their settings are in [the scene guide](https://github.com/bob9/fpv-race-pits-plugins/blob/main/docs/guides/scene.md).

## Changes

See [CHANGELOG.md](CHANGELOG.md).
