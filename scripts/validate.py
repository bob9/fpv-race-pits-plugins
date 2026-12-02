#!/usr/bin/env python3
"""Checks plugins before they go in the registry. CI runs it on every pull request; run it yourself first.

  python3 scripts/validate.py plugins/my-plugin            # one plugin (or several folders)
  python3 scripts/validate.py                              # every plugin and template
  python3 scripts/validate.py plugins/my-plugin --smoke    # also start it in a stand-in for the app
  python3 scripts/validate.py --base origin/main --changed --run-tests --smoke --package   # what CI runs

It checks plugin.json against docs/plugin.schema.json, the registry's rules (type, categories, licence, README,
screenshots, folder name, version bump), every file (sizes, no programs or archives unless declared, no secrets,
no code in themes and scene packs), skins and screens in content plugins, and notes anything a reviewer should
look at (permissions, websites, its own network or process calls). Exit status 1 when anything must be fixed.
Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frplib as L  # noqa: E402


class Report:
    def __init__(self, folder: str):
        self.folder = folder
        self.rel = L.rel(folder)
        self.mf: Optional[Dict[str, Any]] = None
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.notes: List[str] = []  # for the reviewer: what it asks for and does
        self.tests: Optional[Dict[str, Any]] = None
        self.smoke: Optional[Dict[str, Any]] = None
        self.package: Optional[Dict[str, Any]] = None
        self.listing: Optional[Dict[str, Any]] = None

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def note(self, msg: str) -> None:
        self.notes.append(msg)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_json(self) -> Dict[str, Any]:
        return {"folder": self.rel, "id": (self.mf or {}).get("id"), "ok": self.ok, "errors": self.errors,
                "warnings": self.warnings, "notes": self.notes, "tests": self.tests, "smoke": self.smoke,
                "package": self.package, "listing": self.listing}


# ---- plugin.json --------------------------------------------------------------------------------------------------

TOPIC_RE = re.compile(r"^(\*|[a-z0-9][a-zA-Z0-9_-]*(\.[a-zA-Z0-9_-]+)*(\.\*)?)$")
RESERVED_PUBLISH = {"race", "timer", "plugins", "plugin", "store", "settings", "system", "video", "host"}
SETTING_TYPES = {"object", "string", "number", "integer", "boolean", "array"}
SETTING_FORMATS = {"password", "uri", "color", "multiline", "serial-port", "file", "directory", "hostname", "email",
                   "date", "time", "date-time", ""}


def load_manifest(r: Report) -> Optional[Dict[str, Any]]:
    path = os.path.join(r.folder, "plugin.json")
    if not os.path.isfile(path):
        r.err("plugin.json is missing: every plugin folder has one at its top (start from templates/<type>/)")
        return None
    if os.path.getsize(path) > L.MAX_MANIFEST_BYTES:
        r.err("plugin.json is larger than 256 KB")
        return None
    try:
        with open(path, encoding="utf-8") as f:
            mf = json.load(f)
    except json.JSONDecodeError as e:
        r.err(f"plugin.json is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}")
        return None
    except UnicodeDecodeError:
        r.err("plugin.json must be UTF-8 text")
        return None
    if not isinstance(mf, dict):
        r.err("plugin.json must be a JSON object")
        return None
    r.mf = mf
    return mf


def check_schema(r: Report, mf: Dict[str, Any]) -> None:
    schema = L.manifest_schema()
    for e in L.schema_errors(mf, schema):
        r.err(f"plugin.json {e}")
    known = list(schema["properties"])
    for k in mf:
        if k not in known:
            close = difflib.get_close_matches(k, known, n=1)
            hint = f" (did you mean {close[0]}?)" if close else ""
            r.err(f"plugin.json /{k}: is not a plugin.json field{hint}")


def check_settings_schema(r: Report, s: Any, where: str) -> None:
    if not isinstance(s, dict):
        r.err(f"{where}: must be an object (a JSON Schema)")
        return
    t = s.get("type")
    if t not in SETTING_TYPES:
        r.err(f"{where}/type: must be one of {', '.join(sorted(SETTING_TYPES))}")
    if s.get("format", "") not in SETTING_FORMATS:
        r.warn(f"{where}/format: {s.get('format')!r} isn't a format the app draws ({', '.join(sorted(f for f in SETTING_FORMATS if f))})")
    secret = s.get("format") == "password" or s.get("writeOnly")
    if secret and s.get("default") not in (None, ""):
        r.err(f"{where}: a secret setting can't have a default (each club enters its own)")
    if "pattern" in s:
        try:
            re.compile(s["pattern"])
        except re.error as e:
            r.err(f"{where}/pattern: not a valid regular expression ({e})")
    if t == "object":
        props = s.get("properties") or {}
        for k, v in props.items():
            check_settings_schema(r, v, f"{where}/properties/{k}")
        for k in s.get("required") or []:
            if k not in props:
                r.err(f"{where}/required: {k!r} isn't one of its properties")
        for k in s.get("x-order") or []:
            if k not in props:
                r.warn(f"{where}/x-order: {k!r} isn't one of its properties")
    if t == "array" and isinstance(s.get("items"), dict):
        check_settings_schema(r, s["items"], f"{where}/items")


def check_rules(r: Report, mf: Dict[str, Any]) -> None:
    """What fpv-race-pits itself checks when it loads a plugin (internal/plugin/manifest.go)."""
    pid = mf.get("id", "")
    if not isinstance(pid, str) or not L.ID_RE.match(pid) or len(pid) > 128:
        r.err(f"id {pid!r} must be lowercase reverse-DNS like com.yourclub.my-plugin")
    if not L.parse_semver(str(mf.get("version", ""))):
        r.err(f"version {mf.get('version')!r} must be semver, like 1.0.0")
    for k in ("minAppVersion", "minHostVersion"):
        if k in mf and not L.parse_semver(str(mf[k])):
            r.err(f"{k} {mf[k]!r} must be semver, like 2.0.0")
    if mf.get("transport") == "builtin":
        r.err("transport \"builtin\" is only for plugins compiled into fpv-race-pits")
    caps = mf.get("capabilities") or []
    perms = mf.get("permissions") or []
    for t in mf.get("subscribe") or []:
        if not TOPIC_RE.match(str(t)):
            r.err(f"subscribe: {t!r} is not a topic pattern (race.lap, race.*, *)")
    for t in mf.get("publish") or []:
        if not TOPIC_RE.match(str(t)) or t == "*":
            r.err(f"publish: {t!r} is not a topic pattern")
        elif str(t).split(".")[0] in RESERVED_PUBLISH:
            r.err(f"publish: the namespace {str(t).split('.')[0]!r} is the app's; publish under plugin.<id>.* (always allowed)")
    if "settings" in mf:
        s = mf["settings"]
        if not isinstance(s, dict) or s.get("type") != "object":
            r.err("settings: the root must be {\"type\": \"object\", \"properties\": {…}}")
        else:
            check_settings_schema(r, s, "settings")
    actions = {}
    for i, a in enumerate(mf.get("actions") or []):
        n = a.get("name")
        if n in actions:
            r.err(f"actions[{i}]: the name {n!r} is used twice")
        actions[n] = a
        if isinstance(a.get("paramsSchema"), dict):
            check_settings_schema(r, a["paramsSchema"], f"actions[{i}].paramsSchema")
    ui = mf.get("ui") or {}
    static = ui.get("static")
    if static and not _local(static):
        r.err("ui.static must be a folder inside the plugin folder")
    elif static and not os.path.isdir(os.path.join(r.folder, static)):
        r.err(f"ui.static: the folder {static}/ is missing")
    panel_ids = set()
    for i, pn in enumerate(ui.get("panels") or []):
        if pn.get("id") in panel_ids:
            r.err(f"ui.panels[{i}]: the id {pn.get('id')!r} is used twice")
        panel_ids.add(pn.get("id"))
        if bool(pn.get("url")) == bool(pn.get("path")):
            r.err(f"ui.panels[{i}]: give exactly one of url or path")
        if pn.get("url") and not str(pn["url"]).startswith(("http://", "https://")):
            r.err(f"ui.panels[{i}].url must be http(s)")
        if pn.get("path"):
            if not static:
                r.err(f"ui.panels[{i}].path needs ui.static")
            elif not _local(pn["path"]) or not os.path.isfile(os.path.join(r.folder, static, pn["path"].split("?")[0].split("#")[0])):
                r.err(f"ui.panels[{i}].path: {static}/{pn['path']} is missing")
    if ui.get("panels") and "ui" not in caps:
        r.err("ui.panels needs the \"ui\" capability")
    c = mf.get("contributes") or {}
    page_ids = set()
    for i, pg in enumerate(c.get("pages") or []):
        if pg.get("id") in page_ids:
            r.err(f"contributes.pages[{i}]: the id {pg.get('id')!r} is used twice")
        page_ids.add(pg.get("id"))
        if bool(pg.get("path")) == bool(pg.get("action")):
            r.err(f"contributes.pages[{i}]: give exactly one of path (a page in ui.static) or action (a form)")
        if pg.get("action") and pg["action"] not in actions:
            r.err(f"contributes.pages[{i}].action: {pg['action']!r} isn't one of its actions")
        if pg.get("path"):
            if not static:
                r.err(f"contributes.pages[{i}].path needs ui.static")
            elif not os.path.isfile(os.path.join(r.folder, static, pg["path"].split("?")[0].split("#")[0])):
                r.err(f"contributes.pages[{i}].path: {static}/{pg['path']} is missing")
    src_ids = set()
    for i, s in enumerate(c.get("sceneSources") or []):
        if s.get("id") in src_ids:
            r.err(f"contributes.sceneSources[{i}]: the id {s.get('id')!r} is used twice")
        src_ids.add(s.get("id"))
    if c.get("sceneSources") and "scene-source" not in caps:
        r.err("contributes.sceneSources needs the \"scene-source\" capability")
    for i, p in enumerate(c.get("sceneProfiles") or []):
        for slot, sid in (p.get("slots") or {}).items():
            if sid not in src_ids:
                r.err(f"contributes.sceneProfiles[{i}].slots.{slot}: {sid!r} isn't one of its sceneSources")
    tool_names = set()
    for i, t in enumerate(c.get("tools") or []):
        if t.get("name") in tool_names:
            r.err(f"contributes.tools[{i}]: the name {t.get('name')!r} is used twice")
        tool_names.add(t.get("name"))
        if t.get("action") not in actions:
            r.err(f"contributes.tools[{i}].action: {t.get('action')!r} isn't one of its actions (add it to actions)")
        if len(str(t.get("description", ""))) < 20:
            r.warn(f"contributes.tools[{i}].description: say what the tool does and when to use it (agents choose tools by it)")
        if not t.get("readOnly") and t.get("scope") in ("race-control", "laps:write", "results:write", "settings") and not t.get("consent"):
            r.warn(f"contributes.tools[{i}]: a tool that changes race data should set \"consent\": true (the agent asks first)")
    for i, w in enumerate(c.get("webhooks") or []):
        pass
    if c.get("syncProvider") and "event-sync" not in caps:
        r.err("contributes.syncProvider needs the \"event-sync\" capability")
    if c.get("syncProvider") and "sync.write" not in perms:
        r.warn("an event-sync provider needs the \"sync.write\" permission to import events")
    for kind in ("slots", "commands"):
        for i, s in enumerate(c.get(kind) or []):
            if s.get("page") and s["page"] not in page_ids:
                r.err(f"contributes.{kind}[{i}].page: {s['page']!r} isn't one of contributes.pages")
            if s.get("action") and s["action"] not in actions:
                r.err(f"contributes.{kind}[{i}].action: {s['action']!r} isn't one of its actions")
    if "network" in perms and not (mf.get("networkHosts") or []):
        r.err("the \"network\" permission needs networkHosts: the websites it may reach")
    for h in mf.get("networkHosts") or []:
        if not re.match(r"^(\*\.)?[A-Za-z0-9.-]+(:\d{1,5})?$", str(h)):
            r.err(f"networkHosts: {h!r} must be a host name (example.com, *.example.com, 192.168.1.20:5000) — no scheme or path")
    uses_12 = bool(mf.get("apiScopes") or mf.get("adopt") or any(c.get(k) for k in ("slots", "commands", "sources", "destinations"))
                   or any(a.get("hidden") for a in mf.get("actions") or []))
    if uses_12 and mf.get("protocol") not in ("1.2",):
        r.warn("it uses protocol 1.2 fields (apiScopes, adopt, slots, commands, sources, destinations or hidden actions): set \"protocol\": \"1.2\"")
    if mf.get("adopt"):
        r.err("adopt is only for the fpv-race-pits team's own plugins (taking over a built-in's data)")


def _own_repo(folder: str) -> bool:
    """A plugin from its own repository (fetched into plugins/, or checked where it lives) rather than one of this
    repository's templates and examples."""
    return L.source_of(folder) is not None or not os.path.abspath(folder).startswith(L.ROOT + os.sep)


def _local(p: str) -> bool:
    p = str(p).replace("\\", "/")
    return bool(p) and not p.startswith("/") and ".." not in p.split("/") and ":" not in p


# ---- the registry's own rules ------------------------------------------------------------------------------------

def check_registry_rules(r: Report, mf: Dict[str, Any], is_template: bool, all_ids: Dict[str, List[str]],
                         standalone: bool = False) -> None:
    pid = mf.get("id", "")
    folder_name = os.path.basename(r.folder)
    t = mf.get("type")
    if not t:
        r.err(f"type is required in the registry: one of {', '.join(L.TYPES)} (docs/concepts/plugin-types.md)")
    if not is_template and folder_name not in (pid, pid.split(".")[-1]):
        r.err(f"the folder must be named after the id: plugins/{pid.split('.')[-1]}/ (or plugins/{pid}/ if that is taken)")
    if len(all_ids.get(pid, [])) > 1:
        r.err(f"the id {pid} is also used by {', '.join(f for f in all_ids[pid] if f != r.rel)}")
    gone = {x["id"]: x for x in L.removed()}
    if pid in gone:
        r.err(f"the id {pid} was removed from the registry ({gone[pid].get('reason', 'see removed.json')}); pick another")
    if any(pid.startswith(p) for p in L.RESERVED_ID_PREFIXES) and mf.get("author") != L.CORE_AUTHOR and (standalone or not is_template):
        r.err(f"ids starting with {', '.join(L.RESERVED_ID_PREFIXES)} are reserved: use your own domain or GitHub name (com.yourclub.…, io.github.yourname.…)")
    if is_template and not standalone and not pid.startswith("com.example."):
        r.err("a template's id starts with com.example. (new-plugin.py replaces it)")
    name = str(mf.get("name", ""))
    if len(name) > 40:
        r.err(f"name: keep it to 40 characters or fewer ({len(name)}); say more in description")
    desc = str(mf.get("description", "")).strip()
    if not 20 <= len(desc) <= 300:
        r.err(f"description: 20-300 characters on what it does for a club ({len(desc)} now)")
    if not str(mf.get("author", "")).strip():
        r.err("author is required (you or your club)")
    lic = mf.get("license")
    if not lic:
        r.err("license is required: an SPDX id such as MIT or Apache-2.0")
    elif not any(os.path.isfile(os.path.join(r.folder, f)) for f in ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md")):
        if _own_repo(r.folder):
            r.err(f"license is {lic}: add its text as LICENSE next to plugin.json (scripts/new-plugin.py makes one for MIT)")
        elif lic != "MIT":  # this repository's own templates and examples are covered by its LICENSE
            r.err(f"license is {lic}: add its text as LICENSE in the plugin folder")
    cats = {c["id"] for c in L.categories()}
    for c in mf.get("categories") or []:
        if c not in cats:
            r.err(f"categories: {c!r} isn't in categories.json ({', '.join(sorted(cats))})")
    if not mf.get("categories"):
        r.err("categories: list 1-3 from categories.json so people can find it")
    if not mf.get("keywords"):
        r.warn("keywords: add a few words people would search for")
    readme = os.path.join(r.folder, "README.md")
    if not os.path.isfile(readme):
        r.err("README.md is missing: say what it does, its settings, and why it needs each permission")
    elif len(L.read_text(readme, errors="replace").strip()) < 150:
        r.warn("README.md is very short: say what it does, how to set it up, and why it needs each permission")
    for k in ("homepage",):
        if mf.get(k) and not str(mf[k]).startswith(("https://", "http://")):
            r.err(f"{k} must be an http(s) address")
    shots = mf.get("screenshots") or []
    for s in shots:
        if str(s).startswith("https://"):
            continue
        check_image(r, s, "screenshots", L.MAX_SCREENSHOT_BYTES, allow_svg=False)
    if L.is_content_only(mf) and not shots:
        r.err(f"a {t} without code needs at least one screenshot (people choose themes and screens by how they look; scripts/make-preview.py draws one)")
    elif not shots and t in ("overlay",):
        r.warn("screenshots: add one — an overlay is chosen by how it looks")
    elif not shots:
        r.warn("screenshots: a picture of it at work helps people choose it")
    if mf.get("icon"):
        check_image(r, mf["icon"], "icon", L.MAX_ICON_BYTES, allow_svg=True)


def check_image(r: Report, p: str, field: str, limit: int, allow_svg: bool) -> None:
    if not _local(p):
        r.err(f"{field}: {p!r} must be a file in the plugin folder or an https address")
        return
    path = os.path.join(r.folder, p)
    if not os.path.isfile(path):
        r.err(f"{field}: {p} is missing")
        return
    ext = os.path.splitext(p)[1].lower()
    allowed = {".png", ".jpg", ".jpeg", ".webp"} | ({".svg"} if allow_svg else set())
    if ext not in allowed:
        r.err(f"{field}: {p} must be {', '.join(sorted(e[1:] for e in allowed))}")
        return
    if os.path.getsize(path) > limit:
        r.err(f"{field}: {p} is {os.path.getsize(path) // 1024} KB; the limit is {limit // 1024} KB")
    if ext != ".svg":
        kind, detail = L.sniff(path)
        if kind != "media":
            r.err(f"{field}: {p} is {detail}")


# ---- files ---------------------------------------------------------------------------------------------------------

SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "a private key"),
    (re.compile(r"untrusted comment: minisign encrypted secret key"), "a minisign secret key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "an AWS access key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "a GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{50,}\b"), "a GitHub token"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"), "a Slack token"),
    (re.compile(r"https://(?:discord|discordapp)\.com/api/webhooks/\d+/[A-Za-z0-9_-]{20,}"), "a Discord webhook address"),
    (re.compile(r"https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+"), "a Slack webhook address"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"), "an Anthropic API key"),
    (re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}"), "an OpenAI API key"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "a Google API key"),
    (re.compile(r"\bATATT[A-Za-z0-9_=-]{20,}"), "an Atlassian token"),
    (re.compile(r"\bfrp_live_[0-9a-f]{20,}"), "an fpv-race-pits API token"),
]
GENERIC_SECRET = re.compile(r"""(?i)\b(api[_-]?key|secret|token|password|passwd)\b["']?\s*[:=]\s*["']([A-Za-z0-9_\-+/=]{24,})["']""")

RISKY = {
    "js": [
        (re.compile(r"\bchild_process\b"), "starts other programs (child_process)"),
        (re.compile(r"(?<![\w.])eval\s*\(|\bnew\s+Function\s*\("), "runs code made from text (eval / new Function)"),
        (re.compile(r"""(?:require\(\s*|from\s+)["'](?:node:)?(?:net|http|https|http2|dgram|tls)["']"""),
         "opens its own network connections (node:http/net): use p.fetch so the race director's list of websites applies"),
        (re.compile(r"(?<![\w.])fetch\s*\(|\bnew\s+WebSocket\s*\(|\bXMLHttpRequest\b"),
         "calls the network directly (fetch/WebSocket): use p.fetch so the race director's list of websites applies"),
        (re.compile(r"""(?:require\(\s*|from\s+)["'](?:node:)?fs(?:/promises)?["']"""), "reads or writes files"),
        (re.compile(r"\bprocess\.env\b"), "reads environment variables"),
    ],
    "py": [
        (re.compile(r"\bsubprocess\b|\bos\.(?:system|popen|exec\w*|spawn\w*)\b"), "starts other programs"),
        (re.compile(r"(?<![\w.])(?:eval|exec)\s*\("), "runs code made from text (eval / exec)"),
        (re.compile(r"^\s*(?:import|from)\s+(?:socket|urllib|http\.client|requests|httpx|aiohttp|websocket)", re.M),
         "opens its own network connections: use p.fetch so the race director's list of websites applies"),
        (re.compile(r"""(?<![\w.])open\([^)]*["'][wax]b?\+?["']"""), "writes files"),
        (re.compile(r"\bctypes\b"), "calls native code (ctypes)"),
    ],
    "go": [
        (re.compile(r'"os/exec"'), "starts other programs (os/exec)"),
        (re.compile(r'"net/http"|"net"\s*$|"net"\)', re.M), "opens its own network connections: use p.Fetch so the race director's list of websites applies"),
        (re.compile(r'"unsafe"|"syscall"'), "uses unsafe or syscall"),
        (re.compile(r"\bos\.(?:WriteFile|Create|OpenFile)\b"), "writes files"),
    ],
}
CODE_LANG = {".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".html": "js", ".htm": "js", ".py": "py", ".go": "go"}
URL_RE = re.compile(r"https?://([A-Za-z0-9.-]+\.[A-Za-z]{2,}|localhost|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?")
FRIENDLY_HOSTS = {"fpv-race-pits.com", "www.fpv-race-pits.com", "github.com", "raw.githubusercontent.com", "example.com",
                  "www.w3.org", "json-schema.org", "semver.org", "developer.mozilla.org"}
SDK_FILES = {"fpvracepits.mjs": "sdk/js/fpvracepits.mjs", "fpvracepits.py": "sdk/python/fpvracepits.py"}


def check_files(r: Report, mf: Dict[str, Any], is_template: bool) -> None:
    files = L.walk_files(r.folder)
    t = mf.get("type")
    content_only = L.is_content_only(mf)
    content_files = set((mf.get("contents") or {}).get("skins") or []) | set((mf.get("contents") or {}).get("views") or [])
    declared = {b.get("path"): b for b in mf.get("bundledBinaries") or [] if isinstance(b, dict)}
    total = 0
    go = L.is_go_plugin(r.folder, mf)
    hosts = [str(h).split(":")[0].lower() for h in mf.get("networkHosts") or []]
    risky_seen: Dict[str, List[str]] = {}
    for f in files:
        path = os.path.join(r.folder, f)
        size = os.path.getsize(path)
        total += size
        if size > L.MAX_FILE_BYTES:
            r.err(f"{f} is {size >> 20} MB; one file may be at most {L.MAX_FILE_BYTES >> 20} MB")
        elif size > L.WARN_FILE_BYTES:
            r.warn(f"{f} is {size >> 20} MB: can it be smaller?")
        ext = os.path.splitext(f)[1].lower()
        kind, detail = L.sniff(path)
        if go and f.startswith("bin/"):
            r.err(f"{f}: don't commit bin/ — the registry builds the program from the source")
            continue
        if f in content_files and f.endswith(".frpskin"):
            continue  # a skin package: unpacked and checked in check_contents
        if kind in ("executable", "binary"):
            if f in declared:
                b = declared[f]
                if b.get("sha256"):
                    with open(path, "rb") as fh:
                        if L.sha256_bytes(fh.read()) != b["sha256"]:
                            r.err(f"{f}: its sha256 doesn't match bundledBinaries")
                r.note(f"ships a compiled file, {f} ({detail}), built from {b.get('sourceUrl')}: {b.get('why')}")
                continue
            if kind == "executable":
                r.err(f"{f} is {detail}. Programs and archives can't be committed: ship source the registry can build, "
                      f"or list it in bundledBinaries with where it was built from (reviewers check it)")
            elif ext in L.MEDIA_EXT:
                r.err(f"{f}: {detail}")
            else:
                r.err(f"{f} is {detail}. Only text, pictures, fonts, sound and video are allowed (or list it in bundledBinaries)")
            continue
        if content_only and ext == ".svg":
            r.err(f"{f}: a {t} without code can't carry SVG (it can hold scripts): use png or webp")
            continue
        if content_only and (ext in L.CODE_EXT or ext == ".css"):
            r.err(f"{f}: a {t} without code can't carry code or web pages — only plugin.json, skins (.json, .frpskin), screens (.frpview), pictures and docs")
            continue
        if kind != "text":
            continue
        try:
            text = L.read_text(path, errors="replace")
        except OSError:
            continue
        for rx, what in SECRET_PATTERNS:
            if rx.search(text):
                r.err(f"{f} contains what looks like {what}. Never commit secrets: make it a setting with \"format\": \"password\" that each club enters")
        if not f.endswith(".md"):
            m = GENERIC_SECRET.search(text)
            if m and not re.search(r"(?i)example|your|xxxx|placeholder|changeme|test", m.group(2)):
                r.warn(f"{f}: {m.group(1)} = \"{m.group(2)[:6]}…\" looks like a secret: settings with \"format\": \"password\" are the place")
        if ext == ".svg" and re.search(r"(?i)<script|\son[a-z]+\s*=|javascript:|<foreignObject", text):
            r.err(f"{f}: an SVG may not contain scripts or event handlers")
        lang = CODE_LANG.get(ext)
        if lang and not content_only and os.path.basename(f) not in SDK_FILES:
            for rx, what in RISKY[lang]:
                if rx.search(text):
                    risky_seen.setdefault(what, []).append(f)
            for m in URL_RE.finditer(text):
                h = m.group(1).lower()
                if h in FRIENDLY_HOSTS or any(h == x or (x.startswith("*.") and h.endswith(x[1:])) for x in hosts):
                    continue
                risky_seen.setdefault(f"mentions {h}, which isn't in networkHosts", []).append(f)
    if total > L.MAX_PLUGIN_BYTES:
        r.err(f"the plugin folder holds {total >> 20} MB; the limit is {L.MAX_PLUGIN_BYTES >> 20} MB")
    for what, where in sorted(risky_seen.items()):
        r.note(f"{what} — {', '.join(sorted(set(where))[:4])}")
    for b in declared:
        if b not in files:
            r.err(f"bundledBinaries: {b} isn't in the folder")
    # The SDK copy a plugin ships.
    for fn, sdk in SDK_FILES.items():
        p = os.path.join(r.folder, fn)
        if os.path.isfile(p) and os.path.isfile(os.path.join(L.ROOT, sdk)):
            if L.read_bytes(p) != L.read_bytes(os.path.join(L.ROOT, sdk)):
                msg = f"{fn} differs from {sdk}: copy the current SDK (make sync-sdk)"
                if is_template:
                    r.err(msg)
                else:
                    r.warn(msg + " when you next release")


def check_entry(r: Report, mf: Dict[str, Any]) -> None:
    t = mf.get("type")
    if L.is_content_only(mf):
        return
    if mf.get("transport") == "websocket":
        r.note("runs elsewhere and connects over WebSocket: the package only carries its manifest and pages")
        return
    cmds = L.entry_commands(mf)
    if not cmds:
        return
    go = L.is_go_plugin(r.folder, mf)
    for key, c in cmds.items():
        cmd = c["command"]
        if cmd in L.RUNTIMES:
            for a in c["args"]:
                a2 = a.replace("${pluginDir}/", "")
                if re.search(r"\.(m?js|cjs|py|ts)$", a2) and not os.path.isfile(os.path.join(r.folder, a2)):
                    r.err(f"entry.run.{key}: {a2} is missing")
            continue
        if go:
            name = L.go_binary_name(mf)
            if not name:
                r.err("a Go plugin's entry.run.default must be \"bin/<name>\" (and \"windows\": \"bin/<name>.exe\")")
            elif key == "windows" and cmd.replace("${pluginDir}/", "") != f"bin/{name}.exe":
                r.err(f"entry.run.windows must be \"bin/{name}.exe\"")
            continue
        r.err(f"entry.run.{key}: {cmd!r} — the registry runs plugins with {', '.join(L.RUNTIMES)} or builds Go plugins "
              f"(a folder with go.mod); anything else can't run on every club's computer")
    default = cmds.get("default", {}).get("command")
    if default == "python3" and "windows" not in cmds:
        r.warn("add \"windows\": {\"command\": \"python\", …} to entry.run: Windows has python, not python3")
    if go:
        gomod = L.read_text(os.path.join(r.folder, "go.mod"))
        local = re.search(r"^\s*(?:replace\s+)?\S+(?:\s+\S+)?\s+=>\s+(\.{1,2}/|/)\S*", gomod, re.M)
        if _own_repo(r.folder):
            if local:
                r.err(f"go.mod: `{local.group(0).strip()}` only works on your computer: depend on the published SDK "
                      "(go get github.com/bob9/fpv-race-pits-plugins/sdk/go@main) and commit go.mod and go.sum")
        elif "fpv-race-pits-plugins/sdk/go" in gomod and "replace github.com/bob9/fpv-race-pits-plugins/sdk/go => ../../sdk/go" not in gomod.replace("\t", " "):
            r.warn("go.mod: add `replace github.com/bob9/fpv-race-pits-plugins/sdk/go => ../../sdk/go` so it builds with this repository's SDK")


def check_type_fit(r: Report, mf: Dict[str, Any]) -> None:
    t = mf.get("type")
    caps = set(mf.get("capabilities") or [])
    c = mf.get("contributes") or {}
    if t == "integration" and not ("network" in (mf.get("permissions") or []) or mf.get("apiScopes") or caps & {"platform", "event-sync"}
                                   or c.get("webhooks") or mf.get("transport") == "websocket"):
        r.warn("type integration: it neither reaches a website (network), offers a webhook nor syncs — is another type a better fit?")
    if t == "other":
        r.warn(f"type other: if one of {', '.join(x for x in L.TYPES if x != 'other')} fits, use it — Browse filters by type")
    if t == "theme" and not (mf.get("contents") or {}).get("skins"):
        r.err("a theme lists its skins in contents.skins")
    if L.is_content_only(mf):
        why = "a theme, scene or overlay without code (no entry)"
        if mf.get("actions") or mf.get("subscribe") or mf.get("publish") or mf.get("settings"):
            r.err(f"{why} has no actions, settings or bus topics: add an entry (code) or take them out")
        if (mf.get("ui") or {}).get("panels"):
            r.err(f"{why} has no panels")
        if any(c.get(k) for k in ("tools", "webhooks", "feeds", "syncProvider", "destinations")) or any(x.get("action") for x in c.get("slots") or []):
            r.err(f"{why} can't contribute tools, webhooks, feeds, sync or actions")
        if not mf.get("contents") and not (c.get("sceneSources") or c.get("pages")):
            r.err(f"{why} needs contents (skins, views) or contributes.sceneSources")
        extra = [x for x in caps if x != "scene-source"]
        if extra:
            r.err(f"{why} provides no capabilities (only scene-source for URL scenes); it lists {', '.join(extra)}")
    elif mf.get("contents"):
        r.err("contents is only for a theme, scene or overlay without code (no entry)")


# ---- content plugins: skins and screens ----------------------------------------------------------------------------

SKIN_KEYS = ["format", "id", "name", "author", "version", "description", "tags", "basedOn", "preview", "look", "surfaces",
             "fonts", "assets", "$schema"]
SKIN_SERVER_KEYS = ["builtIn", "shared", "origin", "published", "screens", "screensPicked", "revision", "createdAt", "updatedAt"]
LOOK_KEYS = ["mode", "colors", "fonts", "radius", "density", "textScale", "spacing", "shadow", "motion", "panels",
             "headings", "background", "backgroundDim", "backgroundFit", "backgroundBlur", "backgrounds",
             "backgroundRotate", "overlayLook", "overlayFrame", "css"]
SURFACES = ["app", "stream", "bigscreen", "phone", "website"]
SKIN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
SKIN_VERSION_RE = re.compile(r"^\d{1,4}(\.\d{1,4}){0,2}([-+][0-9A-Za-z.-]{1,20})?$")
ASSET_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
BAD_CSS = re.compile(r"(?i)@import|expression\s*\(|javascript:|url\(\s*['\"]?\s*(?:https?:|//|data:text)|behavior\s*:|-moz-binding")
WIDGETS = ["race-clock", "header", "pilot-cameras", "pilot-camera", "leaderboard", "lap-table", "lap-ticker", "standings",
           "qualifying-board", "results", "bracket", "up-next", "schedule", "flight-paths", "scene", "sponsors", "logo",
           "text", "image", "qr-code", "countdown", "time-of-day", "shape", "fastest-lap", "lap-callout",
           "position-change", "pilot-card", "video", "social"]
VIEW_SIZE_RE = re.compile(r"^(responsive|(\d{3,4})x(\d{3,4}))$")
LOOK_ENUMS = {"mode": ["dark", "light", "auto"], "density": ["comfortable", "compact"],
              "shadow": ["soft", "flat", "deep", "glow", "hard"], "motion": ["normal", "calm", "snappy", "off"],
              "panels": ["glass", "solid", "outline"], "headings": ["normal", "upper"],
              "overlayLook": ["pro", "classic"], "backgroundFit": ["cover", "contain", "tile"]}
BACKGROUNDS = ["glow", "plain", "gradient", "grid", "carbon", "stripes", "scanlines"]
FONT_IDS = ["system", "inter", "barlow", "jetbrains", "archivo", "bebas", "space-grotesk"]
COLOUR_TOKENS = ["brand", "onBrand", "accent", "onAccent", "bg", "surface", "raised", "border", "text", "muted",
                 "success", "warning", "danger", "info", "live", "pb", "lanes"]
BUILTIN_SKINS = ["night-race", "broadcast-tv"]


def check_contents(r: Report, mf: Dict[str, Any]) -> None:
    contents = mf.get("contents")
    if not contents:
        return
    used = {"plugin.json", "README.md", "LICENSE", "LICENSE.md", "LICENCE", "CHANGELOG.md"}
    used |= set(mf.get("screenshots") or [])
    if mf.get("icon"):
        used.add(mf["icon"])
    for kind in ("skins", "views"):
        for i, f in enumerate(contents.get(kind) or []):
            p = os.path.join(r.folder, f)
            if not _local(f) or not os.path.isfile(p):
                r.err(f"contents.{kind}[{i}]: {f} is missing")
                continue
            used.add(f)
            if kind == "views":
                check_view(r, f, p)
            elif f.endswith(".frpskin"):
                check_skin_package(r, f, p)
            else:
                check_skin_document(r, f, p)
    for f in L.walk_files(r.folder):
        if f not in used and not f.startswith(("screenshots/", "docs/")):
            r.warn(f"{f} isn't used by plugin.json (contents, screenshots, icon): leave it out?")


def _asset_problem(name: str, data: bytes) -> Optional[str]:
    """None when data is a real picture or font of the type its name says (the app's SniffAsset)."""
    ext = os.path.splitext(name)[1].lower()
    if ext not in L.IMAGE_EXT | L.FONT_EXT:
        return "a skin carries only pictures (png, jpg, webp, gif) and fonts (woff2, woff, ttf, otf)"
    if len(data) > 3 << 20:
        return "at most 3 MB per file"
    head = data[:16]
    if ext == ".webp":
        ok = head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    else:
        ok = any(head.startswith(m) for m in L.MEDIA_MAGIC.get(ext, []))
    return None if ok else f"doesn't contain {ext[1:].upper()} data"


def check_skin_document(r: Report, where: str, p: str) -> None:
    if os.path.getsize(p) > 14 << 20:
        r.err(f"{where}: a skin document may be at most 14 MB")
        return
    try:
        skin = L.load_json(p)
    except Exception as e:
        r.err(f"{where}: not valid JSON ({e})")
        return
    if not isinstance(skin, dict):
        r.err(f"{where}: must be a JSON object")
        return
    assets: Dict[str, bytes] = {}
    for name, v in (skin.get("assets") or {}).items():
        data_s = v if isinstance(v, str) else (v or {}).get("data", "") if isinstance(v, dict) else ""
        data_s = re.sub(r"^data:[^,]*;base64,", "", str(data_s))
        try:
            assets[name] = base64.b64decode(re.sub(r"\s", "", data_s) + "===", validate=False)
        except Exception:
            r.err(f"{where}: assets/{name} isn't base64 or a data: URL")
    check_skin(r, where, skin, assets, screens={})


def check_skin_package(r: Report, where: str, p: str) -> None:
    import zipfile
    if os.path.getsize(p) > 36 << 20:
        r.err(f"{where}: a .frpskin may be at most 36 MB")
        return
    try:
        z = zipfile.ZipFile(p)
    except zipfile.BadZipFile:
        r.err(f"{where}: not a .frpskin (a .frpskin is a zip: export it from Settings → Skins → More → Export)")
        return
    names = [i.filename for i in z.infolist() if not i.is_dir()]
    if len(names) > 60:
        r.err(f"{where}: holds {len(names)} files; a skin has at most 24 assets and 12 screens")
        return
    prefix = ""
    if "skin.json" not in names:
        tops = {n.split("/")[0] for n in names}
        if len(tops) == 1 and f"{next(iter(tops))}/skin.json" in names:
            prefix = next(iter(tops)) + "/"
        else:
            r.err(f"{where}: no skin.json at its top")
            return
    assets: Dict[str, bytes] = {}
    screens: Dict[str, bytes] = {}
    total = 0
    for info in z.infolist():
        n = info.filename
        if info.is_dir():
            continue
        if not n.startswith(prefix) or ".." in n.split("/") or n.startswith("/") or (info.external_attr >> 16) & 0o170000 == 0o120000:
            r.err(f"{where}: {n} points outside the package or is a link")
            continue
        relname = n[len(prefix):]
        if info.file_size > 24 << 20:
            r.err(f"{where}: {relname} is too large")
            continue
        total += info.file_size
        if relname == "skin.json":
            continue
        data = z.read(info)
        if relname.startswith("assets/") and "/" not in relname[7:]:
            assets[relname[7:]] = data
        elif re.match(r"^screens/[^/]+\.frpview$", relname):
            screens[relname] = data
        elif re.match(r"^preview\.(png|jpe?g|webp)$", relname):
            prob = _asset_problem(relname, data)
            if prob:
                r.err(f"{where}: {relname} {prob}")
        elif re.match(r"(?i)^(readme|license|licence|changelog|notice|authors)(\.(md|txt|markdown))?$", relname):
            continue
        else:
            r.err(f"{where}: unexpected file {relname} (a .frpskin holds skin.json, preview.png, assets/<file> and screens/<name>.frpview)")
    if total > 44 << 20:
        r.err(f"{where}: unpacks to more than 44 MB")
    try:
        skin = json.loads(z.read(prefix + "skin.json"))
    except Exception as e:
        r.err(f"{where}: skin.json isn't valid JSON ({e})")
        return
    check_skin(r, f"{where} → skin.json", skin, assets, screens)


def check_skin(r: Report, where: str, skin: Dict[str, Any], assets: Dict[str, bytes], screens: Dict[str, bytes]) -> None:
    for k in skin:
        if k in SKIN_SERVER_KEYS:
            r.err(f"{where}: {k} is set by the app — leave it out")
        elif k not in SKIN_KEYS:
            r.err(f"{where}: {k} is not a skin field (use: {', '.join(SKIN_KEYS[:-1])})")
    if skin.get("format") != "frpskin/1":
        r.err(f"{where}: format must be \"frpskin/1\"")
    if not SKIN_ID_RE.match(str(skin.get("id", ""))):
        r.err(f"{where}: id must be 1-48 lowercase letters, digits and dashes")
    elif skin.get("id") in BUILTIN_SKINS:
        r.err(f"{where}: id {skin['id']!r} is a skin built into the app: pick another")
    if not str(skin.get("name", "")).strip():
        r.err(f"{where}: name is required")
    if skin.get("version") and not SKIN_VERSION_RE.match(str(skin["version"])):
        r.err(f"{where}: version must look like 1.0.0")
    looks = [("look", skin.get("look") or {})] + [(f"surfaces/{k}", v or {}) for k, v in (skin.get("surfaces") or {}).items()]
    for k in (skin.get("surfaces") or {}):
        if k not in SURFACES:
            r.err(f"{where}: surfaces/{k} isn't a surface ({', '.join(SURFACES)})")
    families = [f.get("family") for f in skin.get("fonts") or []]
    for path, look in looks:
        if not isinstance(look, dict):
            r.err(f"{where}: {path} must be an object")
            continue
        for k in look:
            if k not in LOOK_KEYS:
                r.err(f"{where}: {path}/{k} is not a design token ({', '.join(LOOK_KEYS)})")
        for k, allowed in LOOK_ENUMS.items():
            if k in look and look[k] not in allowed:
                r.err(f"{where}: {path}/{k} must be one of {', '.join(allowed)}")
        bgv = look.get("background")
        if bgv is not None and bgv not in BACKGROUNDS and not str(bgv).startswith("asset:"):
            r.err(f"{where}: {path}/background must be one of {', '.join(BACKGROUNDS)} or asset:<file>")
        for slot, fid in ((look.get("fonts") or {}).items()):
            if slot not in ("display", "body", "mono"):
                r.err(f"{where}: {path}/fonts/{slot} must be display, body or mono")
            elif fid not in FONT_IDS and fid not in families:
                r.err(f"{where}: {path}/fonts/{slot} {fid!r} is neither a built-in font ({', '.join(FONT_IDS)}) nor one of its fonts[].family")
        for k, lo, hi in (("radius", 0, 28), ("textScale", 0.85, 1.3), ("spacing", 0.8, 1.3), ("backgroundDim", 0, 0.95),
                          ("backgroundBlur", 0, 24), ("backgroundRotate", 0, 60)):
            if k in look and not (isinstance(look[k], (int, float)) and lo <= look[k] <= hi):
                r.err(f"{where}: {path}/{k} must be a number from {lo} to {hi}")
        for mode, pal in ((look.get("colors") or {}).items()):
            if mode not in ("light", "dark"):
                r.err(f"{where}: {path}/colors/{mode} must be light or dark")
                continue
            for tok, val in (pal or {}).items():
                if tok not in COLOUR_TOKENS:
                    r.err(f"{where}: {path}/colors/{mode}/{tok} isn't a colour token ({', '.join(COLOUR_TOKENS)})")
                elif tok == "lanes":
                    if not (isinstance(val, list) and len(val) == 8 and all(isinstance(x, str) and HEX_RE.match(x) for x in val)):
                        r.err(f"{where}: {path}/colors/{mode}/lanes must be 8 colours like #ff8800")
                elif not (isinstance(val, str) and HEX_RE.match(val)):
                    r.err(f"{where}: {path}/colors/{mode}/{tok} must be a colour like #ff8800")
        if look.get("css") and BAD_CSS.search(look["css"]):
            r.err(f"{where}: {path}/css may not import, load other websites or run script")
        for bg in [look.get("background")] + list(look.get("backgrounds") or []) + [look.get("overlayFrame")]:
            if isinstance(bg, str) and bg.startswith("asset:") and bg[6:] not in assets:
                r.err(f"{where}: {path} uses {bg} but the skin has no asset {bg[6:]}")
    for i, ff in enumerate(skin.get("fonts") or []):
        if ff.get("asset") not in assets:
            r.err(f"{where}: fonts[{i}].asset {ff.get('asset')!r} isn't one of its assets")
    if len(skin.get("fonts") or []) > 6:
        r.err(f"{where}: at most 6 font files")
    if len(assets) > 24:
        r.err(f"{where}: at most 24 assets")
    total = 0
    for name, data in assets.items():
        total += len(data)
        if not ASSET_RE.match(name):
            r.err(f"{where}: asset {name!r}: names are lowercase letters, digits, dots and dashes")
        prob = _asset_problem(name, data)
        if prob:
            r.err(f"{where}: asset {name} {prob}")
    if total > 8 << 20:
        r.err(f"{where}: its assets add up to more than 8 MB")
    if len(screens) > 12:
        r.err(f"{where}: at most 12 stream screens")
    for name, data in screens.items():
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".frpview")
        try:
            tmp.write(data)
            tmp.close()
            check_view(r, f"{where} → {name}", tmp.name)
        finally:
            os.unlink(tmp.name)


def check_view(r: Report, name: str, p: str) -> None:
    if os.path.getsize(p) > 24 << 20:
        r.err(f"{name}: a screen file may be at most 24 MB")
        return
    try:
        pkg = L.load_json(p)
    except Exception as e:
        r.err(f"{name}: not valid JSON ({e})")
        return
    if pkg.get("format") != "fpv-race-pits-view" or pkg.get("version") != 1:
        r.err(f"{name}: must have \"format\": \"fpv-race-pits-view\" and \"version\": 1 (share it from the app: Broadcast → Custom views → Share file)")
        return
    v = pkg.get("view") or {}
    if not str(v.get("name", "")).strip():
        r.err(f"{name}: view.name is required")
    size = v.get("size") or "1920x1080"
    if not VIEW_SIZE_RE.match(size):
        r.err(f"{name}: view.size must be \"responsive\" or WIDTHxHEIGHT like 1920x1080")
    bg = v.get("background") or "theme"
    if bg not in ("theme", "transparent") and not HEX_RE.match(bg):
        r.err(f"{name}: view.background must be theme, transparent or a colour like #101820")
    if v.get("css") and BAD_CSS.search(v["css"]):
        r.err(f"{name}: view.css may not import, load other websites or run script")
    if v.get("eventId"):
        r.err(f"{name}: view.eventId must be null in a shared screen (it follows the club's active event)")
    grid = v.get("grid") or {"columns": 12, "rows": 12}
    widgets = v.get("widgets") or []
    if len(widgets) > 60:
        r.err(f"{name}: at most 60 widgets")
    ids = set()
    for i, w in enumerate(widgets):
        wp = f"{name}: view.widgets[{i}]"
        if w.get("type") not in WIDGETS:
            r.err(f"{wp}.type {w.get('type')!r} isn't a widget ({', '.join(WIDGETS)})")
        wid = w.get("id")
        if wid and wid in ids:
            r.err(f"{wp}.id {wid!r} is used twice")
        ids.add(wid)
        if not w.get("rect"):
            col, cs = int(w.get("col") or 1), int(w.get("colSpan") or 1)
            row, rs = int(w.get("row") or 1), int(w.get("rowSpan") or 1)
            if col < 1 or col + cs - 1 > int(grid.get("columns") or 12):
                r.err(f"{wp}: goes past the grid's columns")
            if row < 1 or row + rs - 1 > int(grid.get("rows") or 12):
                r.err(f"{wp}: goes past the grid's rows")
    total = 0
    for i, a in enumerate(pkg.get("assets") or []):
        t = str(a.get("type", ""))
        if not (t.startswith("image/") and t != "image/svg+xml" or t in ("video/mp4", "video/webm")):
            r.err(f"{name}: assets[{i}] must be a picture or an mp4/webm video")
        try:
            total += len(base64.b64decode(a.get("data") or "", validate=False))
        except Exception:
            r.err(f"{name}: assets[{i}].data isn't base64")
    if total > 16 << 20:
        r.err(f"{name}: its pictures and videos add up to more than 16 MB")


# ---- version bump, deletions, generated files (needs a git base) --------------------------------------------------

def changed_files(base: str) -> List[str]:
    out = L.git("diff", "--name-only", f"{base}...HEAD", check=False)
    out += L.git("diff", "--name-only", check=False)  # uncommitted work, when run by hand
    out += L.git("ls-files", "--others", "--exclude-standard", check=False)
    return sorted(set(x.strip() for x in out.splitlines() if x.strip()))


def check_against_base(base: str, reports: Dict[str, Report], changed: List[str]) -> List[str]:
    general: List[str] = []
    gone = {x["id"] for x in L.removed()}
    touched = sorted({"/".join(f.split("/")[:2]) for f in changed if f.startswith("plugins/") and f.count("/") >= 2})
    for folder_rel in touched:
        at_base = L.git("show", f"{base}:{folder_rel}/plugin.json", check=False)
        here = os.path.join(L.ROOT, folder_rel)
        if not os.path.isdir(here):
            try:
                old_id = json.loads(at_base)["id"]
            except Exception:
                continue
            if old_id not in gone:
                general.append(f"{folder_rel} was deleted: add {old_id} to removed.json with the reason, in the same pull request")
            continue
        r = reports.get(folder_rel)
        if not r or not r.mf or not at_base.strip():
            continue  # a new plugin
        if L.source_of(here):
            continue  # from its own repository: check_against_registry compares it with the listed version
        try:
            old = json.loads(at_base)
        except Exception:
            continue
        if old.get("id") != r.mf.get("id"):
            r.err(f"the id changed from {old.get('id')} to {r.mf.get('id')}: an id is for ever (apps know the plugin by it). Keep it, or add a new folder")
        elif not L.semver_gt(str(r.mf.get("version")), str(old.get("version"))):
            r.err(f"version: you changed the plugin, so raise version above {old.get('version')} (apps only update to a newer version)")
        new_perms = set(r.mf.get("permissions") or []) - set(old.get("permissions") or [])
        new_scopes = set(r.mf.get("apiScopes") or []) - set(old.get("apiScopes") or [])
        new_hosts = set(r.mf.get("networkHosts") or []) - set(old.get("networkHosts") or [])
        if new_perms or new_scopes or new_hosts:
            r.note("this version asks for more — clubs must approve it again: " + ", ".join(
                sorted(new_perms) + [f"api:{s}" for s in sorted(new_scopes)] + [f"website {h}" for h in sorted(new_hosts)]))
    generated = [f for f in changed if f == "registry.json" or f.startswith("packages/")]
    if generated:
        general.append("warning: registry.json and packages/ are built after merge — leave them out of your pull request (" + ", ".join(generated[:3]) + ")")
    return general


def listed_entries() -> Dict[str, Dict[str, Any]]:
    """The plugins registry.json lists now, by id."""
    path = os.path.join(L.ROOT, "registry.json")
    try:
        return {e["id"]: e for e in L.load_json(path).get("plugins", [])}
    except Exception:
        return {}


def check_against_registry(reports: List[Report]) -> None:
    """A release fetched from a plugin's own repository, against what the registry lists now."""
    listed = listed_entries()
    for r in reports:
        src = L.source_of(r.folder)
        if not src or not r.mf:
            continue
        old = listed.get(r.mf.get("id"))
        if not old:
            continue  # a new plugin
        if old.get("repo") and old["repo"].lower() != src["repo"].lower():
            r.err(f"the id {r.mf['id']} belongs to {old['repo']}: pick your own id")
            continue
        ver = str(r.mf.get("version"))
        if L.semver_gt(str(old.get("version")), ver):
            r.err(f"version {ver} is older than the listed {old.get('version')}")
        elif ver == old.get("version") and old.get("commit") and src.get("commit") not in (old["commit"], "local"):
            r.err(f"release {src['tag']} changed after it was listed: publish the change as a new version")
        new_perms = set(r.mf.get("permissions") or []) - set(old.get("permissions") or [])
        new_scopes = set(r.mf.get("apiScopes") or []) - set(old.get("apiScopes") or [])
        new_hosts = set(r.mf.get("networkHosts") or []) - set(old.get("networkHosts") or [])
        if new_perms or new_scopes or new_hosts:
            r.note("this version asks for more, so a maintainer approves it before clubs get it, and clubs approve it again: "
                   + ", ".join(sorted(new_perms) + [f"api:{x}" for x in sorted(new_scopes)] + [f"website {h}" for h in sorted(new_hosts)]))


# ---- tests, smoke run, package --------------------------------------------------------------------------------------

def run_tests(r: Report, mf: Dict[str, Any], timeout: int = 180) -> None:
    folder = r.folder
    runs = []
    for d in ("test", "tests"):
        td = os.path.join(folder, d)
        if not os.path.isdir(td):
            continue
        js = sorted(os.path.join(d, f) for f in os.listdir(td) if re.search(r"\.test\.(m?js|cjs)$|^test.*\.m?js$", f))
        py = [f for f in os.listdir(td) if re.match(r"^test.*\.py$", f)]
        if js:
            runs.append(("node", ["node", "--test", *js]))
        if py:
            runs.append(("python", [sys.executable, "-m", "unittest", "discover", "-s", d]))
    if L.is_go_plugin(folder, mf):
        runs.append(("go", ["go", "test", "./..."]))
    if not runs:
        r.tests = {"ran": False}
        return
    results = []
    for name, cmd in runs:
        if shutil.which(cmd[0]) is None and cmd[0] != sys.executable:
            r.warn(f"tests: {cmd[0]} isn't installed here, so its tests didn't run")
            continue
        env = dict(os.environ, GOTOOLCHAIN="local", GOFLAGS="-mod=mod", PYTHONDONTWRITEBYTECODE="1")
        try:
            p = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, timeout=timeout, env=env)
            ok = p.returncode == 0
            tail = (p.stdout + p.stderr)[-1500:]
        except subprocess.TimeoutExpired:
            ok, tail = False, f"timed out after {timeout} s"
        results.append({"suite": name, "ok": ok, "output": tail})
        if not ok:
            r.err(f"tests ({name}) failed:\n{_indent(tail)}")
    r.tests = {"ran": True, "suites": results}


def _indent(s: str) -> str:
    return "\n".join("      " + x for x in s.strip().splitlines()[-25:])


def run_smoke(r: Report, mf: Dict[str, Any]) -> None:
    import devhost
    if L.is_content_only(mf):
        r.smoke = {"ran": False, "why": "content only: no code runs"}
        return
    if mf.get("transport") == "websocket":
        r.smoke = {"ran": False, "why": "a WebSocket plugin runs elsewhere"}
        return
    res = devhost.smoke(r.folder)
    r.smoke = res
    if res.get("skipped"):
        r.warn(f"smoke run skipped: {res['skipped']}")
    elif not res.get("ok"):
        r.err("it didn't start cleanly in the stand-in app (python3 scripts/devhost.py " + r.rel + " --race):\n" + _indent("\n".join(res.get("problems", []))))


def build_package(r: Report, mf: Dict[str, Any], all_platforms: bool) -> None:
    tmp = tempfile.mkdtemp(prefix="frp-pkg-")
    try:
        if L.is_go_plugin(r.folder, mf):
            if shutil.which("go") is None:
                r.warn("package: Go isn't installed here, so the program wasn't built")
                return
            import platform as _p
            here = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}.get(_p.system(), "linux") + "-" + (
                "arm64" if _p.machine().lower() in ("arm64", "aarch64") else "amd64")
            plats = L.PLATFORMS if all_platforms else [here if here in L.PLATFORMS else "linux-amd64"]
            try:
                zips = L.build_go_packages(r.folder, mf, tmp, plats)
            except subprocess.CalledProcessError:
                r.err("package: go build failed (run go build . in the plugin folder)")
                return
            sizes = {p: os.path.getsize(z) for p, z in zips.items()}
        else:
            z = os.path.join(tmp, "p.zip")
            L.build_universal_package(r.folder, mf, z)
            sizes = {"any": os.path.getsize(z)}
        r.package = {"sizes": sizes}
        for p, s in sizes.items():
            if s > L.MAX_PACKAGE_BYTES:
                r.err(f"package ({p}) is {s >> 20} MB; the limit is {L.MAX_PACKAGE_BYTES >> 20} MB")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---- the PR preview -----------------------------------------------------------------------------------------------

def _md(s: Any) -> str:
    s = str(s).replace("@", "@\u200b").replace("<", "&lt;").replace(">", "&gt;")
    return s.replace("|", "\\|").replace("\n", " ")


def markdown(reports: List[Report], general: List[str], raw_base: Optional[str]) -> str:
    out = ["<!-- frp-plugin-preview -->", "## Plugin check", ""]
    bad = [r for r in reports if not r.ok]
    if not reports:
        out.append("No plugin changed in this pull request.")
    elif bad:
        out.append(f"**{len(bad)} of {len(reports)} plugin(s) need changes** before they can be merged. Run "
                   "`python3 scripts/validate.py <folder>` to see the same list.")
    else:
        out.append(f"All {len(reports)} plugin(s) pass. A maintainer reviews the notes below before merging.")
    for g in general:
        out.append(f"- {_md(g)}")
    for r in reports:
        mf = r.mf or {}
        lst = r.listing or {}
        out += ["", f"### {'✅' if r.ok else '❌'} {_md(mf.get('name', r.rel))} `{_md(mf.get('id', ''))}` {_md(mf.get('version', ''))}", ""]
        if mf:
            t = L.TYPES.get(mf.get("type"), {}).get("name", mf.get("type"))
            cats = {c["id"]: c["name"] for c in L.categories()}
            out.append(f"> {_md(mf.get('description', ''))}")
            out.append("")
            out.append(f"**Type:** {_md(t)} · **Categories:** {_md(', '.join(cats.get(c, c) for c in mf.get('categories') or []) or '—')} "
                       f"· **Author:** {_md(mf.get('author', '—'))} · **Licence:** {_md(mf.get('license', '—'))}")
            if mf.get("keywords"):
                out.append(f"**Keywords:** {_md(', '.join(mf['keywords']))}")
            out.append("")
            perms = lst.get("permissionsText") or []
            out.append("**Asks for:** " + ("nothing — it can't reach the internet, files or race data" if not perms else ""))
            for p in perms:
                out.append(f"- {_md(p['text'])} (`{_md(p['permission'])}`)")
            if lst.get("adds"):
                out.append("")
                out.append("**Adds:** " + _md("; ".join(a["text"] for a in lst["adds"])))
            shots = (r.listing or {}).get("screenshots") or mf.get("screenshots") or []
            if shots and (raw_base or str(shots[0]).startswith("https://")):
                out.append("")
                for s in shots[:3]:
                    url = s if s.startswith("https://") else f"{(raw_base or '').rstrip('/')}/{r.rel}/{s}"
                    out.append(f'<img src="{_md(url)}" width="320" alt="screenshot">')
        if r.errors:
            out += ["", "**Must fix**"] + [f"- {_md(e.splitlines()[0])}" for e in r.errors]
        if r.warnings:
            out += ["", "**Worth fixing**"] + [f"- {_md(w)}" for w in r.warnings]
        if r.notes:
            out += ["", "**For the reviewer**"] + [f"- {_md(n)}" for n in r.notes]
        checks = []
        if r.tests is not None:
            checks.append("tests " + ("not present" if not r.tests.get("ran") else
                                       ("passed" if all(s["ok"] for s in r.tests["suites"]) else "failed")))
        if r.smoke is not None:
            checks.append("smoke run " + ("passed" if r.smoke.get("ok") else (r.smoke.get("why") or r.smoke.get("skipped") or "failed")))
        if r.package:
            checks.append("package " + ", ".join(f"{p} {s // 1024} KB" for p, s in r.package["sizes"].items()))
        if checks:
            out += ["", "_" + _md(" · ".join(checks)) + "_"]
    out += ["", "<sub>Checked by scripts/validate.py. Merging publishes it: the package is built, signed and listed in "
            "registry.json, and clubs see it in Settings → Plugins → Browse.</sub>", ""]
    return "\n".join(out)


# ---- main -----------------------------------------------------------------------------------------------------------

def validate_folder(folder: str, all_ids: Dict[str, List[str]], args: argparse.Namespace) -> Report:
    r = Report(folder)
    r.rel = L.rel(folder) if folder.startswith(L.ROOT + os.sep) else folder
    is_template = r.rel.startswith("templates/")
    standalone = getattr(args, "standalone", False) or not folder.startswith(L.ROOT + os.sep)
    mf = load_manifest(r)
    if mf is None:
        return r
    check_schema(r, mf)
    check_rules(r, mf)
    check_registry_rules(r, mf, is_template or standalone, all_ids, standalone)
    check_type_fit(r, mf)
    check_entry(r, mf)
    check_files(r, mf, is_template)
    check_contents(r, mf)
    if not is_template and not standalone and not L.source_of(folder):
        owners = L.codeowners()
        if os.path.basename(folder) not in owners:
            r.err(f"add a line for /{r.rel}/ to .github/CODEOWNERS with your GitHub name, so you review changes to it "
                  f"(scripts/new-plugin.py does this)")
    try:
        r.listing = L.listing(folder, mf)
    except Exception as e:  # a broken manifest can break the listing; the errors above say why
        r.listing = None
        if r.ok:
            r.err(f"couldn't make its registry listing: {e}")
    if args.run_tests:
        run_tests(r, mf)
    if args.smoke and r.ok:
        run_smoke(r, mf)
    if args.package and r.ok:
        build_package(r, mf, args.all_platforms)
    return r


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*", help="plugin folders (default: every plugin and template)")
    ap.add_argument("--base", help="git ref to compare with (version bumps, deletions); CI passes origin/main")
    ap.add_argument("--changed", action="store_true", help="only the plugin folders changed since --base")
    ap.add_argument("--run-tests", action="store_true", help="run each plugin's own tests (test/ or tests/, go test)")
    ap.add_argument("--smoke", action="store_true", help="start each code plugin in the stand-in app (devhost.py)")
    ap.add_argument("--package", action="store_true", help="build each package (Go: this computer's platform)")
    ap.add_argument("--all-platforms", action="store_true", help="with --package: build Go plugins for every platform")
    ap.add_argument("--json", metavar="FILE", help="write the results as JSON")
    ap.add_argument("--markdown", metavar="FILE", help="write the pull-request preview")
    ap.add_argument("--raw-base", help="where the PR's files are served (for screenshot previews)")
    ap.add_argument("--quiet", action="store_true", help="only print problems")
    ap.add_argument("--standalone", action="store_true",
                    help="a plugin outside this repository (your own repo): skip the folder-name and CODEOWNERS rules")
    args = ap.parse_args(argv)

    every = L.plugin_folders(include_templates=True)
    all_ids: Dict[str, List[str]] = {}
    for f in every:
        try:
            all_ids.setdefault(L.load_json(os.path.join(f, "plugin.json")).get("id"), []).append(L.rel(f))
        except Exception:
            pass
    changed: List[str] = []
    if args.base:
        changed = changed_files(args.base)
    if args.folders:
        folders = [os.path.abspath(f) for f in args.folders]
    elif args.changed and args.base:
        rules = [c for c in changed if c.startswith(("scripts/", "sdk/")) or c in (
            "docs/plugin.schema.json", "categories.json", "removed.json", ".github/CODEOWNERS")]
        if rules:
            print(f"the rules or tools changed ({', '.join(rules[:3])}{' …' if len(rules) > 3 else ''}): checking everything")
            folders = every
        else:
            dirs = sorted({"/".join(c.split("/")[:2]) for c in changed if c.startswith(("plugins/", "templates/")) and c.count("/") >= 2})
            folders = [os.path.join(L.ROOT, d) for d in dirs if os.path.isdir(os.path.join(L.ROOT, d))]
    else:
        folders = every
    reports = [validate_folder(f, all_ids, args) for f in folders]
    check_against_registry(reports)
    general = check_against_base(args.base, {r.rel: r for r in reports}, changed) if args.base else []

    failed = 0
    for r in reports:
        if not r.ok:
            failed += 1
        if args.quiet and r.ok and not r.warnings:
            continue
        mark = "ok " if r.ok else "FAIL"
        print(f"{mark} {r.rel}" + (f"  ({r.mf.get('id')} {r.mf.get('version')})" if r.mf else ""))
        for e in r.errors:
            print(f"  error: {e}")
        for w in r.warnings:
            print(f"  warning: {w}")
        if not args.quiet:
            for n in r.notes:
                print(f"  review: {n}")
            if r.smoke and r.smoke.get("ok"):
                print(f"  smoke run: ok ({r.smoke.get('summary', '')})")
            if r.tests and r.tests.get("ran"):
                print("  tests: " + ", ".join(f"{s['suite']} {'ok' if s['ok'] else 'FAILED'}" for s in r.tests["suites"]))
    for g in general:
        print(("" if g.startswith("warning:") else "error: ") + g)
        if not g.startswith("warning:"):
            failed += 1
    print(f"\n{len(reports)} checked, {failed} with problems" if reports else "nothing to check")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"ok": failed == 0, "general": general, "plugins": [r.to_json() for r in reports]}, f, indent=2, ensure_ascii=False)
    if args.markdown:
        with open(args.markdown, "w", encoding="utf-8") as f:
            f.write(markdown(reports, general, args.raw_base))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
