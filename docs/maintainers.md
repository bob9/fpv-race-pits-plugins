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
`github-actions[bot]`. In **Settings → Actions → General → Workflow permissions**, allow read and write. If `main`
is protected so only pull requests may change it, either let GitHub Actions bypass the rule, or make a fine-grained
token that may push to this repository and add it as the secret **`REGISTRY_PUSH_TOKEN`**.

### 3. Branch protection (recommended)

On `main`: require pull requests, require the **Check** workflow's two jobs (`Plugins`, `SDKs, tools and docs`),
and **require review from Code Owners**. CODEOWNERS then gives each plugin's authors a say over their plugin and
keeps `.github/`, `scripts/` and `sdk/` with the maintainers.

### 4. GitHub Pages (optional)

**Settings → Pages → Deploy from a branch → `main`, `/docs`**. The docs become a website, and
[`docs/browse/`](browse/index.html) a searchable list of every plugin (it reads `registry.json` from `main`).

### 5. Labels for the issue forms

`idea`, `plugin problem`, `report`, `category` (GitHub creates labels the forms name if they're missing only when a
maintainer applies them; create them once).

## Reviewing

1. Read the bot's preview comment: errors must be fixed; review notes need an answer.
2. Read all the code, with the [review checklist](review-checklist.md).
3. For a theme or scene pack, load it in the app if the screenshots don't settle it.
4. Merge (squash is fine). Watch the **Publish** run; check `registry.json` lists it, signed.

## Now and again

- **A harmful plugin**: delete its folder and add `{"id", "reason", "versions"}` to `removed.json` in one pull
  request. Its id is retired; apps warn clubs that have it.
- **A new category**: add it to `categories.json` (the `new-category` issue form asks for one).
- **The app speaks a newer protocol**: copy the SDKs and `PROTOCOL.md` over from the app (below), run `make check`,
  then `make sync-sdk` to refresh the templates.
- **Content plugins need a newer app**: when the first app that installs themes and scene packs without code ships,
  set `CONTENT_MIN_APP` in `scripts/build-registry.py` to its version, so older apps don't offer them.
- **Rotate the signing key**: add the new public key (here and in the app), ship the app, swap the secret,
  re-sign (`python3 scripts/sign-packages.py --force` with the new key, then `build-registry.py`), and later remove
  the old public key.

## Keeping in step with the app

The app's repository is the source of truth for the SDKs, `PROTOCOL.md` and the base of `plugin.schema.json`. Its
`scripts/export-plugin-sdk.sh` copies them here. This repository's `docs/plugin.schema.json` is a superset (the
registry's listing fields and per-type rules) — copy it back to the app when it changes, and the type list in
`scripts/frplib.py` must match the app's `PluginTypes`. The export script must not overwrite `docs/README.md` (it's
this repository's docs home now).
