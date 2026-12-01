# Contributing

Thank you for adding to fpv-race-pits. There are three ways to help.

## Add or update a plugin

The whole flow, like RotorHazard's community plugins: fork → your plugin in `plugins/<name>/` → pull request → the
bot checks it and previews it → a maintainer reviews → merged → it's in every app's **Browse plugins**.

1. Start from a template: `python3 scripts/new-plugin.py --type <type> --id <your.reverse.dns.id> --name "<Name>" --github <you>`.
2. Build it, run it (`python3 scripts/devhost.py plugins/<name> --race`), and check it:
   `python3 scripts/validate.py plugins/<name> --smoke --run-tests --package`.
3. Commit only your plugin's folder (and your `.github/CODEOWNERS` line) — not `registry.json` or `packages/`.
4. Open a pull request and fill in the template.

Updating? Raise `version`, add a `CHANGELOG.md` section, open a pull request. Step by step:
[docs/publishing.md](docs/publishing.md). What reviewers look for: [docs/review-checklist.md](docs/review-checklist.md).

### The rules

- One plugin per folder; `plugin.json` at its top; the folder named after the last part of the id.
- An id you own (`com.yourclub.…`, `io.github.yourname.…`). It never changes.
- The fewest permissions that work; every website listed in `networkHosts`, reached through `p.fetch`.
- No secrets in the folder: keys and webhook addresses are settings with `"format": "password"`.
- Source in the open, free for every club, does what its description says — nothing else.
- A README that says what it does, its settings, and why it needs each permission.
- A licence (`license` in plugin.json; add a `LICENSE` file if it isn't MIT).

## Improve the docs, templates or tools

Pull requests to `docs/`, `templates/`, `scripts/` and `sdk/` are welcome. Run `make check` first (it runs
everything CI does). Changes to `scripts/`, `.github/`, `sdk/` and the schema are reviewed by the maintainers.
The SDKs and `docs/PROTOCOL.md` come from the app's repository: propose protocol changes in an issue.

## Ideas and problems

Use the [issue forms](https://github.com/bob9/fpv-race-pits-plugins/issues/new/choose): a plugin idea (someone — or
someone's AI agent — may build it), a problem with a plugin, a new category, or a report about a harmful plugin.
Security holes: see [SECURITY.md](SECURITY.md).

Building with an AI agent? Point it at [AGENTS.md](AGENTS.md), and say so in the pull request.
