// My plugin — the smallest fpv-race-pits plugin: one action.
// Try it without the app:  python3 scripts/devhost.py templates/other --action hello='{"who": "pilots"}'
import { Plugin } from "./fpvracepits.mjs";

const p = new Plugin();

// An action is a button in Settings → Plugins, POST /api/v1/plugins/<id>/actions/hello, and (listed in
// contributes.tools) a tool for AI agents.
p.handle("action.hello", async ({ who = "race director" } = {}) => ({ said: `${p.settings.greeting ?? "Hello"}, ${who}!` }));

p.onReady(() => p.log("info", "ready"));
await p.run();
