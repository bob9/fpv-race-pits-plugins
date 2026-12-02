# Contributing

Thank you for adding to fpv-race-pits. There are three ways to help.

## Add or update a plugin

The whole flow, like RotorHazard's community plugins: your plugin in its own public GitHub repository → a release
tagged `v<version>` → a pull request here that adds one line to `plugins.json` → the bot checks the release and
previews it → a maintainer reviews → merged → it's in every app's **Browse plugins**.

1. Start from a template: `python3 scripts/new-plugin.py --type <type> --id <your.reverse.dns.id> --name "<Name>" --github <you>`.
   It makes `../<name>/`, next to this checkout, as its own git repository.
2. Build it, run it (from its folder: `python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race`), and check it:
   `python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --run-tests --package`.
3. Put it on GitHub as a public repository, and publish a release tagged `v` + its version (`v1.0.0`).
4. Open a pull request here that adds `"you/your-repo"` to `plugins.json` (A–Z), and fill in the template. One
   plugin per pull request.

Updating? Raise `version`, add a `CHANGELOG.md` section, publish a release: the registry picks it up within about
two hours, no pull request needed. Step by step: [docs/publishing.md](docs/publishing.md). What reviewers look for:
[docs/review-checklist.md](docs/review-checklist.md).

### The rules

- One plugin per repository, public; `plugin.json` at its top (or name its folder with `path` in `plugins.json`).
- An id you own (`com.yourclub.…`, `io.github.yourname.…`). It never changes.
- The fewest permissions that work; every website listed in `networkHosts`, reached through `p.fetch`.
- No secrets in the repository: keys and webhook addresses are settings with `"format": "password"`.
- Source in the open, free for every club, does what its description says — nothing else.
- A README that says what it does, its settings, and why it needs each permission.
- A licence: `license` in plugin.json, and its text in `LICENSE` (`new-plugin.py` adds MIT with your name).

## Improve the docs, templates or tools

Pull requests to `docs/`, `templates/`, `scripts/` and `sdk/` are welcome. Run `python3 scripts/sources.py` (it
fetches the listed plugins into `plugins/`, which git ignores) and then `make check` first: together they run
everything CI does. Changes to `scripts/`, `.github/`, `sdk/` and the schema are reviewed by the maintainers.
The SDKs and `docs/PROTOCOL.md` come from the app's repository: propose protocol changes in an issue.

## Ideas and problems

Use the [issue forms](https://github.com/bob9/fpv-race-pits-plugins/issues/new/choose): a plugin idea (someone — or
someone's AI agent — may build it), a problem with a plugin (or open an issue in the plugin's own repository), a
new category, or a report about a harmful plugin.
Security holes: see [SECURITY.md](SECURITY.md).

Building with an AI agent? Point it at [AGENTS.md](AGENTS.md), and say so in the pull request.
