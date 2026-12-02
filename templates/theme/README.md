# My theme

A theme for [fpv-race-pits](https://fpv-race-pits.com): a dark look with a warm accent for the operator app, the
stream and the big screen. (Replace this with what makes your theme special and which club or event it suits.)

![Preview](screenshots/preview.png)

## What it adds

- **1 skin**, "My theme", in **Settings → Skins**. Installing it never changes what's on screen: press **Try it**,
  then **Apply** when you like it.

## Permissions

None. A theme is content only: no code runs, it can't reach the internet, your files or your race data.

## Make it yours

- Colours, fonts and the rest live in [`skins/my-theme.json`](skins/my-theme.json) — every token is described in
  [the theme guide](https://github.com/bob9/fpv-race-pits-plugins/blob/main/docs/guides/theme.md).
- Easiest: design it in the app (**Settings → Skins → New skin**), then **More → Export (.frpskin)** and put the
  file in `skins/` instead (list it in `plugin.json` → `contents.skins`).
- Draw a new preview after changing colours (in this folder, with
  [the registry's tools](https://github.com/bob9/fpv-race-pits-plugins) cloned next to it):
  `python3 ../fpv-race-pits-plugins/scripts/make-preview.py skins/my-theme.json -o screenshots/preview.png` (a real
  screenshot from the app is even better).

## Changes

See [CHANGELOG.md](CHANGELOG.md).
