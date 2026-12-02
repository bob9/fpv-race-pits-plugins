# The tools

Everything in `scripts/` is Python 3.9+ with no packages to install, so anyone — and any AI agent — can run it.
`make help` lists the shortcuts.

Your plugin lives in its own folder, next to your clone of this repository (`new-plugin.py` puts it there). The
examples below run from this clone, with the plugin in `../my-plugin/`. From the plugin's own folder it's the same
with the other path: `python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone`.

## validate.py — the check

```sh
python3 scripts/validate.py ../my-plugin --standalone                                # one plugin (or several folders)
python3 scripts/validate.py ../my-plugin --standalone --smoke --run-tests --package  # all of it
python3 scripts/validate.py                                    # every template, and every plugin sources.py fetched
python3 scripts/validate.py --base origin/main --run-tests --smoke --package --json out/report.json --markdown out/preview.md   # CI
```

It checks, in order:

1. **plugin.json**: valid JSON, ≤ 256 KB, the [schema](../plugin.schema.json), no unknown fields ("did you mean
   `screenshots`?"), and the app's own rules (ids, semver, topics, settings schema, panels, pages, tools pointing at
   actions, scene profiles pointing at sources, `network` ⇄ `networkHosts`, protocol 1.2 fields).
2. **The registry's rules**: `type`, 1–3 known `categories`, `description` 20–300 characters, `name` ≤ 40,
   `author`, `license` (and a `LICENSE` file when not MIT), a README, screenshots that exist and are real pictures
   (required for content plugins), the folder named after the id (not with `--standalone`), reserved ids, ids not
   in `removed.json` or used twice.
3. **Every file**: ≤ 8 MB each and 16 MB together; no programs or archives unless listed in `bundledBinaries`; no
   fake pictures; no secrets (keys, tokens, webhook addresses); no scripts in SVG; for content plugins, no code at
   all. Go plugins must not commit `bin/`.
4. **Content**: every skin (`.json` or unpacked `.frpskin`) token by token, and every screen (`.frpview`): format,
   size, background, widget types, the grid.
5. **The type fits**: what each type needs ([types](../concepts/plugin-types.md)); content-only rules.
6. **Review notes** (not errors): what it asks for, websites its code mentions that aren't in `networkHosts`, and
   code that starts programs, opens its own network connections, writes files or runs code from text.
7. **Against the registry**, for a release `sources.py` fetched: its id isn't another repository's, its
   **version** isn't lower than the listed one, a listed version's release hasn't changed, and a note when it asks
   for more than the listed version. With `--base`: a warning if a pull request includes `registry.json` or
   `packages/`.
8. With `--run-tests`: its tests (`node --test` on `test/*.test.mjs`, `python3 -m unittest discover -s tests`,
   `go test ./...`). With `--smoke`: a run in the stand-in app (below). With `--package`: its package, within 16 MB
   (`--all-platforms` builds Go plugins for every platform).

| Option | |
| --- | --- |
| `--changed` | with `--base`: only plugin folders changed since then (everything when `scripts/`, `sdk/`, the schema, `categories.json`, `removed.json` or CODEOWNERS changed) |
| `--json FILE`, `--markdown FILE`, `--raw-base URL` | machine-readable results; the pull-request preview (screenshots from `URL`) |
| `--standalone` | a plugin in your own repository: skip the folder-name and CODEOWNERS rules (a folder outside this clone always is) |
| `--quiet` | problems only |

Exit status 1 when anything must be fixed.

## devhost.py — the stand-in app

```sh
python3 scripts/devhost.py ../x --race                          # a pretend heat: 4 pilots × 3 laps, results, confirmed
python3 scripts/devhost.py ../x --event race.result             # one sample event
python3 scripts/devhost.py ../x --event race.lap=@lap.json      # your own
python3 scripts/devhost.py ../x --action snapshot --action clear='{"all": true}'
python3 scripts/devhost.py ../x --tool fastest_laps='{"limit": 3}'
python3 scripts/devhost.py ../x --webhook checkin='{"pilot": "Zippy"}'
python3 scripts/devhost.py ../x --timer 5                       # timers: connect, detect 5 s, stop
python3 scripts/devhost.py ../x --speak "Pilots, arm your quads" # voices
python3 scripts/devhost.py ../x --check                         # the smoke test CI runs
```

It starts the plugin exactly as the app does (its `entry.run` for this computer, an allow-listed environment, a
temporary data folder — `--data-dir` keeps one), speaks protocol 1.2, and enforces what the app enforces:
permissions, `networkHosts`, declared feeds and publish topics; capabilities reported in `initialize` must be in
plugin.json. It answers `store.*` with sample data, keeps `kv.*` in memory, and refuses `net.fetch` unless you pass
`--allow-network` (then it really fetches — still only from `networkHosts`). REST calls with the plugin's own token
need the real app. `--settings '{"k": 1}'` (or `@file.json`) sets settings; `--quiet` prints only what actions and
tools answer. Go plugins are built into a temporary folder first.

`--check` (the smoke test): start, initialize, ping, play the heat (only the topics it listens to), ping again (it
kept up), call each `readOnly` AI tool with sample parameters, run a timer or voice briefly, shut down. It fails on
anything printed to stdout, a crash, a refused call, a capability that wasn't declared, or a slow shutdown.

## new-plugin.py — start from a template

```sh
python3 scripts/new-plugin.py --list
python3 scripts/new-plugin.py --type overlay --id com.yourclub.lap-board --name "Lap board" \
  --author "Your club" --github your-github-name [--description "…"] [--folder ../…] [--no-git]
```

Makes the plugin as its own repository: copies `templates/<type>/` to `../<last part of the id>/` (next to this
clone; `--folder` for elsewhere), sets the id, name, author and description, copies the current SDK, names a
theme's skin after the plugin, adds a `LICENSE` (MIT, with the author's name) and `.github/workflows/check.yml` (the
registry's check on every push), and runs `git init` (`--no-git` to skip). `--github` only fills in the next steps
it prints: edit plugin.json and the README, run it, check it, put it on GitHub as a public repository with a release
tagged `v<version>`, and open a pull request that adds it to `plugins.json`.

## sources.py — fetch the listed plugins

```sh
python3 scripts/sources.py                          # every plugin in plugins.json, at its latest release
python3 scripts/sources.py --only you/lap-board     # one (or a few) repositories
python3 scripts/sources.py --local ..               # take each from ../<repo name>/ instead of GitHub (testing)
python3 scripts/sources.py --changed origin/main --strict   # CI on a pull request: only what it adds or changes
python3 scripts/sources.py --sort                   # put plugins.json in A–Z order
```

Fills `plugins/` (a scratch folder git ignores) with each listed plugin, so `validate.py` and `build-registry.py`
can read them. Each repository is taken at its latest release (the newest pre-release if it has no other, or the
`version` its line pins), at that release's commit; `plugins/.sources.json` records the repository, tag and commit
of each. A plugin isn't fetched when its repository isn't public or isn't written exactly as GitHub does, has no
release, has a release whose tag isn't `v` + plugin.json's version, or has an id another listed plugin already
uses. It exits 1 when the list isn't A–Z, names a repository twice or names one in `removed.json` — and, with
`--strict`, when any plugin couldn't be fetched. Set `GITHUB_TOKEN` for GitHub's higher rate limit.

## make-preview.py — a picture without a screenshot

```sh
python3 scripts/make-preview.py ../x/skins/x.json -o ../x/screenshots/preview.png     # a skin: a mock race screen
python3 scripts/make-preview.py ../x/views/race.frpview -o ../x/screenshots/race.png  # a screen: a wireframe
```

## For maintainers and CI

| Script | |
| --- | --- |
| `build-registry.py` | builds `packages/` and `registry.json` (and the README's table) from what `sources.py` fetched into `plugins/`. `--report FILE` (`validate.py --json` results): a plugin whose release failed keeps its listed version. `--held FILE`: the releases that weren't published, and why. `--check` reports what would change. |
| `sign-packages.py` | signs every package for every platform with `PLUGIN_SIGNING_KEY` (minisign); does nothing without a key or when the key isn't in `sdk/keys/plugins.pub` |
| `build-docs.py` | writes `llms-full.txt` from `llms.txt` and checks every relative link in the docs; `--check` for CI |
| `test_tools.py` | the tools' own tests: `python3 -m unittest discover -s scripts -p "test_*.py"` |

## action.yml — the same check in your own repository

`new-plugin.py` adds this as `.github/workflows/check.yml`:

```yaml
- uses: actions/checkout@v4
- uses: actions/setup-node@v4
  with: { node-version: "20" }
- uses: bob9/fpv-race-pits-plugins@main
  with:
    path: .            # the folder with plugin.json
```

## Makefile

| Target | Runs |
| --- | --- |
| `make validate` | `validate.py` on every template and fetched plugin (`P=../x` for one) |
| `make check` | everything CI runs: validation with tests, smoke runs and packages; the tools' tests; the Go SDK's tests; the docs check |
| `make new TYPE=overlay ID=com.yourclub.x NAME="X" GITHUB=you` | `new-plugin.py` |
| `make run P=../x` | `devhost.py --race` |
| `make registry`, `make docs` | `build-registry.py`, `build-docs.py` |
| `make sync-sdk` | copy `sdk/` into every template (and say which plugins carry an older copy) |
