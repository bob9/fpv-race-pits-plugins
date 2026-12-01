# Finals screens

Three stream screens for finals night, for OBS and the big screen. It is also the example of a **scene pack**:
content only, no code.

| Screen | When | Looks like |
| --- | --- | --- |
| **Finals: race** | while a final races — see-through, over the pilot cameras | ![race](screenshots/finals-race.png) |
| **Finals: bracket** | between heats: the bracket, who's next, the countdown | ![bracket](screenshots/finals-bracket.png) |
| **Podium** | after the last final | ![podium](screenshots/podium.png) |

(The pictures are wireframes of each screen's layout; the screens themselves wear your club's skin, logo and
sponsors.)

## What it adds

- **3 custom screens** in **Broadcast → Custom views**. Put one in place of a built-in scene for a moment (Race,
  Results, Podium …) with **Use this screen** (in the designer, under **On air**), or copy its OBS address.

## Permissions

None. A scene pack runs no code.

## How it's made

Three `.frpview` files in [`views/`](views/), made in the screen designer and exported (**Share file**). See [the scene guide](../../docs/guides/scene.md).

## Changes

See [CHANGELOG.md](CHANGELOG.md).
