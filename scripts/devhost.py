#!/usr/bin/env python3
"""A stand-in for fpv-race-pits: run a plugin on your own computer, send it race events, call its actions and its
AI tools, and see everything it says back — no app, no timer, no drones needed.

  python3 scripts/devhost.py plugins/lap-ticker --race                  # a simulated 4-pilot heat
  python3 scripts/devhost.py plugins/lap-ticker --action snapshot
  python3 scripts/devhost.py plugins/race-stats --race --tool fastest_laps='{"limit": 3}'
  python3 scripts/devhost.py plugins/my-timer --timer 5                  # connect, detect for 5 s, stop
  python3 scripts/devhost.py plugins/my-voice --speak "Pilots, arm your quads"
  python3 scripts/devhost.py plugins/x --event race.result=@my-result.json --settings '{"onlyFinals": true}'
  python3 scripts/devhost.py plugins/x --check                           # the smoke test CI runs

It speaks protocol 1.2 over stdin/stdout exactly like the app, and enforces what the app enforces: permissions,
networkHosts, declared feeds and publish topics. Storage (kv.*) lives in memory; net.fetch is refused unless you
pass --allow-network (then it really fetches, still only from networkHosts). REST calls with the plugin's own
token (apiScopes) need the real app: load the folder there (docs/testing.md).
Exit status 0 when the plugin behaved, 1 when it broke the protocol, crashed or was refused something.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frplib as L  # noqa: E402

PROTOCOL = "1.2"
HOST_VERSION = "2.0.0"
GOOS = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}.get(platform.system(), "linux")
GOARCH = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"

# ---- sample data: what the app would send ------------------------------------------------------------------------

EVENT_ID = "6f1d2c3b-4a5e-4f60-8a7b-9c0d1e2f3a4b"
ROUND_ID = "0b7c4e1a-2d3f-4a5b-8c6d-7e8f9a0b1c2d"
CLASS_ID = "3e2d1c0b-9a8f-4e7d-8c6b-5a4f3e2d1c0b"
RACE_ID = "c0ffee00-1234-4abc-8def-0123456789ab"
PILOTS = [
    {"id": "11111111-1111-4111-8111-111111111111", "name": "Zippy", "clubName": "Sample FPV Club", "country": "AU"},
    {"id": "22222222-2222-4222-8222-222222222222", "name": "Mosquito", "clubName": "Sample FPV Club", "country": "AU"},
    {"id": "33333333-3333-4333-8333-333333333333", "name": "Turbo", "clubName": "Sample FPV Club", "country": "NZ"},
    {"id": "44444444-4444-4444-8444-444444444444", "name": "Blade", "clubName": "Sample FPV Club", "country": "AU"},
]
LAP_TIMES = {  # ms, lap 1..3 per pilot (lap 0 is the holeshot)
    "Zippy": [21430, 20980, 21120], "Mosquito": [22010, 21550, 20870],
    "Turbo": [23300, 22410, 22050], "Blade": [21990, 22870, 21760],
}
FREQS = [5658, 5695, 5732, 5769]
FREQUENCIES = [{"seat": i, "frequencyMHz": f, "band": "R", "channel": i + 1, "pilotId": PILOTS[i]["id"]}
               for i, f in enumerate(FREQS)]  # what timer.setFrequencies carries (protocol Frequency)


def _now(offset_ms: int = 0) -> str:
    t = time.time() + offset_ms / 1000
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int((t % 1) * 1000):03d}Z"


def race_summary() -> Dict[str, Any]:
    return {"id": RACE_ID, "eventId": EVENT_ID, "roundId": ROUND_ID, "classId": CLASS_ID, "name": "Heat 3",
            "roundName": "Qualifying 1", "className": "Open", "raceType": "qualifying", "status": "staged",
            "seats": [{"seat": i, "pilotId": p["id"], "pilot": p, "frequencyMHz": FREQS[i]} for i, p in enumerate(PILOTS)]}


def results(confirmed: bool) -> Dict[str, Any]:
    order = sorted(PILOTS, key=lambda p: sum(LAP_TIMES[p["name"]]))
    rows = []
    for pos, p in enumerate(order, 1):
        laps = LAP_TIMES[p["name"]]
        rows.append({"eventId": EVENT_ID, "raceId": RACE_ID, "roundId": ROUND_ID, "classId": CLASS_ID, "pilotId": p["id"],
                     "position": pos, "points": max(0, 5 - pos), "valid": True, "dnf": False, "timeMs": sum(laps),
                     "lapsFinished": len(laps), "bestLapMs": min(laps), "status": "finished", "pilot": p})
    return {"raceId": RACE_ID, "status": "confirmed" if confirmed else "review", "confirmed": confirmed, "results": rows,
            "resultLine": " · ".join(f"{r['position']}. {r['pilot']['name']}" for r in rows)}


def state(phase: str, prev: str, rev: int) -> Dict[str, Any]:
    return {"raceId": RACE_ID, "phase": phase, "previousPhase": prev, "revision": rev}


def simulated_race() -> List[Dict[str, Any]]:
    """The bus messages of one heat, in order: staged, start, laps, results, confirmed."""
    msgs: List[Dict[str, Any]] = [{"topic": "heat.staged", "data": {"raceId": RACE_ID, "race": race_summary()}}]
    phases = ["loaded", "staged", "armed", "countdown", "running"]
    for i in range(1, len(phases)):
        msgs.append({"topic": "race.state", "data": state(phases[i], phases[i - 1], i)})
    best: Dict[str, int] = {}
    event_best = 10 ** 9
    passes = []
    for p in PILOTS:
        t = 1200 + PILOTS.index(p) * 180
        passes.append((t, p, 0, t))
        for n, ms in enumerate(LAP_TIMES[p["name"]], 1):
            t += ms
            passes.append((t, p, n, ms))
    passes.sort(key=lambda x: x[0])
    done: Dict[str, int] = {}
    for t, p, n, ms in passes:
        hole = n == 0
        pb = not hole and ms < best.get(p["id"], 10 ** 9)
        eb = not hole and ms < event_best
        if pb:
            best[p["id"]] = ms
        if eb:
            event_best = ms
        done[p["id"]] = n
        position = 1 + sum(1 for q in PILOTS if done.get(q["id"], -1) > n)
        lap = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{p['id']}/{n}")), "raceId": RACE_ID, "pilotId": p["id"],
               "detectionId": str(uuid.uuid5(uuid.NAMESPACE_URL, f"d{p['id']}/{n}")), "number": n, "lengthMs": ms,
               "valid": True, "isHoleshot": hole, "isPersonalBest": pb, "isEventBest": eb, "isRaceBest": eb}
        msgs.append({"topic": "race.lap", "data": {"raceId": RACE_ID, "pilotId": p["id"], "lap": lap, "position": position,
                                                    "isPersonalBest": pb, "isEventBest": eb, "lapsRemaining": 3 - n,
                                                    "pilot": p}})
    for i, ph in enumerate(["finishing", "review"]):
        msgs.append({"topic": "race.state", "data": state(ph, "running" if i == 0 else "finishing", 6 + i)})
    msgs.append({"topic": "race.result", "data": results(False)})
    msgs.append({"topic": "race.state", "data": state("confirmed", "review", 8)})
    msgs.append({"topic": "race.result", "data": results(True)})
    msgs.append({"topic": "standings.updated", "data": {"eventId": EVENT_ID, "classId": CLASS_ID}})
    return msgs


SAMPLE_EVENTS = {m["topic"]: m["data"] for m in reversed(simulated_race())}  # first of each topic
SAMPLE_EVENTS["race.lap"] = next(m["data"] for m in simulated_race() if m["topic"] == "race.lap" and m["data"]["lap"]["number"] == 1)

STORE = {
    "listEvents": [{"id": EVENT_ID, "name": "Sample club night", "date": time.strftime("%Y-%m-%d"), "status": "active"}],
    "getEvent": {"id": EVENT_ID, "name": "Sample club night", "date": time.strftime("%Y-%m-%d"), "status": "active",
                 "classes": [{"id": CLASS_ID, "name": "Open"}]},
    "listPilots": PILOTS,
    "getPilot": PILOTS[0],
    "listClubs": [{"id": "club-1", "name": "Sample FPV Club"}],
    "listStages": [{"id": "stage-1", "eventId": EVENT_ID, "name": "Qualifying"}],
    "listRounds": [{"id": ROUND_ID, "eventId": EVENT_ID, "classId": CLASS_ID, "name": "Qualifying 1", "raceType": "qualifying"}],
    "listRaces": [race_summary() | {"status": "confirmed"}],
    "getRace": race_summary() | {"status": "confirmed"},
    "listResults": results(True)["results"],
}


# ---- the host -----------------------------------------------------------------------------------------------------

class Host:
    def __init__(self, folder: str, settings: Optional[Dict[str, Any]] = None, allow_network: bool = False,
                 quiet: bool = False, data_dir: Optional[str] = None):
        self.folder = os.path.abspath(folder)
        self.mf = L.load_json(os.path.join(self.folder, "plugin.json"))
        self.id = self.mf["id"]
        self.allow_network = allow_network
        self.quiet = quiet
        self.granted = list(self.mf.get("permissions") or [])
        self.settings = self._defaults()
        self.settings.update(settings or {})
        self.data_dir = data_dir or tempfile.mkdtemp(prefix="frp-devhost-")
        self._own_data = data_dir is None
        self.problems: List[str] = []
        self.log_lines: List[Dict[str, Any]] = []
        self.published: List[Dict[str, Any]] = []
        self.calls: Dict[str, int] = {}
        self.kv: Dict[tuple, Dict[str, Any]] = {}
        self.subs: List[str] = list(self.mf.get("subscribe") or [])
        self.detections: List[Dict[str, Any]] = []
        self.proc: Optional[subprocess.Popen] = None
        self._pending: Dict[int, "queue.Queue"] = {}
        self._next = 1
        self._seq = 1000
        self._wlock = threading.Lock()
        self.exited = threading.Event()
        self.shutting_down = False
        self.temp_bin: Optional[str] = None
        self.print_results = True  # --quiet still prints what actions and tools answer

    # -- output
    def say(self, msg: str) -> None:
        if not self.quiet:
            print(msg, flush=True)

    def problem(self, msg: str) -> None:
        self.problems.append(msg)
        self.say(f"  ✗ {msg}")

    # -- settings defaults from the schema
    def _defaults(self) -> Dict[str, Any]:
        out = {}
        for k, s in (((self.mf.get("settings") or {}).get("properties")) or {}).items():
            if isinstance(s, dict) and "default" in s:
                out[k] = s["default"]
        return out

    # -- start
    def command(self) -> List[str]:
        cmds = L.entry_commands(self.mf)
        c = None
        for k in (f"{GOOS}-{GOARCH}", GOOS, "default"):
            if k in cmds:
                c = cmds[k]
                break
        if c is None:
            raise RuntimeError(f"plugin.json has no entry.run for {GOOS}-{GOARCH} (or default)")

        def expand(s: str) -> str:
            return s.replace("${pluginDir}", self.folder).replace("${dataDir}", self.data_dir).replace(
                "${os}", GOOS).replace("${arch}", GOARCH)

        prog = expand(c["command"])
        args = [expand(a) for a in c["args"] + list((self.mf.get("entry") or {}).get("args") or [])]
        if L.is_go_plugin(self.folder, self.mf) and L.go_binary_name(self.mf):
            built = os.path.join(self.folder, prog) if not os.path.isabs(prog) else prog
            if not os.path.isfile(built):
                if not shutil.which("go"):
                    raise FileNotFoundError("go (to build this Go plugin)")
                tmp = tempfile.mkdtemp(prefix="frp-devhost-bin-")
                out = os.path.join(tmp, os.path.basename(prog))
                self.say(f"→ go build ({os.path.basename(prog)})")
                subprocess.run(["go", "build", "-o", out, "."], cwd=self.folder, check=True,
                               env=dict(os.environ, GOTOOLCHAIN="local", GOFLAGS="-mod=mod", CGO_ENABLED="0"))
                self.temp_bin = tmp
                return [out] + args
            return [built] + args
        if not os.path.isabs(prog) and ("/" in prog or "\\" in prog or os.path.isfile(os.path.join(self.folder, prog))):
            return [os.path.join(self.folder, prog)] + args
        if shutil.which(prog) is None:
            if prog in ("python3", "python"):
                return [sys.executable] + args
            raise FileNotFoundError(prog)
        return [prog] + args

    def start(self) -> None:
        cmd = self.command()
        keep = ["PATH", "HOME", "USERPROFILE", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "SystemRoot",
                "COMSPEC", "PATHEXT", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "GOCACHE", "GOPATH"]
        env = {k: v for k, v in os.environ.items() if k in keep}
        env.update(FRP_PLUGIN_ID=self.id, FRP_PLUGIN_DIR=self.folder, FRP_DATA_DIR=self.data_dir,
                   FRP_HOST_VERSION=HOST_VERSION, FRP_API_URL="", PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
        self.say(f"→ start {' '.join(os.path.basename(cmd[0]) if i == 0 else a for i, a in enumerate(cmd))}  (data folder {self.data_dir})")
        self.proc = subprocess.Popen(cmd, cwd=self.folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, bufsize=0)
        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()

    # -- wire
    def _write(self, msg: Dict[str, Any]) -> None:
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        with self._wlock:
            try:
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
            except (BrokenPipeError, OSError):
                pass

    def request(self, method: str, params: Any = None, timeout: float = 30.0) -> Any:
        i = self._next
        self._next += 1
        q: "queue.Queue" = queue.Queue()
        self._pending[i] = q
        msg = {"jsonrpc": "2.0", "id": i, "method": method}
        if params is not None:
            msg["params"] = params
        self._write(msg)
        deadline = time.time() + timeout
        while True:
            try:
                resp = q.get(timeout=0.1)
                break
            except queue.Empty:
                if self.exited.is_set():
                    raise RuntimeError(f"the plugin exited before answering {method}")
                if time.time() > deadline:
                    raise TimeoutError(f"no answer to {method} within {timeout:.0f} s")
        if "error" in resp:
            e = resp["error"] or {}
            raise RPCFailure(e.get("code"), e.get("message"), e.get("data"))
        return resp.get("result")

    def notify(self, method: str, params: Any = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._write(msg)

    def _read_stdout(self) -> None:
        for raw in self.proc.stdout:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                self.problem(f"printed to stdout, which is only for the protocol: {line[:160]!r} (log to stderr or use log)")
                continue
            if "method" not in msg:
                q = self._pending.pop(msg.get("id"), None)
                if q:
                    q.put(msg)
                continue
            try:
                result = self._serve(msg["method"], msg.get("params") or {})
                if "id" in msg and msg["id"] is not None:
                    self._write({"jsonrpc": "2.0", "id": msg["id"], "result": {} if result is None else result})
            except RPCFailure as e:
                if "id" in msg and msg["id"] is not None:
                    err = {"code": e.code, "message": e.message}
                    if e.data is not None:
                        err["data"] = e.data
                    self._write({"jsonrpc": "2.0", "id": msg["id"], "error": err})
        self.proc.wait()
        self.exited.set()
        if not self.shutting_down:
            self.problem(f"the plugin exited by itself (status {self.proc.returncode})")

    def _read_stderr(self) -> None:
        for raw in self.proc.stderr:
            line = raw.decode("utf-8", errors="replace").rstrip()
            if line:
                self.say(f"  [stderr] {line}")

    # -- plugin → host
    def deny(self, why: str) -> None:
        self.problem(f"refused: {why}")
        raise RPCFailure(-32000, f"permission denied: {why}")

    def _serve(self, method: str, p: Dict[str, Any]) -> Any:
        self.calls[method] = self.calls.get(method, 0) + 1
        caps = self.mf.get("capabilities") or []
        if method == "log":
            lvl = p.get("level", "info")
            self.log_lines.append(p)
            fields = f"  {json.dumps(p['fields'], ensure_ascii=False)}" if p.get("fields") else ""
            self.say(f"  [{lvl}] {p.get('message', '')}{fields}")
            return {}
        if method == "bus.publish":
            topic = str(p.get("topic", ""))
            ok = topic.startswith(f"plugin.{self.id}.") or any(L_match(pat, topic) for pat in self.mf.get("publish") or [])
            if not ok:
                self.deny(f"bus.publish to {topic}: a plugin publishes under plugin.{self.id}.* (or a topic in plugin.json publish)")
            self._seq += 1
            self.published.append(p)
            self.say(f"  bus.publish {topic} {_short(p.get('data'))}")
            return {"seq": self._seq}
        if method == "bus.subscribe":
            self.subs += list(p.get("topics") or [])
            return {"topics": self.subs}
        if method == "bus.unsubscribe":
            self.subs = [s for s in self.subs if s not in (p.get("topics") or [])]
            return {"topics": self.subs}
        if method == "settings.get":
            return self.settings
        if method == "settings.set":
            self.settings.update(p.get("values") or {})
            return self.settings
        if method == "ui.notify":
            if "notifications" not in self.granted:
                self.deny("ui.notify needs the \"notifications\" permission")
            self.say(f"  🔔 [{p.get('level', 'info')}] {p.get('title') or ''} {p.get('message', '')}".rstrip())
            return {"id": str(uuid.uuid4())}
        if method == "feeds.publish":
            feeds = [f.get("id") for f in ((self.mf.get("contributes") or {}).get("feeds") or [])]
            if p.get("feed") not in feeds:
                self.deny(f"feeds.publish {p.get('feed')!r}: declare it in contributes.feeds")
            if len(json.dumps(p.get("data"))) > 256 << 10:
                raise RPCFailure(-32602, "feed data is larger than 256 KB")
            self.say(f"  feed {p.get('feed')} = {_short(p.get('data'))}")
            return {}
        if method == "net.fetch":
            return self._fetch(p)
        if method.startswith("store."):
            if "store.read" not in self.granted:
                self.deny(f"{method} needs the \"store.read\" permission")
            op = method[len("store."):]
            if op not in STORE:
                raise RPCFailure(-32601, f"method not found: {method}")
            self.say(f"  {method} {_short(p) if p else ''}")
            return STORE[op]
        if method.startswith("kv."):
            return self._kv(method, p)
        if method in ("ui.registerPanel", "ui.unregisterPanel"):
            if "ui" not in caps:
                self.deny(f"{method} needs the \"ui\" capability")
            return {}
        if method == "timer.detection":
            if "timer" not in caps:
                self.deny("timer.detection needs the \"timer\" capability")
            self.detections.append(p)
            self.say(f"  ⏱  detection seat {p.get('seat')} {p.get('frequencyMHz', '')} MHz peak {p.get('peak', '')}")
            return {}
        if method == "timer.status":
            self.say(f"  timer.status {_short(p)}")
            return {}
        if method in ("sync.report", "health.report"):
            self.say(f"  {method} {_short(p)}")
            return {}
        if method == "ui.setState":
            self.say(f"  ui.setState {_short(p)}")
            return p
        if method == "destinations.get":
            ds = [{"id": d.get("id"), "label": d.get("name"), "connected": True, "chosen": True}
                  for d in ((self.mf.get("contributes") or {}).get("destinations") or [])]
            return {"eventId": p.get("eventId"), "destinations": ds}
        if method == "auth.loopback":
            return {"callbackUrl": "http://127.0.0.1:8055/auth/callback", "state": uuid.uuid4().hex, "expiresAt": _now(900000)}
        if method == "api.refresh":
            raise RPCFailure(-32001, "devhost has no REST API: test apiScopes in the app (docs/testing.md)")
        if method == "video.result":
            return {}
        raise RPCFailure(-32601, f"method not found: {method}")

    def _fetch(self, p: Dict[str, Any]) -> Any:
        from urllib.parse import urlparse
        if "network" not in self.granted:
            self.deny("net.fetch needs the \"network\" permission")
        u = urlparse(str(p.get("url", "")))
        if u.scheme not in ("http", "https"):
            raise RPCFailure(-32602, "net.fetch: only http(s)")
        host = (u.hostname or "").lower()
        hp = f"{host}:{u.port}" if u.port else host
        allowed = False
        for h in self.mf.get("networkHosts") or []:
            h = h.lower()
            if h == host or h == hp or (h.startswith("*.") and host.endswith(h[1:])):
                allowed = True
        if not allowed:
            self.deny(f"net.fetch to {host}: it isn't in networkHosts")
        self.say(f"  net.fetch {p.get('method', 'GET')} {p.get('url')}")
        if not self.allow_network:
            raise RPCFailure(-32006, "devhost doesn't go online unless you pass --allow-network")
        body = p.get("body")
        data = body.encode("utf-8") if isinstance(body, str) else None
        if p.get("bodyBase64"):
            import base64
            data = base64.b64decode(p["bodyBase64"])
        req = urllib.request.Request(p["url"], data=data, method=p.get("method", "GET"),
                                     headers={k: v for k, v in (p.get("headers") or {}).items()
                                              if k.lower() not in ("host", "cookie", "connection", "content-length")})
        try:
            with urllib.request.urlopen(req, timeout=(p.get("timeoutMs") or 30000) / 1000) as resp:
                raw = resp.read(4 << 20)
                status, headers = resp.status, dict(resp.headers)
        except urllib.error.HTTPError as e:
            raw, status, headers = e.read(4 << 20), e.code, dict(e.headers)
        headers.pop("Set-Cookie", None)
        try:
            return {"status": status, "headers": headers, "body": raw.decode("utf-8")}
        except UnicodeDecodeError:
            import base64
            return {"status": status, "headers": headers, "bodyBase64": base64.b64encode(raw).decode()}

    def _kv(self, method: str, p: Dict[str, Any]) -> Any:
        coll, did, ev = p.get("collection"), p.get("id"), p.get("eventId") or ""
        key = (coll, ev, did)
        if method == "kv.get":
            d = self.kv.get(key)
            if not d:
                raise RPCFailure(-32004, f"not found: {coll}/{did}")
            return d
        if method == "kv.put":
            cur = self.kv.get(key)
            want = p.get("version")
            if want is not None and ((want == 0 and cur) or (want and (not cur or cur["version"] != want))):
                raise RPCFailure(-32009, "version conflict", {"version": cur["version"] if cur else 0})
            v = (cur["version"] if cur else 0) + 1
            self.kv[key] = {"collection": coll, "id": did, "eventId": ev or None, "version": v, "updatedAt": _now(), "data": p.get("data")}
            self.say(f"  kv.put {coll}/{did} v{v}")
            return {"version": v}
        if method == "kv.delete":
            self.kv.pop(key, None)
            return {}
        if method == "kv.list":
            docs = sorted((d for (c, e, _), d in self.kv.items() if c == coll and e == ev), key=lambda d: d["id"])
            after = p.get("after")
            if after:
                docs = [d for d in docs if d["id"] > after]
            limit = min(int(p.get("limit") or 500), 500)
            return {"docs": docs[:limit], **({"next": docs[limit - 1]["id"]} if len(docs) > limit else {})}
        raise RPCFailure(-32601, f"method not found: {method}")

    # -- host → plugin
    def initialize(self) -> Dict[str, Any]:
        params = {
            "protocolVersion": PROTOCOL,
            "host": {"name": "fpv-race-pits devhost", "version": HOST_VERSION, "os": GOOS, "arch": GOARCH, "apiUrl": "",
                     "demo": True, "offline": False, "clubLanguage": "en"},
            "plugin": {"id": self.id, "version": self.mf.get("version"), "dir": self.folder, "dataDir": self.data_dir},
            "transport": "stdio", "permissions": self.granted, "settings": self.settings, "locale": "en",
        }
        res = self.request("initialize", params, timeout=15)
        ver = str((res or {}).get("protocolVersion", ""))
        if ver.split(".")[0] != "1":
            self.problem(f"initialize answered protocolVersion {ver!r}; it must be 1.x")
        declared = set(self.mf.get("capabilities") or [])
        for cap in ((res or {}).get("capabilities") or {}):
            if cap not in declared:
                self.problem(f"it provides {cap!r} at run time, but plugin.json capabilities doesn't list it (the app refuses that)")
        reported = (res or {}).get("capabilities") or {}
        for cap in declared & {"timer", "race-format", "voice", "ai", "video-processor"}:
            if cap not in reported:
                self.problem(f"plugin.json declares {cap!r} but initialize didn't report it (with its details): the app won't use it")
        for s in (res or {}).get("subscribe") or []:
            if s not in self.subs:
                self.subs.append(s)
        self.say(f"→ initialize: ok (protocol {ver}; capabilities {', '.join((res or {}).get('capabilities') or {}) or 'none'}; "
                 f"listens to {', '.join(self.subs) or 'nothing'})")
        self.notify("initialized")
        return res or {}

    def event(self, topic: str, data: Any) -> bool:
        if not any(L_match(s, topic) for s in self.subs):
            return False
        self._seq += 1
        self.say(f"→ event {topic} {_describe(topic, data)}")
        self.notify("event", {"seq": self._seq, "time": _now(), "topic": topic, "eventId": EVENT_ID, "data": data})
        return True

    def caller(self) -> Dict[str, Any]:
        return {"lang": "en", "role": "director", "origin": "devhost", "port": 8055}

    def action(self, name: str, params: Optional[Dict[str, Any]] = None) -> Any:
        names = [a.get("name") for a in self.mf.get("actions") or []]
        if name not in names:
            raise SystemExit(f"{name!r} isn't one of its actions ({', '.join(names) or 'none'})")
        params = dict(params or {})
        params["_caller"] = self.caller()
        self.say(f"→ action {name} {_short({k: v for k, v in params.items() if k != '_caller'})}")
        res = self.request(f"action.{name}", params)
        if self.quiet and self.print_results:
            print(json.dumps(res, ensure_ascii=False), flush=True)
        else:
            self.say(f"  ← {json.dumps(res, ensure_ascii=False, indent=2)}")
        return res

    def tool(self, name: str, params: Optional[Dict[str, Any]] = None) -> Any:
        tools = {t.get("name"): t for t in ((self.mf.get("contributes") or {}).get("tools") or [])}
        if name not in tools:
            raise SystemExit(f"{name!r} isn't one of its tools ({', '.join(tools) or 'none'})")
        short = self.id.split(".")[-1]
        self.say(f"→ AI tool {short}__{name} (runs action {tools[name]['action']})")
        return self.action(tools[name]["action"], params)

    def shutdown(self) -> None:
        self.shutting_down = True
        if self.exited.is_set():
            return
        try:
            self.request("shutdown", {"reason": "exit"}, timeout=5)
        except Exception as e:
            self.problem(f"shutdown: {e}")
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        if not self.exited.wait(5):
            self.problem("it didn't exit within 5 s of shutdown (the app kills it)")
            self.proc.kill()
            self.exited.wait(2)
        self.say("→ shutdown: ok" if self.proc.returncode in (0, None) or self.proc.returncode == 0 else
                 f"→ shutdown: exited with status {self.proc.returncode}")

    def cleanup(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        if self.proc:
            self.exited.wait(2)
            for pipe in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                try:
                    pipe.close()
                except (OSError, ValueError):
                    pass
        if self._own_data:
            shutil.rmtree(self.data_dir, ignore_errors=True)
        if self.temp_bin:
            shutil.rmtree(self.temp_bin, ignore_errors=True)


class RPCFailure(Exception):
    def __init__(self, code: Any, message: Any, data: Any = None):
        super().__init__(f"{message} ({code})")
        self.code, self.message, self.data = code, message, data


def L_match(pattern: str, topic: str) -> bool:
    if pattern == "*":
        return True
    if pattern.endswith("*"):
        prefix = pattern[:-1]
        return topic.startswith(prefix) and len(topic) > len(prefix)
    return pattern == topic


def _short(v: Any, n: int = 140) -> str:
    s = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    return s if len(s) <= n else s[: n - 1] + "…"


def _describe(topic: str, d: Any) -> str:
    try:
        if topic == "race.lap":
            lap = d["lap"]
            return f"({d['pilot']['name']} {'holeshot' if lap['isHoleshot'] else 'lap ' + str(lap['number'])} {lap['lengthMs'] / 1000:.2f}s{' PB' if d.get('isPersonalBest') else ''})"
        if topic == "race.state":
            return f"({d['previousPhase']} → {d['phase']})"
        if topic == "race.result":
            return f"({'confirmed' if d['confirmed'] else 'in review'}: {d['resultLine']})"
        if topic == "heat.staged":
            return f"({d['race']['name']}: {', '.join(s['pilot']['name'] for s in d['race']['seats'])})"
    except (KeyError, TypeError):
        pass
    return _short(d, 100)


def _arg_json(s: Optional[str]) -> Any:
    if s is None or s == "":
        return None
    if s.startswith("@"):
        return L.load_json(s[1:])
    return json.loads(s)


def _split(spec: str):
    name, _, rest = spec.partition("=")
    return name, _arg_json(rest) if rest else None


def sample_params(mf: Dict[str, Any], action: Optional[str]) -> Dict[str, Any]:
    """Values for an action's required params, from its paramsSchema (defaults, else plausible samples)."""
    a = next((x for x in mf.get("actions") or [] if x.get("name") == action), {})
    schema = a.get("paramsSchema") or {}
    out: Dict[str, Any] = {}
    for k in schema.get("required") or []:
        prop = (schema.get("properties") or {}).get(k) or {}
        if "default" in prop:
            out[k] = prop["default"]
        elif prop.get("enum"):
            out[k] = prop["enum"][0]
        elif prop.get("type") in ("integer", "number"):
            out[k] = prop.get("minimum", 1)
        elif prop.get("type") == "boolean":
            out[k] = False
        elif prop.get("type") == "array":
            out[k] = []
        elif prop.get("type") == "object":
            out[k] = {}
        else:
            low = k.lower()
            out[k] = (PILOTS[0]["name"] if "pilot" in low else RACE_ID if "race" in low else
                      EVENT_ID if "event" in low else "example")
    return out


# ---- the smoke test (CI) ------------------------------------------------------------------------------------------

def smoke(folder: str, quiet: bool = True) -> Dict[str, Any]:
    """Start the plugin, initialize, ping, play a heat to it, call its read-only AI tools, shut it down."""
    h = Host(folder, quiet=quiet)
    h.print_results = not quiet
    try:
        h.start()
    except FileNotFoundError as e:
        return {"ok": True, "skipped": f"{e} isn't installed here"}
    except (RuntimeError, subprocess.CalledProcessError) as e:
        return {"ok": False, "problems": [str(e)]}
    events = 0
    try:
        h.initialize()
        h.request("ping", {}, timeout=10)
        for m in simulated_race():
            if h.event(m["topic"], m["data"]):
                events += 1
        time.sleep(0.3)
        h.request("ping", {}, timeout=15)  # it kept up with the heat
        for t in ((h.mf.get("contributes") or {}).get("tools") or []):
            if t.get("readOnly"):
                try:
                    h.tool(t["name"], sample_params(h.mf, t.get("action")))
                except RPCFailure as e:
                    h.problem(f"its read-only tool {t['name']} failed: {e}")
        if "timer" in (h.mf.get("capabilities") or []):
            h.request("timer.connect", {"role": "primary"}, timeout=15)
            h.request("timer.setFrequencies", {"frequencies": FREQUENCIES}, timeout=15)
            h.request("timer.startDetection", {}, timeout=15)
            time.sleep(1.0)
            h.request("timer.endDetection", {}, timeout=15)
            h.request("timer.disconnect", {}, timeout=15)
        if "voice" in (h.mf.get("capabilities") or []):
            v = h.request("tts.voices", {}, timeout=15)
            if not (v or {}).get("voices"):
                h.problem("tts.voices returned no voices")
            a = h.request("tts.synthesize", {"text": "Pilots, arm your quads", "format": "wav"}, timeout=30)
            if not (a or {}).get("audio") and not (a or {}).get("path"):
                h.problem("tts.synthesize returned no audio")
        h.shutdown()
    except (RPCFailure, TimeoutError, RuntimeError) as e:
        h.problem(str(e))
    finally:
        h.cleanup()
    errors = [l for l in h.log_lines if l.get("level") == "error"]
    summary = f"{events} events delivered, {sum(h.calls.values())} calls from it"
    if errors:
        summary += f", {len(errors)} error log line(s): {errors[0].get('message', '')[:80]}"
    return {"ok": not h.problems, "problems": h.problems, "summary": summary, "calls": h.calls}


# ---- main -----------------------------------------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", help="the plugin folder (with plugin.json)")
    ap.add_argument("--check", action="store_true", help="the smoke test CI runs (start, a heat, read-only tools, stop)")
    ap.add_argument("--race", action="store_true", help="play a simulated heat: staged, start, 4 pilots × 3 laps, results")
    ap.add_argument("--event", action="append", default=[], metavar="TOPIC[=JSON|@FILE]",
                    help=f"send one event (sample data when no JSON: {', '.join(sorted(SAMPLE_EVENTS))})")
    ap.add_argument("--action", action="append", default=[], metavar="NAME[=JSON]", help="run an action")
    ap.add_argument("--tool", action="append", default=[], metavar="NAME[=JSON]", help="run an AI tool (contributes.tools)")
    ap.add_argument("--webhook", action="append", default=[], metavar="ID[=JSON]", help="deliver an inbound webhook")
    ap.add_argument("--timer", type=float, metavar="SECONDS", help="timer plugins: connect, detect for SECONDS, stop")
    ap.add_argument("--speak", metavar="TEXT", help="voice plugins: list voices and synthesize TEXT")
    ap.add_argument("--settings", metavar="JSON|@FILE", help="settings to start with (merged over the defaults)")
    ap.add_argument("--allow-network", action="store_true", help="let net.fetch really fetch (still only networkHosts)")
    ap.add_argument("--wait", type=float, default=0.5, metavar="SECONDS", help="keep it running this long at the end")
    ap.add_argument("--data-dir", help="use this data folder (kept) instead of a temporary one")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    folder = os.path.abspath(args.folder)
    mf = L.load_json(os.path.join(folder, "plugin.json"))
    if L.is_content_only(mf):
        print(f"{mf['id']} is a {mf.get('type', 'content')} plugin: no code runs. Check it with: python3 scripts/validate.py {args.folder}")
        return 0
    if args.check:
        res = smoke(folder, quiet=args.quiet)
        if res.get("skipped"):
            print(f"skipped: {res['skipped']}")
            return 0
        print(("ok: " if res["ok"] else "FAILED: ") + res.get("summary", ""))
        for p in res.get("problems", []):
            print(f"  ✗ {p}")
        return 0 if res["ok"] else 1
    h = Host(folder, settings=_arg_json(args.settings), allow_network=args.allow_network, quiet=args.quiet,
             data_dir=args.data_dir)
    code = 0
    try:
        h.start()
        h.initialize()
        for spec in args.event:
            topic, data = _split(spec)
            if data is None:
                if topic not in SAMPLE_EVENTS:
                    raise SystemExit(f"no sample for {topic}: give one with {topic}='{{…}}' or {topic}=@file.json")
                data = SAMPLE_EVENTS[topic]
            if not h.event(topic, data):
                h.say(f"→ event {topic}: not sent — the plugin doesn't listen to it (plugin.json subscribe)")
        if args.race:
            sent = sum(1 for m in simulated_race() if h.event(m["topic"], m["data"]))
            h.say(f"→ heat played: {sent} events it listens to")
            time.sleep(0.2)
            h.request("ping", {})
        for spec in args.webhook:
            hid, body = _split(spec)
            h.say(f"→ webhook {hid}")
            res = h.request(f"webhook.{hid}", {"method": "POST", "headers": {"Content-Type": "application/json"},
                                               "query": {}, "body": body if body is not None else {}})
            h.say(f"  ← {_short(res, 400)}")
        if args.timer:
            for m, p in (("timer.connect", {"role": "primary"}), ("timer.setFrequencies", {"frequencies": FREQUENCIES}),
                         ("timer.startDetection", {})):
                h.say(f"→ {m}")
                h.request(m, p)
            time.sleep(args.timer)
            h.request("timer.endDetection", {})
            h.request("timer.disconnect", {})
            h.say(f"→ timer: {len(h.detections)} detections in {args.timer:g} s")
        if args.speak:
            v = h.request("tts.voices", {})
            h.say(f"→ tts.voices: {', '.join(x.get('name', x.get('id')) for x in (v or {}).get('voices', []))}")
            a = h.request("tts.synthesize", {"text": args.speak, "format": "wav"}, timeout=60)
            size = len(a.get("audio") or "") * 3 // 4 if a.get("audio") else 0
            h.say(f"→ tts.synthesize: {a.get('format')} {a.get('sampleRate')} Hz, {a.get('durationMs', '?')} ms, "
                  f"{size or a.get('path')} {'bytes' if size else ''}")
        for spec in args.action:
            name, params = _split(spec)
            h.action(name, params)
        for spec in args.tool:
            name, params = _split(spec)
            h.tool(name, params)
        time.sleep(args.wait)
        h.shutdown()
    except (RPCFailure, TimeoutError, RuntimeError, FileNotFoundError, subprocess.CalledProcessError) as e:
        h.problem(str(e))
    except KeyboardInterrupt:
        pass
    finally:
        h.cleanup()
    if h.problems:
        print(f"\n{len(h.problems)} problem(s):")
        for p in h.problems:
            print(f"  ✗ {p}")
        code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
