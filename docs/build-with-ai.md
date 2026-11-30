---
title: Build a plugin with your AI agent
summary: Ask your AI agent for something fpv-race-pits doesn't do yet — like posting the podium to your Discord — and it builds, loads and tests a plugin for you.
order: 62
routes:
keywords: plugin, build, developer mode, ai agent, claude, discord, podium, template, scaffold, reload
video:
---

Want fpv-race-pits to do something new, like post the podium of every race to your club's Discord channel? Ask your AI agent. It can make a plugin, load it on this computer, test it and show you the result — and it can only do that after you turn on developer mode.

## Before you start

[Connect an AI agent](connect-claude.md) to fpv-race-pits with the **Race director** or **Full control** permissions (they include plugins). Plugins made this way run with Node.js, so install Node.js 18 or newer on this computer.

## Steps

1. Open **Settings → Plugins** and turn on **Developer mode**.
2. Ask your agent, for example: "Make me a plugin that posts the podium of every confirmed race to our Discord channel."
3. The agent makes the plugin from the template, writes it, loads it and reads its logs. It appears in **Settings → Plugins** marked **Your development copy**.
4. When it asks for secrets such as the Discord webhook address, give them to the agent or type them into the plugin's **Settings** yourself.
5. Ask it to send a test, or press the plugin's action buttons.
6. When you're happy, turn **Developer mode** off again. Plugins made by your agent stop until you turn it back on.

## Do it yourself

1. Turn on **Developer mode**.
2. Under **New plugin from the template**, give it a name and press **Make it**. fpv-race-pits shows the folder it made.
3. Edit its files, then press **Reload** on the plugin.
4. To load a plugin folder you already have, type its path under **Load a folder** and press **Load**.

## Good to know

- Your agent can only load plugins it made from the template. Any other folder, you load yourself.
- Your agent can't install plugins from the internet without you pressing **Approve and turn on** in **Settings → Plugins**.
- A plugin can only reach the websites it lists, and only does what you allowed.
- To share a plugin with another club, zip its folder and install it there with **Install from file**.

## Troubleshooting

- **"Developer mode is off"?** Turn it on in **Settings → Plugins**.
- **The plugin stops straight away?** Open its **Logs**. "node not found" means Node.js isn't installed.
