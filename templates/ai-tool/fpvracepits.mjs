// fpv-race-pits plugin SDK for Node.js (>= 18). Single file, no dependencies.
// Copy it next to your plugin's main.mjs.
//
//   import { Plugin } from "./fpvracepits.mjs";
//   const p = new Plugin();
//   p.onEvent("race.lap", async (ev) => {
//     p.log("info", `lap ${JSON.stringify(ev.data)}`);
//     await p.publish(p.topic("laps"), { seq: ev.seq });
//   });
//   await p.run();
//
// Protocol: JSON-RPC 2.0 over stdin/stdout, one message per line
// (docs/plugins/PROTOCOL.md). console.log and process.stdout.write are
// redirected to stderr so they can't corrupt the protocol stream.
// Events and notifications are handled one at a time, in order (async
// handlers are awaited); host requests run concurrently.

import { createInterface } from "node:readline";

export const PROTOCOL_VERSION = "1.2";
export const PROTOCOL_MAJOR = 1;

export const ErrorCodes = Object.freeze({
  ParseError: -32700,
  InvalidRequest: -32600,
  MethodNotFound: -32601,
  InvalidParams: -32602,
  InternalError: -32603,
  PermissionDenied: -32000,
  NotSupported: -32001,
  NotInitialized: -32002,
  Timeout: -32003,
  NotFound: -32004,
  Busy: -32005,
  Unavailable: -32006,
  Incompatible: -32007,
  Cancelled: -32008,
  InvalidState: -32009,
  HardwareError: -32010,
});

export class RPCError extends Error {
  constructor(code, message, data) {
    super(`rpc error ${code}: ${message}`);
    this.code = code;
    this.rpcMessage = message;
    this.data = data;
  }
  toJSON() {
    const e = { code: this.code, message: this.rpcMessage };
    if (this.data !== undefined) e.data = this.data;
    return e;
  }
}

/** "*" matches all, "a.*" anything under "a.", else exact. */
export function matchTopic(pattern, topic) {
  if (pattern === "*") return true;
  if (pattern.endsWith("*")) {
    const prefix = pattern.slice(0, -1);
    return topic.startsWith(prefix) && topic.length > prefix.length;
  }
  return pattern === topic;
}

export class Plugin {
  constructor({ input = process.stdin, output = null } = {}) {
    this._input = input;
    this._output = output;
    this._handlers = new Map();
    this._events = [];
    this._caps = {};
    this._subscribe = [];
    this._nextId = 1;
    this._pending = new Map();
    this._queue = Promise.resolve();
    this._onInit = null;
    this._onReady = null;
    this._onShutdown = null;
    this._onSettings = null;
    this.init = null;
    this.settings = {};
    this.closed = false;
  }

  // ---- registration ----

  provide(capability, details = {}) {
    this._caps[capability] = details ?? {};
  }
  onEvent(pattern, fn) {
    this._events.push([pattern, fn]);
    this._subscribe.push(pattern);
    if (!("events" in this._caps)) this._caps.events = {};
  }
  handle(method, fn) {
    this._handlers.set(method, fn);
  }
  onInit(fn) { this._onInit = fn; }
  onReady(fn) { this._onReady = fn; }
  onShutdown(fn) { this._onShutdown = fn; }
  onSettingsChanged(fn) { this._onSettings = fn; }

  // ---- host API ----

  call(method, params, { timeoutMs = 30000 } = {}) {
    const id = this._nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this._pending.delete(id);
        this.notify("$/cancel", { id });
        reject(new RPCError(ErrorCodes.Timeout, `${method}: timed out`));
      }, timeoutMs);
      this._pending.set(id, { resolve, reject, timer });
      const msg = { jsonrpc: "2.0", id, method };
      if (params !== undefined) msg.params = params;
      this._send(msg);
    });
  }
  notify(method, params) {
    const msg = { jsonrpc: "2.0", method };
    if (params !== undefined) msg.params = params;
    this._send(msg);
  }
  publish(topic, data) {
    return this.call("bus.publish", { topic, data });
  }
  subscribe(...topics) {
    return this.call("bus.subscribe", { topics });
  }
  topic(name) {
    return `plugin.${this.init?.plugin?.id ?? ""}.${name}`;
  }
  log(level, message, fields) {
    const params = { level, message };
    if (fields) params.fields = fields;
    try {
      this.notify("log", params);
    } catch {
      process.stderr.write(`[${level}] ${message}\n`);
    }
  }
  setSettings(values) {
    return this.call("settings.set", { values });
  }
  /** Show a toast in fpv-race-pits (needs the "notifications" permission). level: info|success|warning|error. */
  notifyUser(message, { level = "info", title, link } = {}) {
    return this.call("ui.notify", { message, level, title, link });
  }
  /** Publish the latest value of a feed declared in contributes.feeds (custom screens bind to it). */
  publishFeed(feed, data) {
    return this.call("feeds.publish", { feed, data });
  }
  /**
   * HTTP through fpv-race-pits (needs "network" and the host in networkHosts).
   * Returns {status, headers, body}. body may be an object (sent as JSON).
   */
  fetch(url, { method = "GET", headers = {}, body, timeoutMs } = {}) {
    const h = { ...headers };
    let b = body;
    if (b !== undefined && typeof b !== "string") {
      b = JSON.stringify(b);
      if (!Object.keys(h).some((k) => k.toLowerCase() === "content-type")) h["Content-Type"] = "application/json";
    }
    return this.call("net.fetch", { url, method, headers: h, body: b, timeoutMs });
  }
  /** Read race data (needs "store.read"): store("listEvents"), store("getRace", {id}). */
  store(op, params) {
    return this.call(`store.${op}`, params);
  }
  registerPanel(panel) {
    return this.call("ui.registerPanel", panel);
  }

  // ---- protocol 1.2 ----

  /**
   * The fpv-race-pits REST API with the plugin's own token (its plugin.json "apiScopes"):
   * await p.api("GET", "/events"). Throws an Error with .status and .problem when refused;
   * a 401 gets a new token (api.refresh) and tries once more.
   */
  async api(method, path, body) {
    for (let attempt = 0; ; attempt++) {
      const a = this._api ?? this.init?.host?.api;
      if (!a?.url || !a?.token) throw new Error("no REST access: declare apiScopes in plugin.json");
      const headers = { Authorization: `Bearer ${a.token}`, Accept: "application/json" };
      if (body !== undefined) headers["Content-Type"] = "application/json";
      const res = await fetch(a.url.replace(/\/+$/, "") + "/" + path.replace(/^\/+/, ""), {
        method, headers, body: body === undefined ? undefined : JSON.stringify(body),
      });
      const text = await res.text();
      let data = text;
      try { data = text ? JSON.parse(text) : undefined; } catch { /* not JSON */ }
      if (res.status === 401 && attempt === 0) {
        try { await this.refreshApi(); continue; } catch { /* fall through */ }
      }
      if (!res.ok) {
        const err = new Error(`${res.status} ${data?.code ?? ""} ${data?.detail ?? ""}`.trim());
        err.status = res.status;
        err.problem = data;
        throw err;
      }
      return data;
    }
  }
  /** A new REST token (the old one stops working). */
  async refreshApi() {
    this._api = await this.call("api.refresh", {});
    return this._api;
  }
  /** Plugin storage in the app database. opts: {eventId} (deleted with the event), {version} (0 = must not exist). */
  kvGet(collection, id, { eventId } = {}) {
    return this.call("kv.get", { collection, id, eventId });
  }
  kvPut(collection, id, data, { eventId, version } = {}) {
    return this.call("kv.put", { collection, id, eventId, version, data });
  }
  kvDelete(collection, id, { eventId, version } = {}) {
    return this.call("kv.delete", { collection, id, eventId, version });
  }
  async kvList(collection, { eventId } = {}) {
    const out = [];
    let after;
    for (;;) {
      const page = await this.call("kv.list", { collection, eventId, after });
      out.push(...(page.docs ?? []));
      if (!page.next) return out;
      after = page.next;
    }
  }
  /** {name, connected, waiting, lastSyncAt, state: synced|sending|waiting|problem|not-connected, summary, destinations} */
  reportSync(report) {
    return this.call("sync.report", report);
  }
  /** Health lines (kept 2 minutes): [{key, name, state: ok|warn|error|off, detail, href}]. */
  reportHealth(items) {
    return this.call("health.report", { items: items ?? [] });
  }
  /** Start a sign-in that comes back to this computer → {callbackUrl, state}. port: the action's _caller.port. */
  authLoopback(label, port) {
    return this.call("auth.loopback", { label, port });
  }
  /** Values the app's screens read (slot and command "when"s); null removes a key. */
  setUIState(values) {
    return this.call("ui.setState", values);
  }
  /** Where an event's results go: {destinations: [{id, label, connected, chosen}]}. */
  destinations(eventId) {
    return this.call("destinations.get", { eventId });
  }
  /** Offline mode went off: send what waited. */
  onResume(fn) {
    this.handle("netmode.resume", async () => {
      if (this.init?.host) this.init.host.offline = false;
      await fn();
    });
  }
  /** The browser came back from authLoopback: fn({state, code, query, _caller}) → {ok, message, to}. */
  onAuthCallback(fn) {
    this.handle("auth.callback", fn);
  }
  /** Once, after the host handed over the built-in predecessor's data (it is in KV now). */
  onAdopted(fn) {
    this.handle("migrate.adopted", fn);
  }
  /** Offline mode as the host last said. */
  get offline() {
    return !!this.init?.host?.offline;
  }

  // ---- timer helper ----

  /** timer: { connect(p), disconnect(), setFrequencies(list), startDetection(p), endDetection() } */
  serveTimer(info, timer) {
    this.provide("timer", info);
    this.handle("timer.connect", async (p) => (await timer.connect(p ?? {})) ?? {});
    this.handle("timer.disconnect", async () => (await timer.disconnect()) ?? {});
    this.handle("timer.setFrequencies", async (p) => (await timer.setFrequencies(p?.frequencies ?? [])) ?? {});
    this.handle("timer.startDetection", async (p) => (await timer.startDetection(p ?? {})) ?? {});
    this.handle("timer.endDetection", async () => (await timer.endDetection()) ?? {});
  }
  detection({ seat, frequencyMHz = 0, peak = 0, time = new Date().toISOString(), ...extra }) {
    return this.call("timer.detection", { seat, frequencyMHz, peak, time, ...extra });
  }
  timerStatus(status) {
    return this.call("timer.status", status);
  }

  // ---- run loop ----

  /** Serve the host until stdin closes. */
  run() {
    if (!this._output) {
      const realWrite = process.stdout.write.bind(process.stdout);
      this._output = { write: realWrite };
      // Protect the protocol stream from stray output.
      process.stdout.write = (...args) => process.stderr.write(...args);
      console.log = console.error;
      console.info = console.error;
      console.debug = console.error;
    }
    const rl = createInterface({ input: this._input, crlfDelay: Infinity });
    rl.on("line", (line) => {
      line = line.trim();
      if (!line) return;
      let msg;
      try {
        msg = JSON.parse(line);
      } catch (e) {
        process.stderr.write(`fpvracepits: bad message from host: ${e}\n`);
        return;
      }
      this._receive(msg);
    });
    return new Promise((resolve) => {
      rl.on("close", () => {
        this.closed = true;
        for (const [, p] of this._pending) {
          clearTimeout(p.timer);
          p.reject(new RPCError(ErrorCodes.Unavailable, "connection closed"));
        }
        this._pending.clear();
        resolve();
      });
    });
  }

  _send(msg) {
    if (!this._output) throw new RPCError(ErrorCodes.Unavailable, "not running (call run() first)");
    this._output.write(JSON.stringify(msg) + "\n");
  }

  _receive(msg) {
    if (msg.method === undefined) {
      const p = this._pending.get(msg.id);
      if (!p) return;
      this._pending.delete(msg.id);
      clearTimeout(p.timer);
      if (msg.error) p.reject(new RPCError(msg.error.code, msg.error.message, msg.error.data));
      else p.resolve(msg.result);
      return;
    }
    if (msg.id !== undefined && msg.id !== null) {
      this._serveRequest(msg);
    } else if (msg.method !== "$/cancel") {
      // Ordered delivery: chain notifications.
      this._queue = this._queue.then(() => this._notification(msg)).catch((e) => {
        process.stderr.write(`fpvracepits: ${e?.stack ?? e}\n`);
      });
    }
  }

  async _serveRequest(msg) {
    try {
      const result = await this._invoke(msg.method, msg.params);
      this._send({ jsonrpc: "2.0", id: msg.id, result: result ?? {} });
    } catch (e) {
      const error = e instanceof RPCError ? e.toJSON() : { code: ErrorCodes.InternalError, message: String(e?.message ?? e) };
      if (!(e instanceof RPCError)) process.stderr.write(`${e?.stack ?? e}\n`);
      this._send({ jsonrpc: "2.0", id: msg.id, error });
    }
  }

  async _invoke(method, params) {
    switch (method) {
      case "initialize":
        return this._initialize(params ?? {});
      case "ping":
        return {};
      case "shutdown":
        if (this._onShutdown) await this._onShutdown();
        return {};
    }
    const fn = this._handlers.get(method);
    if (!fn) throw new RPCError(ErrorCodes.MethodNotFound, `method not found: ${method}`);
    return fn(params);
  }

  async _initialize(params) {
    const major = String(params.protocolVersion ?? "").split(".")[0];
    if (major !== String(PROTOCOL_MAJOR)) {
      throw new RPCError(ErrorCodes.Incompatible, `plugin speaks ${PROTOCOL_VERSION}, host offered ${params.protocolVersion}`);
    }
    this.init = params;
    this.settings = params.settings ?? {};
    if (this._onInit) await this._onInit(params);
    return { protocolVersion: PROTOCOL_VERSION, capabilities: this._caps, subscribe: this._subscribe };
  }

  async _notification(msg) {
    const params = msg.params ?? {};
    switch (msg.method) {
      case "event":
        for (const [pattern, fn] of this._events) {
          if (matchTopic(pattern, params.topic ?? "")) await fn(params);
        }
        return;
      case "initialized":
        if (this._onReady) Promise.resolve().then(() => this._onReady()).catch((e) => process.stderr.write(`${e}\n`));
        return;
      case "settings.changed":
        this.settings = params.settings ?? {};
        if (this._onSettings) await this._onSettings(this.settings);
        return;
      default: {
        const fn = this._handlers.get(msg.method);
        if (fn) await fn(params);
      }
    }
  }
}
