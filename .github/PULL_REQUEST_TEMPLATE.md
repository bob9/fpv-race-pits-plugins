<!-- Thanks for adding to fpv-race-pits! To list a plugin, this pull request adds one line to plugins.json:
     "owner/repo", your plugin's public GitHub repository, in A–Z order. A bot fetches its latest release, checks it,
     and comments with how it will look in the app. Fill in what applies; delete the rest. Guide: docs/publishing.md -->

## What this pull request does

- [ ] Adds a plugin to `plugins.json`: `owner/repo` (one plugin per pull request)
- [ ] Changes a plugin's line in `plugins.json` (`approved` for a release that asks for more, `path`, `version`):
- [ ] Takes a plugin out (its line in `plugins.json`, and an entry in `removed.json`)
- [ ] Something else (docs, a template, a category, the tools):

**The plugin in one sentence** (what it does for a club):

**Type:** theme · scene · overlay · integration · timer · voice · ai-tool · automation · other

**Release:** <!-- the tag, e.g. v1.0.0 — it must match "version" in plugin.json -->

## What it asks for, and why

<!-- One line per permission, website (networkHosts) and API scope. "None" is a fine answer. For an "approved"
     line: what the new version asks for that the listed one didn't, and why. -->

| Permission / website / scope | Why it needs it |
| --- | --- |
|  |  |

## How I tested it

- [ ] `python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --run-tests` passes (in the plugin's folder)
- [ ] I ran it in fpv-race-pits (Settings → Plugins → Developer mode → Load a folder) — app version:
- [ ] Its own tests: <!-- test/ or tests/, or "none" -->

## The rules (docs/review-checklist.md)

- [ ] It's my own work, or I have the right to publish it under its licence (`license` in plugin.json).
- [ ] The repository is public, and the release's tag is `v` + the version in plugin.json.
- [ ] No secrets in the repository: keys and webhook addresses are settings with `"format": "password"`.
- [ ] It asks for the fewest permissions that work, and only reaches the websites in `networkHosts`.
- [ ] It's free for every club to use, and does what its description says — nothing else.

<!-- Built with an AI agent? Great — say which, so reviewers know. -->
