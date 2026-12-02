# Review checklist

What a maintainer checks before a plugin is listed, and before approving a release that asks for more. Authors:
check it yourself first — the bot's preview comment covers the first section for you.

## The bot already checked

- [ ] `sources.py` fetched it: a public repository, written as GitHub does, with a release tagged `v` + its version.
- [ ] `validate.py` passes: schema, rules, files, content, type, tests, smoke run, package.
- [ ] An update: version not lower than the listed one, id unchanged.

## What it is

- [ ] The name, description and screenshots say truthfully what it does; the type and categories fit.
- [ ] The README explains setup, every setting, and why it needs each permission.
- [ ] It isn't a copy of a plugin already in the registry (improve that one instead); the id and the repository are
      the author's.
- [ ] The licence is fine for clubs; anything bundled (fonts, pictures, code) may be redistributed.

## What it may do

- [ ] Every permission, website and API scope is needed for what it says it does. Question each one.
- [ ] `networkHosts` are the services it names — no catch-alls (`*.com`), no addresses on the club's network unless
      that's the point (a timer on the LAN).
- [ ] Tools that change things have the right `scope`, and `consent: true` when they're public or hard to undo.
- [ ] A new version that asks for more: it's in the **Plugin releases waiting** issue; the reason is in the pull
      request that approves it (`"approved"` in `plugins.json`). Compare it with the listed release.

## The code (read all of it, at the release)

- [ ] It uses `p.fetch` for the network, not its own HTTP client or sockets (the preview's notes list these).
- [ ] It doesn't start other programs, run code made from text, or read files outside its folder and data folder —
      or there's a good reason, explained.
- [ ] No secrets, tokens, tracking, analytics, ads, crypto-mining, or data sent anywhere not described.
- [ ] Nothing minified, obfuscated or downloaded at run time to be executed.
- [ ] Compiled files (`bundledBinaries`): the source is linked and plausible; ideally the registry builds it instead.
- [ ] It's careful with the race: handlers return quickly, no flooding notifications or logs every lap, errors are
      caught and logged, it copes with being offline.
- [ ] Sandboxed pages: no external scripts or fonts (they won't load anyway), `event.source === parent` checked.

## Content plugins

- [ ] The skin or screens look like the screenshots (load it in the app if in doubt).
- [ ] No club names, logos or sponsors baked into a theme; no other club's branding without permission.
- [ ] Pictures and fonts in it may be redistributed.

## After merge

- [ ] The publish run went green; `registry.json` lists the new version, signed.
- [ ] Spot-check it in an app: Browse plugins → install → it works.
