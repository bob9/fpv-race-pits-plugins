"""fpv-race-pits plugin SDK for Python (single file, standard library only).

Copy this file next to your plugin's main.py. Protocol: JSON-RPC 2.0 over
stdin/stdout, one JSON message per line (docs/plugins/PROTOCOL.md).

    import fpvracepits

    p = fpvracepits.Plugin()

    @p.on_event("race.lap")
    def lap(ev):
        p.log("info", f"lap {ev['data']}")
        p.publish(p.topic("laps"), {"seq": ev["seq"]})

    p.run()

Threading model: a reader thread receives messages; events and other
notifications are delivered in order on one dispatcher thread; host requests
(timer.*, format.generate, ...) each run on their own thread. Calls to the host
(publish, call, ...) block the calling thread until the reply arrives and may
be made from any handler.

print() goes to stderr (shown in the plugin log in the host UI); stdout is
reserved for the protocol.
"""

from __future__ import annotations

import itertools
import json
import os
import queue
import sys
import threading
import traceback
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

PROTOCOL_VERSION = "1.2"
PROTOCOL_MAJOR = 1

# Error codes (PROTOCOL.md §8).
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
PERMISSION_DENIED = -32000
NOT_SUPPORTED = -32001
NOT_INITIALIZED = -32002
TIMEOUT = -32003
NOT_FOUND = -32004
BUSY = -32005
UNAVAILABLE = -32006
INCOMPATIBLE = -32007
CANCELLED = -32008
INVALID_STATE = -32009
HARDWARE_ERROR = -32010


class RPCError(Exception):
    """An error returned by (or to) the host."""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(f"rpc error {code}: {message}")
        self.code = code
        self.message = message
        self.data = data

    def to_json(self) -> Dict[str, Any]:
        e: Dict[str, Any] = {"code": self.code, "message": self.message}
        if self.data is not None:
            e["data"] = self.data
        return e


class APIError(Exception):
    """A refused REST request: status and the problem (RFC 9457) the app answered."""

    def __init__(self, status: int, problem: dict):
        super().__init__(f"{status} {problem.get('code', '')} {problem.get('detail', '')}".strip())
        self.status = status
        self.problem = problem


def match_topic(pattern: str, topic: str) -> bool:
    """'*' matches everything, 'a.*' anything under 'a.', else exact."""
    if pattern == "*":
        return True
    if pattern.endswith("*"):
        prefix = pattern[:-1]
        return topic.startswith(prefix) and len(topic) > len(prefix)
    return pattern == topic


def now_rfc3339() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Plugin:
    def __init__(self) -> None:
        self._handlers: Dict[str, Callable[[Any], Any]] = {}
        self._events: List[tuple] = []
        self._caps: Dict[str, Any] = {}
        self._subscribe: List[str] = []
        self._ids = itertools.count(1)
        self._pending: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._wlock = threading.Lock()
        self._notifications: "queue.Queue[Optional[dict]]" = queue.Queue(maxsize=1024)
        self._on_init: Optional[Callable[[dict], None]] = None
        self._on_ready: Optional[Callable[[], None]] = None
        self._on_shutdown: Optional[Callable[[], None]] = None
        self._on_settings: Optional[Callable[[dict], None]] = None
        self.init: Optional[dict] = None
        self.settings: Dict[str, Any] = {}
        self.ready = threading.Event()
        self.done = threading.Event()
        self._out = None

    # ---- registration --------------------------------------------------

    def provide(self, capability: str, details: Any = None) -> None:
        """Declare a capability (must also be in plugin.json)."""
        self._caps[capability] = details if details is not None else {}

    def on_event(self, pattern: str, fn: Optional[Callable[[dict], None]] = None):
        """Subscribe to a topic pattern. Usable as a decorator."""

        def register(f):
            self._events.append((pattern, f))
            self._subscribe.append(pattern)
            self._caps.setdefault("events", {})
            return f

        return register(fn) if fn else register

    def handle(self, method: str, fn: Optional[Callable[[Any], Any]] = None):
        """Serve a host -> plugin request (e.g. 'format.generate'). Decorator ok."""

        def register(f):
            self._handlers[method] = f
            return f

        return register(fn) if fn else register

    def on_init(self, fn):
        self._on_init = fn
        return fn

    def on_ready(self, fn):
        self._on_ready = fn
        return fn

    def on_shutdown(self, fn):
        self._on_shutdown = fn
        return fn

    def on_settings_changed(self, fn):
        self._on_settings = fn
        return fn

    # ---- host API ------------------------------------------------------

    def call(self, method: str, params: Any = None, timeout: float = 30.0) -> Any:
        rid = str(next(self._ids))
        slot: Dict[str, Any] = {"event": threading.Event()}
        with self._lock:
            self._pending[rid] = slot
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "id": int(rid), "method": method}
        if params is not None:
            msg["params"] = params
        try:
            self._send(msg)
            if not slot["event"].wait(timeout):
                self._send({"jsonrpc": "2.0", "method": "$/cancel", "params": {"id": int(rid)}})
                raise RPCError(TIMEOUT, f"{method}: timed out")
        finally:
            with self._lock:
                self._pending.pop(rid, None)
        resp = slot.get("resp")
        if resp is None:
            raise RPCError(UNAVAILABLE, "connection closed")
        if "error" in resp:
            e = resp["error"]
            raise RPCError(e.get("code", INTERNAL_ERROR), e.get("message", ""), e.get("data"))
        return resp.get("result")

    def notify(self, method: str, params: Any = None) -> None:
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    def publish(self, topic: str, data: Any = None) -> Any:
        return self.call("bus.publish", {"topic": topic, "data": data})

    def subscribe(self, *patterns: str) -> Any:
        return self.call("bus.subscribe", {"topics": list(patterns)})

    def topic(self, name: str) -> str:
        pid = (self.init or {}).get("plugin", {}).get("id", "")
        return f"plugin.{pid}.{name}"

    def log(self, level: str, message: str, **fields: Any) -> None:
        params: Dict[str, Any] = {"level": level, "message": message}
        if fields:
            params["fields"] = fields
        try:
            self.notify("log", params)
        except Exception:
            sys.stderr.write(f"[{level}] {message}\n")

    def set_settings(self, values: dict) -> Any:
        return self.call("settings.set", {"values": values})

    def register_panel(self, panel: dict) -> Any:
        return self.call("ui.registerPanel", panel)

    # ---- 1.1: notifications, feeds, HTTP through fpv-race-pits ----------------

    def notify_user(self, message: str, level: str = "info", title: Optional[str] = None, link: Optional[str] = None) -> Any:
        """A toast in fpv-race-pits (needs the "notifications" permission)."""
        p = {"message": message, "level": level}
        if title:
            p["title"] = title
        if link:
            p["link"] = link
        return self.call("ui.notify", p)

    def publish_feed(self, feed: str, data: Any) -> Any:
        """The latest value of a feed declared in contributes.feeds."""
        return self.call("feeds.publish", {"feed": feed, "data": data})

    def fetch(self, url: str, method: str = "GET", headers: Optional[dict] = None, body: Optional[str] = None) -> dict:
        """HTTP through fpv-race-pits (needs "network" and the host in networkHosts)."""
        return self.call("net.fetch", {"url": url, "method": method, "headers": headers or {}, "body": body or ""})

    # ---- 1.2: REST with the plugin's own token, storage, reports, sign-in -----

    def api(self, method: str, path: str, body: Any = None) -> Any:
        """The fpv-race-pits REST API with the plugin's own token (its plugin.json "apiScopes").

        Returns the decoded JSON. A refused request raises APIError (status, problem); a 401 gets
        a new token (api.refresh) and is tried once more."""
        for attempt in range(2):
            a = getattr(self, "_api", None) or ((self.init or {}).get("host") or {}).get("api")
            if not a or not a.get("url") or not a.get("token"):
                raise APIError(0, {"detail": "no REST access: declare apiScopes in plugin.json"})
            data = None if body is None else json.dumps(body).encode("utf-8")
            req = urllib.request.Request(a["url"].rstrip("/") + "/" + path.lstrip("/"), data=data, method=method)
            req.add_header("Authorization", "Bearer " + a["token"])
            req.add_header("Accept", "application/json")
            if data is not None:
                req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=60) as res:
                    raw = res.read()
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as e:
                raw = e.read()
                if e.code == 401 and attempt == 0:
                    try:
                        self.refresh_api()
                        continue
                    except RPCError:
                        pass
                try:
                    problem = json.loads(raw) if raw else {}
                except ValueError:
                    problem = {"detail": raw.decode("utf-8", "replace")}
                raise APIError(e.code, problem) from None
        return None

    def refresh_api(self) -> dict:
        """A new REST token (the old one stops working)."""
        self._api = self.call("api.refresh", {})
        return self._api

    def kv_get(self, collection: str, id: str, event_id: Optional[str] = None) -> dict:
        """A stored document: {collection, id, eventId, version, updatedAt, data}. Raises RPCError NOT_FOUND."""
        return self.call("kv.get", {"collection": collection, "id": id, "eventId": event_id or ""})

    def kv_put(self, collection: str, id: str, data: Any, event_id: Optional[str] = None, version: Optional[int] = None) -> int:
        """Store a document (event_id: deleted with the event; version 0: must not exist yet). Returns its version."""
        p = {"collection": collection, "id": id, "eventId": event_id or "", "data": data}
        if version is not None:
            p["version"] = version
        return self.call("kv.put", p)["version"]

    def kv_delete(self, collection: str, id: str, event_id: Optional[str] = None, version: Optional[int] = None) -> None:
        p = {"collection": collection, "id": id, "eventId": event_id or ""}
        if version is not None:
            p["version"] = version
        self.call("kv.delete", p)

    def kv_list(self, collection: str, event_id: Optional[str] = None) -> List[dict]:
        out: List[dict] = []
        after = ""
        while True:
            page = self.call("kv.list", {"collection": collection, "eventId": event_id or "", "after": after})
            out.extend(page.get("docs") or [])
            if not page.get("next"):
                return out
            after = page["next"]

    def report_sync(self, **report: Any) -> Any:
        """name, connected, waiting, lastSyncAt, state (synced|sending|waiting|problem|not-connected), summary, destinations."""
        return self.call("sync.report", report)

    def report_health(self, items: List[dict]) -> Any:
        """[{key, name, state: ok|warn|error|off, detail, href}] — kept 2 minutes."""
        return self.call("health.report", {"items": items})

    def auth_loopback(self, label: str, port: int = 0) -> dict:
        """Start a sign-in that comes back to this computer: {callbackUrl, state}. port: the action's _caller.port."""
        return self.call("auth.loopback", {"label": label, "port": port})

    def set_ui_state(self, **values: Any) -> Any:
        """Values the app's screens read (slot and command "when"s); None removes a key."""
        return self.call("ui.setState", values)

    def destinations(self, event_id: str) -> dict:
        """Where an event's results go: {destinations: [{id, label, connected, chosen}]}."""
        return self.call("destinations.get", {"eventId": event_id})

    def on_resume(self, fn):
        """Offline mode went off: send what waited."""
        def wrapped(_params):
            host = (self.init or {}).get("host")
            if host is not None:
                host["offline"] = False
            return fn()
        self.handle("netmode.resume", wrapped)
        return fn

    def on_auth_callback(self, fn):
        """fn({state, code, query, _caller}) -> {ok, message, to}: the browser came back from auth_loopback."""
        self.handle("auth.callback", fn)
        return fn

    def on_adopted(self, fn):
        """Once, after the host handed over the built-in predecessor's data (it is in KV now)."""
        self.handle("migrate.adopted", fn)
        return fn

    @property
    def offline(self) -> bool:
        """Offline mode as the host last said."""
        return bool(((self.init or {}).get("host") or {}).get("offline"))

    # ---- timer helper --------------------------------------------------

    def serve_timer(self, info: dict, timer: Any) -> None:
        """Route timer.* requests to an object with connect(params),
        disconnect(), set_frequencies(list), start_detection(params),
        end_detection()."""
        self.provide("timer", info)
        self.handle("timer.connect", lambda p: timer.connect(p or {}) or {})
        self.handle("timer.disconnect", lambda p: timer.disconnect() or {})
        self.handle("timer.setFrequencies", lambda p: timer.set_frequencies((p or {}).get("frequencies", [])) or {})
        self.handle("timer.startDetection", lambda p: timer.start_detection(p or {}) or {})
        self.handle("timer.endDetection", lambda p: timer.end_detection() or {})

    def detection(self, seat: int, frequency_mhz: int = 0, peak: int = 0, time: Optional[str] = None, **extra: Any) -> Any:
        d = {"seat": seat, "frequencyMHz": frequency_mhz, "peak": peak, "time": time or now_rfc3339()}
        d.update(extra)
        return self.call("timer.detection", d)

    def timer_status(self, connected: bool, state: str = "", message: str = "", **extra: Any) -> Any:
        s = {"connected": connected, "state": state, "message": message}
        s.update(extra)
        return self.call("timer.status", s)

    # ---- run loop ------------------------------------------------------

    def run(self) -> None:
        """Serve the host until it closes stdin."""
        # Keep a private handle on the real stdout; send print() to stderr.
        self._out = os.fdopen(os.dup(sys.stdout.fileno()), "wb", buffering=0)
        try:
            os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        except OSError:
            pass
        sys.stdout = sys.stderr
        dispatcher = threading.Thread(target=self._dispatch_notifications, daemon=True)
        dispatcher.start()
        stdin = sys.stdin.buffer
        try:
            for raw in stdin:
                line = raw.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError as e:
                    sys.stderr.write(f"fpvracepits: bad message from host: {e}\n")
                    continue
                self._receive(msg)
        finally:
            self.done.set()
            with self._lock:
                for slot in self._pending.values():
                    slot["event"].set()
            self._notifications.put(None)

    def _send(self, msg: dict) -> None:
        data = json.dumps(msg, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8") + b"\n"
        if self._out is None:
            raise RPCError(UNAVAILABLE, "not running (call run() first)")
        with self._wlock:
            self._out.write(data)

    def _receive(self, msg: dict) -> None:
        method = msg.get("method")
        if method is None:  # response
            rid = str(msg.get("id"))
            with self._lock:
                slot = self._pending.get(rid)
            if slot is not None:
                slot["resp"] = msg
                slot["event"].set()
            return
        if "id" in msg and msg["id"] is not None:
            threading.Thread(target=self._serve_request, args=(msg,), daemon=True).start()
        elif method == "$/cancel":
            pass  # requests run to completion in this SDK
        else:
            self._notifications.put(msg)

    def _serve_request(self, msg: dict) -> None:
        rid, method, params = msg["id"], msg["method"], msg.get("params")
        try:
            result = self._invoke(method, params)
            self._send({"jsonrpc": "2.0", "id": rid, "result": result if result is not None else {}})
        except RPCError as e:
            self._send({"jsonrpc": "2.0", "id": rid, "error": e.to_json()})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._send({"jsonrpc": "2.0", "id": rid, "error": {"code": INTERNAL_ERROR, "message": str(e)}})

    def _invoke(self, method: str, params: Any) -> Any:
        if method == "initialize":
            return self._initialize(params or {})
        if method == "ping":
            return {}
        if method == "shutdown":
            if self._on_shutdown:
                self._on_shutdown()
            self.done.set()
            return {}
        fn = self._handlers.get(method)
        if fn is None:
            raise RPCError(METHOD_NOT_FOUND, f"method not found: {method}")
        return fn(params)

    def _initialize(self, params: dict) -> dict:
        major = str(params.get("protocolVersion", "")).split(".")[0]
        if major != str(PROTOCOL_MAJOR):
            raise RPCError(INCOMPATIBLE, f"plugin speaks {PROTOCOL_VERSION}, host offered {params.get('protocolVersion')}")
        self.init = params
        self.settings = params.get("settings") or {}
        if self._on_init:
            self._on_init(params)
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": self._caps,
            "subscribe": self._subscribe,
        }

    def _dispatch_notifications(self) -> None:
        while True:
            msg = self._notifications.get()
            if msg is None:
                return
            method, params = msg.get("method"), msg.get("params") or {}
            try:
                if method == "event":
                    topic = params.get("topic", "")
                    for pattern, fn in list(self._events):
                        if match_topic(pattern, topic):
                            fn(params)
                elif method == "initialized":
                    self.ready.set()
                    if self._on_ready:
                        threading.Thread(target=self._on_ready, daemon=True).start()
                elif method == "settings.changed":
                    self.settings = params.get("settings") or {}
                    if self._on_settings:
                        self._on_settings(self.settings)
                else:
                    fn = self._handlers.get(method)
                    if fn:
                        fn(params)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
