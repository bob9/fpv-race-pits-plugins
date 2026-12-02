# registry.json reference

`registry.json`, at the top of this repository's `main` branch, is what fpv-race-pits reads for **Settings → Plugins
→ Browse plugins** (`https://raw.githubusercontent.com/bob9/fpv-race-pits-plugins/main/registry.json`). Never edit
it by hand: the **Publish** workflow writes it when `plugins.json` (or the rules) change on `main`, and every two
hours. Entries are sorted by id and the file only changes when a plugin does, so it diffs cleanly.

## How it's built

1. `scripts/sources.py` fetches each repository in [plugins.json](../../plugins.json) at its latest release (the
   newest pre-release if it has no other; or the `version` its line pins), at the release's commit, into the
   scratch folder `plugins/`. `plugins/.sources.json` records the repository, tag and commit of each.
2. `scripts/validate.py` checks them all, as on a pull request.
3. `scripts/build-registry.py --report out/report.json --held out/held.md` builds every package from that source
   into `packages/` (Go: one per platform), and writes `registry.json` and the README's table.
   `scripts/sign-packages.py` signs the packages, then `build-registry.py` runs again to list the signatures.

A plugin whose new release fails the checks, can't be fetched, or asks for more permissions, API scopes or websites
than the listed version (unless its line in plugins.json has `"approved": "<version>"`) keeps its listed entry and
package; `out/held.md` says why, for the **Plugin releases waiting** issue. A plugin no longer in plugins.json is
dropped. Packages are served from this repository's `packages/`; the app reads `registry.json` from `main`.

## The file

```json
{
  "$comment": "…",
  "schemaVersion": 2,
  "repository": "https://github.com/bob9/fpv-race-pits-plugins",
  "types":      [{ "id": "theme", "name": "Theme", "description": "…", "code": "never" }, …],
  "categories": [{ "id": "streaming", "name": "Streaming & OBS", "description": "…" }, …],
  "removed":    [{ "id": "com.example.bad", "repo": "someone/bad-plugin", "reason": "…" }],
  "plugins":    [ <entry>, … ]
}
```

- `types` — every type, in the order to show them; `code` is `never` (theme), `optional` (scene, overlay) or
  `always`.
- `categories` — from [categories.json](../../categories.json).
- `removed` — plugins taken out: `{id, repo, reason}` (from [removed.json](../../removed.json)). Their ids and
  repositories can't be listed again. An app that has one installed should tell the club why and offer to remove
  it.

## An entry

```json
{
  "id": "dev.fpvracepits.race-stats",
  "name": "Race stats for AI agents",
  "version": "1.0.0",
  "type": "ai-tool",
  "description": "Gives AI agents tools to answer questions about today's racing: …",
  "author": "fpv-race-pits",
  "license": "MIT",
  "categories": ["ai", "results"],
  "keywords": ["ai", "agent", "mcp", "claude", "chatgpt", "statistics", "fastest lap", "consistency"],
  "capabilities": ["events"],
  "permissions": [],
  "networkHosts": [],
  "apiScopes": [],
  "permissionsText": [],
  "adds": [{ "kind": "ai-tool", "count": 3, "names": ["Fastest laps today", "A pilot's day", "Most consistent pilots"],
             "text": "3 tools for AI agents: Fastest laps today, A pilot's day, Most consistent pilots" }, …],
  "contentOnly": false,
  "runtime": "node",
  "icon": null,
  "screenshots": [],
  "homepage": "https://fpv-race-pits.com",
  "sourceUrl": "https://github.com/bob9/fpv-race-pits-plugin-race-stats/tree/v1.0.0",
  "readmeUrl": "https://github.com/bob9/fpv-race-pits-plugin-race-stats/blob/v1.0.0/README.md",
  "repo": "bob9/fpv-race-pits-plugin-race-stats",
  "commit": "08b842afe653f27402ae1005880f20e41cc020f0",
  "minAppVersion": null,
  "minHostVersion": null,
  "protocol": "1.1",
  "whatsNew": "- First version.",
  "downloadUrl": "https://raw.githubusercontent.com/bob9/fpv-race-pits-plugins/main/packages/dev.fpvracepits.race-stats-1.0.0.zip",
  "sha256": "0e1a55…",
  "size": 6012,
  "signed": true,
  "signedBy": "1D0A51DE24BD4AF1",
  "artifacts": {
    "darwin-arm64":  { "url": "…/packages/dev.fpvracepits.race-stats-1.0.0.zip", "sha256": "0e1a55…", "size": 6012,
                       "minisig": "dev.fpvracepits.race-stats-1.0.0.zip.darwin-arm64.minisig" },
    "darwin-amd64":  { … }, "windows-amd64": { … }, "linux-amd64": { … }, "linux-arm64": { … }
  },
  "verified": true
}
```

| Field | Meaning |
| --- | --- |
| `id` … `license` | from plugin.json |
| `type`, `categories`, `keywords` | for filters and search. Search should match `name`, `description`, `keywords`, `author`, `id`, `categories` and `type`. |
| `capabilities`, `permissions`, `networkHosts`, `apiScopes` | what it does and may do |
| `permissionsText` | `[{permission, text}]`: what it asks for, in plain words (`api:<scope>` for scopes) — show this before install |
| `adds` | `[{kind, count, names, text}]`: what it adds (skins, screens, panels, pages, AI tools, feeds, webhooks, buttons, settings, a timer, voices …), for the card |
| `contentOnly` | no code runs (a theme, scene or overlay without entry): safe to install without a runtime |
| `runtime` | `node`, `python3`, `python`, `deno`, `bun` — what must be installed — or `null` (Go programs, content) |
| `icon`, `screenshots` | absolute `https` addresses: `https://raw.githubusercontent.com/<repo>/<commit>/…`, the pictures in the release the package was built from |
| `homepage`, `sourceUrl`, `readmeUrl` | links for "More about it". `sourceUrl` and `readmeUrl` point at the plugin's own repository, at the release tag. |
| `repo`, `commit` | the plugin's GitHub repository (`owner/repo`) and the commit of the release its package was built from |
| `minAppVersion` (= `minHostVersion`, for older apps), `protocol` | don't offer it to apps that are too old or speak an older protocol. Content-only entries say `"protocol": "1.2"`. |
| `whatsNew` | the newest section of its CHANGELOG.md, for the update card |
| `downloadUrl`, `sha256`, `size` | one package for every computer (script and content plugins). `null` for per-platform packages, which apps older than 1.2 then skip. |
| `signed`, `signedBy`, `artifacts` | when signed: one artifact per platform (`darwin-arm64`, `darwin-amd64`, `windows-amd64`, `linux-amd64`, `linux-arm64`), each `{url, sha256, size, minisig}` (`minisig` relative to `url`). The same zip may be listed for every platform with a signature each. |
| `verified` | listed by the registry (reviewed when it was added; every release checked). Apps before 1.2 show it as "Checked"; newer apps decide by the signature alone. |

## Signatures

Each `.minisig` is a [minisign](https://jedisct1.github.io/minisign/) signature by a key listed in
[sdk/keys/plugins.pub](../../sdk/keys/plugins.pub) (and built into the app), whose **trusted comment** is exactly:

```
plugin:<id> <version> <os>-<arch> sha256:<hex of the zip>
```

That binds the signature to one plugin, version and platform. An app installs a signed artifact only after checking
its size, sha256, the signature and the trusted comment; only then is it **Checked by fpv-race-pits**, and only
signed plugins auto-install or auto-update. Check one by hand:

```sh
minisign -V -P "<key line from sdk/keys/plugins.pub>" -m packages/<zip> -x packages/<zip>.<os>-<arch>.minisig
```

## Packages

`packages/<id>-<version>.zip` holds the plugin's files at its release (minus tests, dotfiles and dependency
folders), with fixed timestamps and modes, so the same files always make the same zip. The registry builds it
itself from the release's source; it never takes a zip from the author. Go plugins get one zip per platform,
`<id>-<version>-<os>-<arch>.zip`, with the program built from source at `bin/<name>` (`.exe` on Windows). Old
versions' packages are removed when a new version is published.
