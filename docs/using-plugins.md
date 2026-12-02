---
title: Add plugins
summary: Turn plugins on and off, install new ones, see what each is allowed to do and adds, change their settings, approve installs your AI agent asked for, and read their logs.
order: 60
routes: /settings/plugins, /settings/plugins/:pluginId, /plugins/:pluginId/pages/:pageId
keywords: plugins, extensions, add-ons, install, catalogue, permissions, settings, logs, uninstall, built in, aufpv, approve, github, discord, trust
video: branding-and-settings
---

Plugins add things to fpv-race-pits: new timers, voices, video processing, stream scenes, pages, data for your own screens, tools for your AI agent, and links to other systems such as AUFPV. Each plugin runs on its own, so if one crashes, race control carries on.

Open **Settings → Plugins** to see them. Each one says where it came from:

- **Built into fpv-race-pits** — part of fpv-race-pits and on from the start, like **AUFPV platform**. You can turn it off, but not remove it.
- **Checked by fpv-race-pits** — plugins that come with fpv-race-pits (marked **Included**), or from the catalogue
  with a valid fpv-race-pits signature: reviewed before they were first listed, every update checked, and the
  download built by the registry from the plugin's public source.
- **Not checked** — installed from a file, a link or GitHub. Only install these from people you trust.
- **Your development copy** — a plugin someone is building on this computer.

## Install a plugin from the catalogue

1. Press **Browse plugins**.
2. Search, or filter by type (themes, scene packs, overlays, integrations, timers, voices, AI tools, automations)
   and category.
3. Press **Install** on the one you want. Its card shows pictures, what it adds and what it asks for.
4. Read what it's allowed to do, and press **Allow and turn on** (or **Not now**).

Themes and scene packs run no code: turning one on adds its skins to **Settings → Skins** and its screens to
**Broadcast → Custom views**; nothing changes on screen until you choose it. Turning it off takes them out again.

## Install from a file, a link or GitHub

1. Press **Install from file**.
2. Choose the plugin's .zip file, or paste a link — a link to a .zip, or a GitHub repository such as `https://github.com/yourclub/podium-poster`.
3. Press **Install**, then allow what it asks for.

## Approve a plugin your AI agent asked for

Your AI agent can't install plugins by itself. When it asks, a card appears at the top of **Settings → Plugins** showing who asked, why, where the plugin comes from and everything it would be allowed to do.

- Press **Approve and turn on** to install it, or **Decline**.

## See what a plugin does

Open a plugin to see:

- **What it adds** — pages, stream scenes, tools for your AI agent, data for your screens, or an event sync.
- **Permissions** — each one explained, with the websites it may reach. Turn one off and the plugin stops until you allow it again.
- **Stream scenes** — the OBS scenes it offers, with **Copy address**.
- **Webhooks** — secret addresses other services can send to (keep them private; you can make a new one).
- **Actions** — buttons the plugin offers; press **Run**.
- **About**, **Logs** and **Remove**.

To change a plugin's settings, press **Settings**, make your changes and press **Save**. Secret settings such as keys and webhook addresses are never shown again once saved.

## Turn a plugin off

Use the switch on its card. Turning off **AUFPV platform** pauses everything AUFPV: publishing, meeting sync, lap corrections and AUFPV's stream scenes. Your sign-in and synced meetings are kept, so turning it back on carries on where it left off.

## Good to know

- A plugin can only do what you allowed. If a new version asks for more, it waits until you allow it.
- Checked plugins update by themselves, but never during a heat — the update waits for the race to end. You can turn
  automatic updates off for each plugin.
- Plugin pages run in a safe, separate box: they can't see your sign-in or change anything except through their own buttons.
- Uninstalling removes the plugin, its settings and the files it saved.
- Want your own? See [Build a plugin with AI](build-with-ai.md), or [the plugin docs](README.md).

## Troubleshooting

- **Plugin won't start?** Open its **Logs**, then try **Restart**.
- **"Needs approval"?** It asks for something new: open it and allow its permissions.
- **"Showing the plugins included with fpv-race-pits"?** The online catalogue can't be reached; included plugins still install.
