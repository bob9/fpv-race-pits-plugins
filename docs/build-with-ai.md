# Build a plugin with AI

AI agents are first-class here: the repository tells an agent exactly what to do ([AGENTS.md](../AGENTS.md)), every
check runs from the command line without installing anything, and the app's MCP server can load, run and debug a
plugin on the race computer. Pick the route that fits what you have.

| You have | Route |
| --- | --- |
| a coding agent that can run commands (Claude Code, Codex, Gemini CLI, Cursor, Copilot …) | [A. In this repository](#a-a-coding-agent-in-this-repository) — the full loop, up to a release and the pull request |
| an agent connected to fpv-race-pits over MCP (Claude Desktop, ChatGPT, Gemini …) | [B. Through the app](#b-an-agent-connected-to-fpv-race-pits) — build and test it live on the race laptop |
| a chat window only | [C. Chat](#c-a-chat-window) — it writes the files, you run the checks |

## A. A coding agent in this repository

Clone this repository, start the agent in it, and ask. It reads `AGENTS.md` (Claude Code reads it through
`CLAUDE.md`), which walks it through: pick the type → `scripts/new-plugin.py` (the plugin's own repository, next to
this one) → write it → `scripts/devhost.py` → `scripts/validate.py --standalone --smoke --run-tests --package` until
clean → commit in the plugin's repository → when you say so, a release and the pull request that adds it to
`plugins.json`.

**A prompt that works** (Claude, ChatGPT/Codex, Gemini alike):

```text
Read AGENTS.md, then make an fpv-race-pits plugin:

  What it does: post the podium of every confirmed final to our club's Discord channel, and let AI agents post
  one on request.
  Type: integration.   Id: io.github.<my-github-name>.discord-finals   Name: Discord finals
  My GitHub name: <my-github-name>   Author: <my club>

Use the integration template. The Discord webhook address is a secret setting. Only reach discord.com and
discordapp.com. Put the message-building in lib.mjs with node:test tests. Run devhost.py with --race and
validate.py with --smoke --run-tests --package until there are no errors, show me the preview, then commit in the
plugin's own repository. Don't push.
```

More one-liners that make good plugins:

- *Theme*: "Make a theme plugin called Neon Night: black background, hot-pink brand, cyan accent, condensed
  headlines, glass panels, the grid background. Draw its preview with make-preview.py."
- *Scene pack*: "Make a scene pack with a see-through race screen (leaderboard left, clock top right, fastest-lap
  pop-up) and a between-heats screen (up next, countdown, sponsors)."
- *AI tool*: "Make an ai-tool plugin with a read-only tool that tells an agent each pilot's best three-lap run today."
- *Automation*: "Make an automation in Python that writes each confirmed heat's results to a CSV per day in its data
  folder."
- *Timer*: "Make a timer plugin in Python for a gate that sends `PASS <seat> <ms>` lines over USB serial at 115200."

## B. An agent connected to fpv-race-pits

With the app's MCP server connected (**Settings → AI agents**, a token with the **plugins** scope) and
**Developer mode** on (**Settings → Plugins** — only the race director can turn it on), an agent can build and test a plugin on the race laptop itself:

```text
scaffold_plugin {name, description}     → a Node.js plugin in plugin-dev/, loaded
  (edit plugin.json and main.mjs in that folder)
reload_plugin {pluginId}                → restart with the changes
plugin_logs {pluginId}                  → what it printed, and anything the app refused
run_plugin_action {pluginId, action, params}
configure_plugin {pluginId, values}     → settings; secrets can be set, never read back
<plugin>__<tool>                        → its AI tools, live
```

**A prompt** (Claude Desktop, ChatGPT or Gemini with the fpv-race-pits connector):

```text
Developer mode is on. Make me a plugin that announces a pilot's 50th lap of the day as a notification. Use
scaffold_plugin, write it, reload it, and check plugin_logs until it's clean. Then run a test with
run_plugin_action and tell me what it did. Ask before you change any settings.
```

The agent can't install plugins from the internet by itself, grant permissions or turn developer mode on: those
stay with the race director. To publish what it made, copy the folder from `plugin-dev/` into its own repository
and follow route A (or [publishing](publishing.md)).

## C. A chat window

Give the model the docs, then ask for the files:

1. Attach [`llms-full.txt`](../llms-full.txt) (all the docs in one file), or tell it to read
   `https://raw.githubusercontent.com/bob9/fpv-race-pits-plugins/main/llms.txt`.
2. Ask, e.g.:

```text
Using the fpv-race-pits plugin docs I attached, write a complete plugin folder for: <what it does>.
Type <type>. Id io.github.<you>.<name>. Give me every file (plugin.json, the code, README.md with a permissions
table, CHANGELOG.md, tests) as separate code blocks with their paths, and tell me which SDK file to copy next to
them. Follow docs/reference/manifest.md exactly; ask for the fewest permissions.
```

3. Save the files in a folder next to your clone of this repository, copy the SDK (`sdk/js/fpvracepits.mjs` or
   `sdk/python/fpvracepits.py`) next to them, and run, in that folder,
   `python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --run-tests`. Paste any errors back
   to the model. Then [publish it](publishing.md).

## Tips that make agents better at this

- **Give it the type and the id.** Everything else follows from the template.
- **Ask for pure functions with tests** (`lib.mjs`, `tally.py`): agents iterate fastest against `node --test`.
- **Make it run `devhost.py`**: it shows the real event payloads and every refused call, so the agent fixes the
  code instead of guessing.
- **"Fewest permissions"** — say it. Reviewers will.
- **Don't let it invent fields.** `validate.py` names unknown fields and suggests the right one; the schema is
  `docs/plugin.schema.json`.
- In the pull request, say which agent helped: reviewers like to know.
