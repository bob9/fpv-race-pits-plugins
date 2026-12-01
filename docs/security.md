# Security model

A plugin is code a race club runs on the laptop that runs their race day. This is how fpv-race-pits and this
registry keep that safe, and what each layer can and can't do.

## In the app

| Layer | Protects | How |
| --- | --- | --- |
| **Separate processes** | race control | a plugin runs as its own program; a crash or hang never stops a race (it's restarted with back-off, then marked failed) |
| **Permissions** | the club's data and network | every protocol call is checked against what the club allowed: `store.*`, `ui.notify`, `net.fetch`, `sync.*`, feeds, publish topics, capabilities |
| **The network allow-list** | the internet and the club's own network | `net.fetch` reaches only `networkHosts`; never the laptop or the field network unless an address is listed exactly; redirects re-checked; no cookies |
| **Scoped API tokens** (1.2) | everything else in the app | a plugin's token has only the scopes the club allowed, works from this computer only, is revoked when it stops; never `admin`, `plugins` or `pilot` |
| **Sandboxed pages** | the app's session | panels and pages run in a sandboxed iframe with an opaque origin and a strict CSP: no cookies, storage or API; they can only run their own plugin's actions |
| **Content-only plugins** | everything | themes and scene packs run no code at all; their skins and screens are checked on import (pictures and fonts only, sanitised CSS, known widgets) |
| **Approval** | the club's say | permissions are shown in plain words and approved before a plugin runs; updates that ask for more wait for approval; AI agents can't install plugins or grant permissions |
| **Signatures** | the download | a registry package counts as **Checked** only when its minisign signature verifies with a plugin key built into the app and names exactly this plugin, version and platform; only signed plugins auto-install or auto-update |

**What the app can't do**: stop a program from doing what programs can — opening its own sockets, reading files the
user can read. Permissions like `files` and `serial` are declarations. That's why the registry reviews every plugin,
why unreviewed plugins (from a file, a link or GitHub) say **Not checked**, and why reviewers flag code that steps
around `p.fetch`.

## In the registry

| Step | Catches |
| --- | --- |
| `validate.py` on every pull request | malformed manifests; permissions that don't add up; programs, archives and fake pictures; secrets; scripts in SVG; code in content plugins; oversized files; ids reused or reserved |
| Review notes in the preview | code that starts programs, opens its own connections, writes files, runs `eval`; websites the code mentions but doesn't declare; a version asking for more |
| The plugin's tests and a smoke run | crashes, protocol mistakes, undeclared capabilities, refused calls |
| Human review ([checklist](review-checklist.md)) | everything else: intent, honesty, quality |
| CODEOWNERS | changes to a plugin need its owner's (or a maintainer's) approval; the rules, tools and workflows only the maintainers' |
| Builds from source | Go plugins are compiled here, so the signed program is the reviewed source |
| Signing after merge | only merged, reviewed packages are signed; the key lives in a GitHub secret no pull request can reach |
| `removed.json` | a harmful plugin is taken out, its id retired, and apps warn clubs that have it |

### CI safety

- Pull requests are checked by `check.yml` with a read-only token and **no secrets** (GitHub doesn't give secrets
  to pull requests from forks), so a pull request's code can't publish or sign anything.
- `comment.yml` posts the preview with permission to comment, but never checks out or runs pull-request code: it
  only reads the text the check saved, escapes it, and comments only on the pull request that run checked.
- `publish.yml` runs only on `main` after a merge, in the `registry` environment, with the signing key. It signs
  only with a key listed in `sdk/keys/plugins.pub`.
- Changes to `.github/`, `scripts/` and `sdk/` need a maintainer (CODEOWNERS).

### The signing key

A minisign key just for plugins — separate from the app's release key, so a plugin-signing mistake can't sign an
app update. The public half is in [sdk/keys/plugins.pub](../sdk/keys/plugins.pub) and built into the app; the
private half is the `PLUGIN_SIGNING_KEY` secret. Each signature's trusted comment is
`plugin:<id> <version> <os>-<arch> sha256:<hex>`, so a signature can't be moved to another plugin, version,
platform or file. To rotate: add the new public key to the list (and the app), re-sign, then drop the old one.

## Reporting

- A plugin that does something it shouldn't: [report it](https://github.com/bob9/fpv-race-pits-plugins/issues/new/choose).
- A security hole in a plugin, the tools or the registry: privately, as [SECURITY.md](../SECURITY.md) says.
