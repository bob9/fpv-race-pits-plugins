# For maintainers

What the registry needs from its maintainers, once and then now and again.

## One-time setup

### 1. The plugin signing key

Until a key is set up, packages are published unsigned: the app installs them as **Not checked**, and nothing
auto-installs or auto-updates.

Make a key just for CI (separate from the app's release key, and from any key used to sign first-party plugins by
hand, so each can be revoked alone):

```sh
minisign -G -W -p plugins-ci.pub -s plugins-ci.key -c "fpv-race-pits plugins (CI)"
```

`-W` makes it without a password; to use one, drop `-W` and also set `PLUGIN_SIGNING_PASSWORD`.

- Add the **second line** of `plugins-ci.pub` to [`sdk/keys/plugins.pub`](../sdk/keys/plugins.pub) **and** to the
  app's built-in list (`internal/plugin/keys/plugins.pub`), and ship an app with it. `sign-packages.py` refuses to
  sign with a key that isn't in `sdk/keys/plugins.pub`: an app would reject the signatures, and an entry with a
  signature the app rejects can't be installed at all.
- In GitHub: **Settings → Environments → New environment** `registry` (publish.yml runs in it); restrict it to the
  `main` branch; add the secret **`PLUGIN_SIGNING_KEY`** = the whole contents of `plugins-ci.key`. (A repository
  secret works too; the environment keeps it to `main`.)
- Keep `plugins-ci.key` offline (a password manager), then delete the local copy.

The next publish signs every package for every platform; `registry.json` then lists `signed`, `signedBy` and
`artifacts`.

### 2. Let the publish job push to main

`publish.yml` commits `registry.json`, `packages/`, the README table and `llms-full.txt` to `main` as
`github-actions[bot]`, and opens, updates and closes the **Plugin releases waiting** issue. In **Settings → Actions → General → Workflow permissions**, allow read and write. If `main`
is protected so only pull requests may change it, either let GitHub Actions bypass the rule, or make a fine-grained
token that may push to this repository and add it as the secret **`REGISTRY_PUSH_TOKEN`**.

### 3. Branch protection (recommended)

On `main`: require pull requests, require the **Check** workflow's two jobs (`Plugins`, `SDKs, tools and docs`),
and **require review from Code Owners**. CODEOWNERS keeps `plugins.json`, `.github/`, `scripts/` and `sdk/` with
the maintainers. Plugins have no lines there: their authors own their own repositories.

### 4. GitHub Pages (optional)

**Settings → Pages → Deploy from a branch → `main`, `/docs`**. The docs become a website, and
[`docs/browse/`](browse/index.html) a searchable list of every plugin (it reads `registry.json` from `main`).

### 5. Labels for the issue forms

`idea`, `plugin problem`, `report`, `category` (GitHub creates labels the forms name if they're missing only when a
maintainer applies them; create them once).

## How publishing works

Every plugin lives in its own public repository; [`plugins.json`](../plugins.json) lists them. The **Publish**
workflow runs when a push to `main` changes `plugins.json`, `categories.json`, `removed.json`, the tools or the
schema, every two hours, and when you run it by hand (**Actions → Publish → Run workflow**). Each time, it:

1. fetches every listed repository's latest release (`scripts/sources.py`; the newest pre-release if there's no
   other), at the release's commit;
2. checks each one (`validate.py`, with tests, a smoke run and the package);
3. builds every package itself from that source (Go: for every platform), signs it, and writes `registry.json`,
   the README table and `llms-full.txt` (`build-registry.py --report out/report.json --held out/held.md`);
4. commits them to `main`, and updates the **Plugin releases waiting** issue.

A release that fails the checks, can't be fetched, has a lower version, changed after it was listed, or asks for
more than the listed version (until you approve it) isn't published: clubs keep the listed version, and the issue
says why. So a new plugin gets a person's review once, when it's added; its later releases reach clubs within about
two hours with the checks alone, unless they ask for more.

## Reviewing a plugin that's being added

The pull request adds one line to `plugins.json`. The check fetches only that repository's latest release.

1. Read the bot's preview comment: errors must be fixed; review notes need an answer.
2. Open the repository: it's the author's own, and its release tagged `v<version>` (the version in the preview) is
   what clubs will get.
3. Read all the code at that release, with the [review checklist](review-checklist.md).
4. For a theme or scene pack, load it in the app if the screenshots don't settle it.
5. Merge (squash is fine). Watch the **Publish** run; check `registry.json` lists it, signed.

The author fixed something after you read it? They publish a new release; run the check again (**Re-run all
jobs** on the pull request) and read what changed.

## Approving a release that asks for more

A release that asks for permissions, API scopes or websites (`networkHosts`) the listed version didn't waits, and
the **Plugin releases waiting** issue lists it. The issue updates itself every two hours and closes when nothing is
waiting; it also lists releases that failed the checks or couldn't be fetched (those wait for the author).

1. Compare the listed release with the new one on GitHub (`https://github.com/<owner>/<repo>/compare/<old tag>...<new tag>`),
   and read why it needs more.
2. To publish it, set `"approved": "<version>"` on its line in `plugins.json`, in a pull request (often the
   author's):

   ```json
   { "repo": "you/lap-board", "approved": "1.1.0" }
   ```

3. Merge it. Publish runs (`plugins.json` changed) and lists the release. Each club still approves the new
   permissions before it runs.

## Now and again

- **A harmful plugin**: in one pull request, take its line out of `plugins.json` and add `{"id", "repo", "reason"}`
  to `removed.json`. Its id and repository are retired; apps warn clubs that have it.
- **Keep a plugin at its listed version**: set `"version": "<that version>"` on its line; the registry takes that
  release instead of the latest (it can't go back to an older one).
- **The first-party plugins** (`dev.fpvracepits.*`) live in their own repositories too
  (`bob9/fpv-race-pits-plugin-carbon-theme`, `-finals-screens`, `-lap-ticker`, `-race-log`, `-race-stats`): update
  them with a release, like any author.
- **A new category**: add it to `categories.json` (the `new-category` issue form asks for one).
- **The app speaks a newer protocol**: copy the SDKs and `PROTOCOL.md` over from the app (below), run
  `python3 scripts/sources.py` and `make check`, then `make sync-sdk` to refresh the templates.
- **Content plugins need a newer app**: when the first app that installs themes and scene packs without code ships,
  set `CONTENT_MIN_APP` in `scripts/build-registry.py` to its version, so older apps don't offer them.
- **Rotate the signing key**: add the new public key (here and in the app), ship the app, swap the secret,
  re-sign (`python3 scripts/sources.py`, then `python3 scripts/sign-packages.py --force` with the new key, then
  `build-registry.py`), and later remove the old public key.

## Keeping in step with the app

The app's repository is the source of truth for the SDKs, `PROTOCOL.md` and the base of `plugin.schema.json`. Its
`scripts/export-plugin-sdk.sh` copies them here. This repository's `docs/plugin.schema.json` is a superset (the
registry's listing fields and per-type rules) — copy it back to the app when it changes, and the type list in
`scripts/frplib.py` must match the app's `PluginTypes`. The export script must not overwrite `docs/README.md` (it's
this repository's docs home now).
