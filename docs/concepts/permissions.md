# Permissions and trust

A plugin may only do what its `plugin.json` asks for and the club allowed. The app shows each permission in plain
words before a plugin is turned on, and refuses (and logs) anything else. Ask for the fewest that work — reviewers
ask about every one, and clubs trust plugins that ask for little.

## Permissions

| Permission | Lets the plugin | Enforced by the app |
| --- | --- | --- |
| *(none)* | listen to race events, publish its own topics, log, have settings, actions, panels and AI tools | — |
| `store.read` | read events, pilots, races, rounds and results (`store.*`) | every call |
| `notifications` | show the race director a notification (`ui.notify`, at most 10 a minute) | every call |
| `network` | make HTTP calls **through the app** to the hosts in `networkHosts` (`net.fetch`) | allow-list, private-address guard, redirects re-checked |
| `sync.write` | create and update events, pilots, classes, rounds and heats, as an event-sync provider | `sync.apply`, `sync.applyChanges` |
| `files` | keep files in its own data folder | declared |
| `serial` | use serial ports (USB timers, radios) | declared |
| `video` | receive video frames (a video processor) | frames |
| `audio` | play and record sound | declared |
| `store.write` | reserved; no write calls yet | — |

**"Declared"** means the app shows it and the reviewer checks it, but can't stop a program from doing it — a plugin
is a program on the club's computer. That's why every plugin in this registry is reviewed before it's listed
(and again when a release asks for more), and why plugins from anywhere else install as **Not checked**.

## Websites: `networkHosts`

```json
"permissions": ["network"],
"networkHosts": ["discord.com", "*.example.org", "192.168.1.20:5000"]
```

`net.fetch` (`p.fetch` in the SDKs) reaches only these hosts: an exact name, `*.domain` for its subdomains, or
`host:port`. The address actually dialled may not be on the club's own network (loopback, private, link-local,
CGNAT) unless that address is listed literally; redirects are checked again; cookies are never sent or returned;
answers are cut at 4 MB. **Use `p.fetch`, not your own HTTP client**: it's what the club approved, and it keeps
working in offline mode's rules. Reviewers flag plugins that open their own connections.

## The REST API: `apiScopes` (protocol 1.2)

```json
"protocol": "1.2",
"apiScopes": ["read", "results:write"]
```

The app makes the plugin an API token with exactly these scopes on every start (`initialize.host.api`), and the club
allows each one as the permission `api:<scope>`. Scopes: `read`, `stream`, `events:write`, `pilots:write`,
`race-control`, `laps:write`, `results:write`, `timers`, `video`, `broadcast`, `audio`, `ai`, `elrs`, `sync`,
`settings` — never `admin`, `plugins` or `pilot`. Anything the plugin changes shows as made by "plugin *name*". See
[storage and the API](storage-and-api.md).

## Trust in the app

Each installed plugin says where it came from:

| Label | Means |
| --- | --- |
| **Built into fpv-race-pits** | part of the app |
| **Checked by fpv-race-pits** | shipped with the app, or downloaded from this registry with a valid signature |
| **Not checked** | installed from a file, a link or GitHub — or an unsigned package |
| **Your development copy** | loaded from a folder in developer mode |

Every plugin listed here was reviewed before it was listed, every release passes the registry's checks, and the
registry builds its package from the release's public source and signs it with the fpv-race-pits plugin key; the
app checks the signature (and that it's for exactly this plugin, version and computer) before calling it
**Checked**.

## Approval

- The club approves permissions when they turn a plugin on. A new version that asks for **more** waits ("Needs
  approval") until they allow it — automatic updates never widen what a plugin may do.
- **AI agents can't install plugins by themselves.** An agent's install request is downloaded and checked, then
  parked until the race director approves it in **Settings → Plugins**, seeing everything it asks for. Agents can't
  grant permissions or turn developer mode on either.

## What to ask for, by type

| Type | Usually asks for |
| --- | --- |
| theme, scene (content) | nothing — they can't ask for anything |
| overlay | nothing (it listens to events and draws) |
| automation | `files` if it writes files, `notifications` if it tells someone |
| ai-tool | nothing, or `store.read` for history |
| integration | `network` + `networkHosts`, maybe `notifications`, `store.read`, `apiScopes`, `sync.write` |
| timer | `serial` (USB) or `network` (a timer on the network) |
| voice | nothing (on this computer) or `network` (a cloud voice) |
