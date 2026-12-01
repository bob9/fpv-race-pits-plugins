# Publishing a plugin

Like RotorHazard's community plugins: you send a pull request with your plugin's folder, a bot checks it and shows
how it will look, a maintainer reviews it, and when it's merged every club sees it in **Settings → Plugins → Browse
plugins**. Updates are pull requests too, and as the plugin's owner you review changes other people propose to it.

## The first time

1. **Fork** [bob9/fpv-race-pits-plugins](https://github.com/bob9/fpv-race-pits-plugins) and clone your fork.
2. **Make the plugin** in `plugins/<name>/` — `python3 scripts/new-plugin.py --type … --id … --name … --github <you>`
   starts it from a template and adds your line to `.github/CODEOWNERS`.
3. **Check it**: `python3 scripts/validate.py plugins/<name> --smoke --run-tests --package`, and try it in the app
   ([testing](testing.md)).
4. **Commit only your folder** and the CODEOWNERS line. Don't commit `registry.json`, `packages/` or `llms-full.txt`:
   they're built after merge, so pull requests never conflict over them.
5. **Open a pull request** against `main`. The template asks what it does, what it asks for and why, and how you
   tested it.

### What happens next

| Step | Who | What |
| --- | --- | --- |
| Check | GitHub Actions | `validate.py` on what you changed: the schema, the rules, every file, a security scan, your tests, a run in the stand-in app, the package. Failures say exactly what to fix. |
| Preview | the bot | a comment with your plugin as Browse will show it: name, type, categories, what it asks for in plain words, what it adds, screenshots — and notes for the reviewer. It updates on every push. |
| Review | a maintainer (and the plugin's owners, for updates) | reads the code and the notes, against the [review checklist](review-checklist.md) |
| Merge | a maintainer | |
| Publish | GitHub Actions | builds the package (Go: for every platform), signs it with the fpv-race-pits plugin key, updates `registry.json` |
| Browse | every fpv-race-pits | sees it the next time it reads the registry (at start, every 6 hours, when Browse opens) |

## Updating your plugin

1. Change your folder.
2. **Raise `version`** in plugin.json (semver: `1.0.1` for fixes, `1.1.0` for new things, `2.0.0` when it changes
   how it's set up). CI refuses a changed plugin with the same version — apps only update to a newer one.
3. Add a `## <version>` section at the top of `CHANGELOG.md`: it's shown as "What's new".
4. Open a pull request.

Clubs with it installed are told an update is available; signed plugins update by themselves between heats. A
version that asks for **more** permissions, websites or API scopes waits for each club to approve it, and the bot
points that out in the preview.

The id never changes. To rename a plugin, change `name`.

## Who reviews what

`.github/CODEOWNERS` lists the owners of each plugin folder. With code-owner reviews on:

- your pull request to your plugin needs a maintainer's approval (nobody approves their own);
- someone else's pull request to your plugin needs **your** approval (or a maintainer's);
- the rules, tools, workflows and SDKs are the maintainers'.

To add a co-maintainer, add their GitHub name to your folder's line in a pull request.

## A plugin in your own repository

Prefer to develop in your own repo? Use the same check there:

```yaml
# .github/workflows/check.yml in your repo
on: [push, pull_request]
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

When it's ready, copy the folder into `plugins/<name>/` in your fork and open a pull request — the registry
publishes from here, so the package clubs install is exactly what was reviewed. Set `sourceUrl` to your repository.

## Compiled plugins and signed downloads

- **Go**: commit the source and `go.mod`; the registry builds and signs one package per platform.
- **Prebuilt files** you can't avoid (a vendor's library): list each in `bundledBinaries` with its `sourceUrl`,
  `sha256` and why. Reviewers check them; expect questions.
- **Large, closed-source first-party plugins** (such as the AUFPV platform) may be published by the maintainers as
  signed release downloads, listed in the registry the same way.

## Taking a plugin out

Open a pull request that deletes the folder and adds its id to `removed.json` with the reason. The id can't be used
again, and apps warn clubs that still have it. Maintainers do the same for a plugin that breaks the rules
([report one](https://github.com/bob9/fpv-race-pits-plugins/issues/new/choose)).

## Rules

- Free for every club to use. (Paid services behind an integration are fine; the plugin itself is free.)
- Source in the open: everything that runs is in your folder, readable — no minified or obfuscated code.
- It does what its description says, and nothing else.
- The fewest permissions that work; every website it reaches listed.
- No secrets, no tracking, no ads; no personal data sent anywhere the club didn't choose.
- A licence that lets clubs use it (`license`; MIT unless your folder says otherwise).
