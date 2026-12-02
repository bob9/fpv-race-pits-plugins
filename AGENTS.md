# AGENTS.md — building fpv-race-pits plugins

You are in the public plugin registry for fpv-race-pits, an FPV drone race-day app. A **plugin** is its own public
GitHub repository with a `plugin.json` at the top. This repository holds the tools, templates, SDKs and docs, and the
list of plugins (`plugins.json`); listed plugins appear in every app's **Settings → Plugins → Browse plugins**.
This file is for AI agents (Claude, ChatGPT/Codex, Gemini, Copilot, Cursor …). Follow it step by step.

## The loop

1. **Pick the type** from what the user wants ([docs/concepts/plugin-types.md](docs/concepts/plugin-types.md)):

   | The user wants… | type | template language |
   | --- | --- | --- |
   | a new look (colours, fonts, backgrounds) | `theme` | none (a skin JSON) |
   | stream / big-screen screens | `scene` | none (.frpview JSON) |
   | something live on screen: a panel, page, data feed | `overlay` | Node.js |
   | to connect a website, chat or platform | `integration` | Node.js |
   | lap-timing hardware | `timer` | Python |
   | a caller voice (text to speech) | `voice` | Python |
   | AI agents to ask or do something | `ai-tool` | Node.js |
   | something to happen by itself on laps/results/webhooks | `automation` | Python |
   | anything else | `other` | Node.js |

2. **Scaffold** — never write a plugin from nothing:

   ```sh
   python3 scripts/new-plugin.py --type <type> --id <reverse.dns.id> --name "<Name ≤ 40 chars>" \
     --author "<author>" --github <their-github-login> --description "<20–300 chars: what it does for a club>"
   ```

   - The id is lowercase reverse-DNS of something the user owns: `com.<club>.<thing>` or
     `io.github.<github-login>.<thing>`. Never `dev.fpvracepits.*`, `com.fpvracepits.*` or `au.org.aufpv.*`.
   - It makes `../<last part of the id>/`, next to this checkout, as the plugin's own git repository: the template,
     the SDK, a `LICENSE` and `.github/workflows/check.yml` (the registry's check). `--folder` puts it elsewhere;
     `--no-git` skips `git init`. The commands below run from this checkout.

3. **Write it.** Read the template's files first, then the guide for the type (`docs/guides/<type>.md`).
   - Keep logic in pure functions (`lib.mjs`, a `.py` module) and test them (`test/*.test.mjs` with `node:test`,
     `tests/test_*.py` with `unittest`).
   - Event payloads: [docs/concepts/events.md](docs/concepts/events.md). Skip `race.lap` where `lap.isHoleshot`; act
     on `race.result` only when `confirmed`.
   - Every field of plugin.json: [docs/reference/manifest.md](docs/reference/manifest.md). Don't invent fields.
   - Update `README.md` (what it does, settings, a permissions-and-why table) and `CHANGELOG.md`.

4. **Run it without the app:**

   ```sh
   python3 scripts/devhost.py ../<name> --race                     # a simulated heat
   python3 scripts/devhost.py ../<name> --action <action>          # press a button
   python3 scripts/devhost.py ../<name> --tool <tool>='{"k": 1}'   # call an AI tool
   ```

   Read every `✗` line: refused calls, stdout pollution, crashes.

5. **Validate until clean** — this is the same check the registry runs on every release:

   ```sh
   python3 scripts/validate.py ../<name> --standalone --smoke --run-tests --package
   ```

   Fix every `error:`. Fix `warning:` lines when you can (a screenshot: `python3 scripts/make-preview.py` for themes
   and screens). Answer every `review:` line in the pull request.

6. **Commit, release and list it** (only when the user asks; each step needs their GitHub account):
   - Commit the plugin in its own repository (`../<name>/`). Push it to a **public** GitHub repository, and
     publish a release tagged `v` + plugin.json's `version` (`gh release create v1.0.0`).
   - Then a pull request here that adds one line, `"<owner>/<repo>"` exactly as GitHub writes it, to
     `plugins.json` in A–Z order (`python3 scripts/sources.py --sort`). Commit nothing else in this checkout:
     never `registry.json`, `packages/`, `llms-full.txt` or `plugins/` (built or fetched by CI). Fill in
     `.github/PULL_REQUEST_TEMPLATE.md`, and say an AI agent helped.

## Rules

- **Fewest permissions.** No `network` unless it must reach a website; then list each host in `networkHosts` and
  use `p.fetch` (never `fetch`, `http`, `requests`, sockets).
- **No secrets in files.** API keys and webhook addresses are settings with `"format": "password"`, entered by each
  club. The validator refuses anything that looks like a key.
- **No dependencies to install.** Node and Python standard library plus the SDK file; Go with the SDK module
  (`go get github.com/bob9/fpv-race-pits-plugins/sdk/go@main`; commit `go.mod` and `go.sum`). Never commit
  `node_modules/`, `bin/` or compiled files.
- **stdout is the protocol.** Log with `p.log(level, message)`; `console.log`/`print` are redirected by the SDKs.
- **Content plugins run no code**: a theme or scene pack holds only plugin.json, skins (`.json`/`.frpskin`),
  screens (`.frpview`), pictures, README, CHANGELOG, LICENSE — no scripts, HTML or SVG.
- **Updating a plugin**: raise `version` (semver), add a CHANGELOG section, and publish a release tagged
  `v<version>`: the registry takes it within about two hours, no pull request here. A version that asks for more
  permissions, API scopes or websites waits for a maintainer (`"approved"` in `plugins.json`). Never change an
  `id`.
- **AI tools**: `description` says what it returns, what to pass and when to use it; `readOnly: true` + `scope:
  "read"` for tools that only read; `consent: true` for anything public or hard to undo.

## Testing in the real app (if the user has fpv-race-pits and an MCP connection)

With **Developer mode** on (only the race director can turn it on): `scaffold_plugin` → edit the files →
`reload_plugin` → `plugin_logs` → `run_plugin_action` / `configure_plugin`. You can't install plugins, grant
permissions or enable developer mode yourself — ask the user. Details: [docs/testing.md](docs/testing.md).

## Where things are

| | |
| --- | --- |
| [docs/README.md](docs/README.md) | the docs map |
| [llms.txt](llms.txt), [llms-full.txt](llms-full.txt) | the docs index, and every doc in one file |
| [docs/plugin.schema.json](docs/plugin.schema.json) | the manifest's JSON Schema |
| [docs/PROTOCOL.md](docs/PROTOCOL.md) | the JSON-RPC protocol |
| `templates/<type>/` | a valid starting point per type |
| `plugins.json` | the listed plugins, one GitHub repository each. Real ones to learn from: `bob9/fpv-race-pits-plugin-lap-ticker` (panel), `-race-log` (Python automation), `-race-stats` (AI tools), `-carbon-theme`, `-finals-screens` |
| `plugins/` | not committed: `python3 scripts/sources.py` fetches every listed plugin's latest release here (`--only <owner>/<repo>` for one) |
| `sdk/js`, `sdk/python`, `sdk/go` | the SDKs (copy, don't edit, in a plugin) |
| `scripts/` | `new-plugin.py`, `devhost.py`, `validate.py`, `make-preview.py`, `sources.py` (and CI's build, sign and docs tools) |

Working on the registry itself (tools, workflows, schema)? Run `python3 scripts/sources.py`, then `make check`
before committing: validation with tests and smoke runs, `python3 -m unittest discover -s scripts -p "test_*.py"`, the Go SDK's tests,
and `python3 scripts/build-docs.py --check`.
