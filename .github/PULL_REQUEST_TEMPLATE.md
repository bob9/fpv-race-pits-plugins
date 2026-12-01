<!-- Thanks for adding to fpv-race-pits! A bot checks this pull request and comments with how your plugin will look
     in the app. Fill in what applies; delete the rest. Guide: docs/publishing.md -->

## What this pull request does

- [ ] Adds a new plugin: `plugins/<folder>/`
- [ ] Updates my plugin: `plugins/<folder>/` (version raised, CHANGELOG.md updated)
- [ ] Something else (docs, a template, a category, the tools):

**The plugin in one sentence** (what it does for a club):

**Type:** theme · scene · overlay · integration · timer · voice · ai-tool · automation · other

## What it asks for, and why

<!-- One line per permission, website (networkHosts) and API scope. "None" is a fine answer. -->

| Permission / website / scope | Why it needs it |
| --- | --- |
|  |  |

## How I tested it

- [ ] `python3 scripts/validate.py plugins/<folder> --smoke --run-tests` passes
- [ ] I ran it in fpv-race-pits (Settings → Plugins → Developer mode → Load a folder) — app version:
- [ ] Its own tests: <!-- test/ or tests/, or "none" -->

## The rules (docs/review-checklist.md)

- [ ] It's my own work, or I have the right to publish it under its licence (`license` in plugin.json).
- [ ] No secrets in the folder: keys and webhook addresses are settings with `"format": "password"`.
- [ ] It asks for the fewest permissions that work, and only reaches the websites in `networkHosts`.
- [ ] It's free for every club to use, and does what its description says — nothing else.
- [ ] I'm in `.github/CODEOWNERS` for my plugin's folder.

<!-- Built with an AI agent? Great — say which, so reviewers know. -->
