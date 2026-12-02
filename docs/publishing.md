# Publishing a plugin

Like RotorHazard's community plugins: your plugin lives in its own public GitHub repository, and this registry
keeps the list of them in [`plugins.json`](../plugins.json). To get listed, you publish a release and open a pull
request that adds one line. A bot checks that release and shows how it will look, a maintainer reviews it, and when
it's merged every club sees it in **Settings → Plugins → Browse plugins**. After that, every release you publish
reaches clubs by itself, within about two hours.

## The first time

1. **Make it in its own folder.** `python3 scripts/new-plugin.py --type … --id … --name … --github <you>` (run in
   your clone of this repository) makes `../<name>/` next to it: the template, a `LICENSE`, the registry's check as
   a GitHub workflow, and a git repository. `plugin.json` sits at the top.
2. **Check it** (from its folder): `python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke
   --run-tests --package`, and try it in the app ([testing](testing.md)).
3. **Put it on GitHub** as a **public** repository, and push.
4. **Publish a release**: on GitHub, **Releases → Draft a new release**, with a tag of `v` and the version in
   plugin.json (`v1.0.0`). Don't attach a zip: the registry builds the package itself, from the release's source.
5. **Open a pull request here** that adds one line to `plugins.json`: your repository as GitHub writes it (capitals
   too), in A–Z order.

   ```json
   "plugins": [
     "bob9/fpv-race-pits-plugin-race-stats",
     "you/lap-board"
   ]
   ```

   The easy way: on GitHub, open `plugins.json`, press the pencil, add your line and **Propose changes** (GitHub
   makes the fork for you). In a clone, `python3 scripts/sources.py --sort` puts the list in order. One plugin per
   pull request. The template asks what it does, what it asks for and why, and how you tested it.

### What happens next

| Step | Who | What |
| --- | --- | --- |
| Fetch | GitHub Actions | takes your repository's latest release (the newest pre-release if it has no other), at that release's commit. It stops if the repository is private, written differently from GitHub, has no release, or the tag isn't `v` + plugin.json's version; if the list isn't A–Z or names a repository twice; if the repository or id is in `removed.json`; or if the id belongs to another repository. |
| Check | GitHub Actions | `validate.py` on that release: the schema, the rules, every file, a security scan, your tests, a run in the stand-in app, the package. Failures say exactly what to fix. |
| Preview | the bot | a comment with your plugin as Browse will show it: name, type, categories, what it asks for in plain words, what it adds, screenshots — and notes for the reviewer. It updates on every push. |
| Review | a maintainer | reads the code and the notes, against the [review checklist](review-checklist.md) |
| Merge | a maintainer | |
| Publish | GitHub Actions | builds the package from your release's source (Go: for every platform), signs it with the fpv-race-pits plugin key, updates `registry.json` |
| Browse | every fpv-race-pits | sees it the next time it reads the registry (at start, every 6 hours, when Browse opens) |

Something to fix? Fix it in your repository and publish a new release. The check takes your latest release each
time it runs: push to the pull request, or ask on it for the check to run again.

## Updating your plugin

1. Change it in your repository.
2. **Raise `version`** in plugin.json (semver: `1.0.1` for fixes, `1.1.0` for new things, `2.0.0` when it changes
   how it's set up). Apps only update to a newer version.
3. Add a `## <version>` section at the top of `CHANGELOG.md`: it's shown as "What's new".
4. **Publish a release** tagged `v<version>`.

That's all — no pull request here. Every two hours the registry takes each listed plugin's latest release, checks
it the same way as the first time, builds the package from that release's source and publishes it. Clubs with it
installed are told an update is available; signed plugins update by themselves between heats.

Want to try a version before clubs get it? Mark its release as a **pre-release**: the registry takes your latest
full release, and only uses a pre-release while there's no full release at all.

### When a release isn't published

Clubs keep the version that's listed when a new release:

- **fails the checks**, or **can't be fetched** (its tag doesn't match plugin.json's version, or the repository is
  private or gone);
- has a **lower version** than the listed one, or **changed after it was listed** (its tag was moved). Publish a
  new version instead;
- **asks for more**: permissions, API scopes or websites (`networkHosts`) the listed version didn't. It waits for a
  maintainer. Open a pull request that turns your line into an object with `"approved"` set to that version, and
  say why it needs more:

  ```json
  { "repo": "you/lap-board", "approved": "1.1.0" }
  ```

  When it's merged, the release is published, and each club approves it again before it runs: automatic updates
  never widen what a plugin may do.

Releases that are waiting are listed, with the reason, in the **Plugin releases waiting** issue, which updates
itself every two hours.

The id never changes. To rename a plugin, change `name`. Planning to rename or move the repository? Open an issue
first: the id belongs to the repository that's listed.

## The line in plugins.json

Most lines are just `"owner/repo"`. A line can be an object instead:

| Field | |
| --- | --- |
| `repo` | `"owner/repo"`, exactly as GitHub writes it |
| `path` | the folder that holds `plugin.json`, when it isn't at the top of the repository |
| `version` | take this release instead of the latest (the one tagged `v<version>`) |
| `approved` | this version may ask for more permissions, API scopes or websites than the listed one |

## Who owns what

You own your repository: who may change it, the pull requests other people send you, and its releases. The
maintainers own `plugins.json`, the rules and the tools here ([CODEOWNERS](../.github/CODEOWNERS)). They review a
plugin before it's first listed, and any release that asks for more.

## Checking it in your own repository

`new-plugin.py` adds `.github/workflows/check.yml`, so every push runs the registry's check:

```yaml
name: Check
on: [push, pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "20" }
      - uses: bob9/fpv-race-pits-plugins@main
        with: { path: . }
```

Started your repository another way? Add the same file.

## Compiled plugins and signed downloads

- **Go**: commit the source, `go.mod` and `go.sum`; the registry builds your release for every platform and signs
  each build. Never commit `bin/`.
- **Prebuilt files** you can't avoid (a vendor's library): list each in `bundledBinaries` with its `sourceUrl`,
  `sha256` and why. Reviewers check them; expect questions.
- **Large, closed-source first-party plugins** (such as the AUFPV platform) may be published by the maintainers as
  signed release downloads, listed in the registry the same way.

## Taking a plugin out

Open a pull request that takes its line out of `plugins.json` and adds `{"id", "repo", "reason"}` to
`removed.json`, both in the same pull request. The id and the repository can't be listed again, and apps warn clubs
that still have it. Maintainers do the same for a plugin that breaks the rules
([report one](https://github.com/bob9/fpv-race-pits-plugins/issues/new/choose)).

Deleting your repository, or making it private, doesn't take the plugin out: clubs keep the listed version.

## Rules

- Free for every club to use. (Paid services behind an integration are fine; the plugin itself is free.)
- Source in the open: a public repository, and everything that runs is in the release, readable — no minified or
  obfuscated code.
- It does what its description says, and nothing else.
- The fewest permissions that work; every website it reaches listed.
- No secrets, no tracking, no ads; no personal data sent anywhere the club didn't choose.
- A licence that lets clubs use it: `license` in plugin.json, and its text in `LICENSE` (`new-plugin.py` adds MIT
  with your name).
