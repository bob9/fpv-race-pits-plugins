# Contributing a plugin

- One folder per plugin under `plugins/`, with its `plugin.json` at the top of the folder.
- Ask for the fewest permissions you can; list every website you call under `network`.
- No secrets in the folder: put API keys in the plugin's settings (`"writeOnly": true`), entered by each club.
- Run `python3 scripts/build-registry.py` and commit `registry.json` and `packages/` with your change.
- Describe what the plugin does, which permissions it needs and why, in the pull request.

See [the plugin guide](docs/README.md).
