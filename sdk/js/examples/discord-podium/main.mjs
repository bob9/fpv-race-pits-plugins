// Discord podium — posts the top three of every confirmed race to Discord.
//
// Shows the fpv-race-pits plugin API 1.1: a write-only setting (the webhook
// address), net.fetch through fpv-race-pits to a host listed in networkHosts,
// store.read for race data, ui.notify, an action and an AI agent tool.
import { Plugin } from "./fpvracepits.mjs";

const p = new Plugin();
let lastRaceId = null;
const medals = ["🥇", "🥈", "🥉"];

// The top three of a race: callsigns from the store (needs "store.read").
async function podium(raceId) {
  const race = await p.store("getRace", { id: raceId });
  const results = (await p.store("listResults", { id: race.eventId })).filter((r) => r.raceId === raceId && r.position > 0);
  results.sort((a, b) => a.position - b.position);
  const top = [];
  for (const r of results.slice(0, 3)) {
    const pilot = await p.store("getPilot", { id: r.pilotId }).catch(() => null);
    top.push({ position: r.position, name: pilot?.name ?? "Pilot" });
  }
  const rounds = await p.store("listRounds", { id: race.eventId }).catch(() => []);
  const round = rounds.find((x) => x.id === race.roundId);
  const title = [round?.name, `Heat ${race.number ?? ""}`.trim()].filter(Boolean).join(" · ");
  return { race, round, title, top };
}

async function post(content) {
  const url = p.settings.webhookUrl;
  if (!url) throw new Error("Add the Discord webhook address in the plugin's settings first.");
  const res = await p.fetch(url, { method: "POST", body: { content } });
  if (res.status >= 300) throw new Error(`Discord said ${res.status}: ${res.body.slice(0, 200)}`);
}

async function postPodium(raceId) {
  const { title, top } = await podium(raceId);
  if (!top.length) return { posted: false, message: "That race has no results yet." };
  const lines = top.map((r, i) => `${medals[i] ?? `${r.position}.`} ${r.name}`);
  await post(`**${p.settings.message ?? "Podium"} — ${title}**\n${lines.join("\n")}`);
  p.log("info", `posted the podium of ${title}`);
  return { posted: true, lines };
}

p.onEvent("race.result", async (ev) => {
  const r = ev.data ?? {};
  if (!r.confirmed || !r.raceId) return;
  lastRaceId = r.raceId;
  if (!p.settings.webhookUrl) return;
  try {
    if (p.settings.onlyFinals) {
      const { round } = await podium(r.raceId);
      if (!/final|main/i.test(round?.name ?? "")) return;
    }
    await postPodium(r.raceId);
  } catch (e) {
    p.log("warn", `couldn't post: ${e.message ?? e}`);
    await p.notifyUser(`Couldn't post the podium to Discord: ${e.message ?? e}`, { level: "warning", link: `/settings/plugins/${p.init?.plugin?.id ?? ""}` }).catch(() => {});
  }
});

p.handle("action.post-podium", async (params) => {
  const id = params?.raceId || lastRaceId;
  if (!id) return { posted: false, message: "No race has been confirmed since the plugin started; give a raceId." };
  return postPodium(id);
});
p.handle("action.test", async () => {
  await post("👋 fpv-race-pits is connected to this channel.");
  await p.notifyUser("Test message sent to Discord.", { level: "success" });
  return { sent: true };
});

p.run();
