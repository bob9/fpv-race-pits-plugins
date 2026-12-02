"""Shared code for the registry tools (validate.py, build-registry.py, devhost.py, new-plugin.py, sign-packages.py).

Standard library only, Python 3.9+, so anyone (and any AI agent) can run the tools without installing anything.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "bob9/fpv-race-pits-plugins"
REPO_URL = "https://github.com/" + REPO
RAW = "https://raw.githubusercontent.com/" + REPO + "/main/"
SCHEMA_PATH = os.path.join(ROOT, "docs", "plugin.schema.json")
FIXED_TIME = (1980, 1, 1, 0, 0, 0)  # the same zip for the same files, so a package's sha256 only changes with it

# The platforms fpv-race-pits ships for: one signature per platform (the signature names it), one binary per
# platform for compiled plugins.
PLATFORMS = ["darwin-arm64", "darwin-amd64", "windows-amd64", "linux-amd64", "linux-arm64"]

# ---- plugin types ---------------------------------------------------------------------------------------------

TYPES: Dict[str, Dict[str, Any]] = {
    "theme": {"name": "Theme", "code": "never",
              "description": "A skin: colours, fonts, backgrounds and overlay frames for every screen. Content only: no code runs."},
    "scene": {"name": "Scene pack", "code": "optional",
              "description": "Stream screens (.frpview) and scene sources for OBS and the big screen. Usually content only."},
    "overlay": {"name": "Overlay or widget", "code": "optional",
                "description": "A live panel, page, data feed or OBS overlay: code, or screens without code."},
    "integration": {"name": "Integration", "code": "always",
                    "description": "A link to another system: a club or national platform, a chat service, an event sync."},
    "timer": {"name": "Timer", "code": "always",
              "description": "Lap-timing hardware or a timing service (the timer capability)."},
    "voice": {"name": "Voice", "code": "always",
              "description": "A text-to-speech voice for the race caller (the voice capability)."},
    "ai-tool": {"name": "AI tool", "code": "always",
                "description": "Tools AI agents can call through fpv-race-pits' MCP server, backed by the plugin's actions."},
    "automation": {"name": "Automation", "code": "always",
                   "description": "Does something by itself when things happen: on a lap, a result, a webhook."},
    "other": {"name": "Other", "code": "always", "description": "Anything else."},
}
# Types that may be content only (no entry: the app imports their contents and runs nothing), as in the app.
CONTENT_CAPABLE = [t for t, d in TYPES.items() if d["code"] != "always"]
CONTENT_TYPES = [t for t, d in TYPES.items() if d["code"] == "never"]

CAPABILITIES = ["timer", "events", "race-format", "points", "voice", "ai", "audio", "video-source", "video-processor",
                "ui", "platform", "hardware", "event-sync", "scene-source"]

# What the app asks the race director, in plain words (the registry carries these for Browse plugins).
PERMISSION_TEXT = {
    "network": "Reach the websites it lists, through fpv-race-pits",
    "serial": "Use serial ports (USB timers and radios)",
    "files": "Keep files in its own folder on this computer",
    "video": "See video frames from your cameras",
    "audio": "Play and record sound",
    "store.read": "Read events, pilots, races and results",
    "store.write": "Change race data",
    "notifications": "Show you notifications",
    "sync.write": "Create and update events, pilots, classes, rounds and heats (event sync)",
}
API_SCOPE_TEXT = {
    "read": "Read everything in fpv-race-pits (events, pilots, races, results, settings it may see)",
    "stream": "Follow live race updates",
    "events:write": "Create and change events, classes and rounds",
    "pilots:write": "Add and change pilots and registrations",
    "race-control": "Run race control (stage, start and stop heats)",
    "laps:write": "Add, change and remove laps",
    "results:write": "Change and confirm results",
    "timers": "Connect and control timers",
    "video": "Control video, recording and replay",
    "broadcast": "Change what is on the stream and the big screen",
    "audio": "Speak and play sounds",
    "ai": "Use the club's AI settings",
    "elrs": "Send messages to pilots' goggles (ELRS)",
    "sync": "Sync events with other systems",
    "settings": "Change fpv-race-pits settings",
}
HIGH_RISK_SCOPES = {"race-control", "laps:write", "results:write", "settings", "events:write", "pilots:write", "timers"}
HIGH_RISK_PERMISSIONS = {"sync.write", "store.write", "serial", "video"}

RUNTIMES = {"node": "Node.js 18+", "python3": "Python 3.9+", "python": "Python 3.9+", "deno": "Deno", "bun": "Bun"}
RESERVED_ID_PREFIXES = ["dev.fpvracepits.", "com.fpvracepits.", "com.fpv-race-pits.", "au.org.aufpv."]
CORE_AUTHOR = "fpv-race-pits"

SLOTS = ["starting-soon", "up-next", "lineup", "race", "results", "leaderboard", "qualifying", "bracket", "podium",
         "break", "ending"]

# Repository limits.
MAX_FILE_BYTES = 8 << 20
WARN_FILE_BYTES = 3 << 20
MAX_PLUGIN_BYTES = 16 << 20
MAX_PACKAGE_BYTES = 16 << 20
MAX_SCREENSHOT_BYTES = 1 << 20
MAX_ICON_BYTES = 256 << 10
MAX_MANIFEST_BYTES = 256 << 10

# Files a package never carries (and the validator ignores).
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist-tmp", ".idea", ".vscode"}
TEST_DIRS = {"test", "tests", "__tests__"}

ID_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


# ---- small helpers ----------------------------------------------------------------------------------------------

def read_text(path: str, errors: str = "strict") -> str:
    with open(path, encoding="utf-8", errors=errors) as f:
        return f.read()


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def pretty_json(v: Any, indent: int = 0, width: int = 110) -> str:
    """JSON the way people write plugin.json: two-space indent, short lists and objects on one line."""
    flat = json.dumps(v, ensure_ascii=False, separators=(", ", ": "))
    if not isinstance(v, (dict, list)) or (len(flat) + indent <= width and _depth(v) <= 2):
        return flat
    pad, inner = " " * indent, " " * (indent + 2)
    if isinstance(v, list):
        return "[\n" + ",\n".join(inner + pretty_json(x, indent + 2, width) for x in v) + "\n" + pad + "]"
    return "{\n" + ",\n".join(f"{inner}{json.dumps(k, ensure_ascii=False)}: {pretty_json(x, indent + 2, width)}"
                               for k, x in v.items()) + "\n" + pad + "}"


def _depth(v: Any) -> int:
    if isinstance(v, dict):
        return 1 + max((_depth(x) for x in v.values()), default=0)
    if isinstance(v, list):
        return 1 + max((_depth(x) for x in v), default=0)
    return 0


def dump_json(path: str, data: Any, pretty: bool = True) -> None:
    text = (pretty_json(data) if pretty else json.dumps(data, indent=2, ensure_ascii=False)) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rel(path: str) -> str:
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def parse_semver(v: str) -> Optional[Tuple]:
    m = SEMVER_RE.match(v or "")
    if not m:
        return None
    pre = m.group(4)
    pre_key: Tuple = (1,) if pre is None else (0,) + tuple(
        (0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), pre_key)


def semver_gt(a: str, b: str) -> bool:
    pa, pb = parse_semver(a), parse_semver(b)
    return bool(pa and pb and pa > pb)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def plugin_folders(include_templates: bool = False) -> List[str]:
    out = []
    bases = ["plugins"] + (["templates"] if include_templates else [])
    for base in bases:
        d = os.path.join(ROOT, base)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            folder = os.path.join(d, name)
            if os.path.isdir(folder) and not name.startswith("."):
                out.append(folder)
    return out


def walk_files(folder: str, include_tests: bool = True) -> List[str]:
    """Every file of a plugin folder (sorted, relative, slash paths), skipping VCS/OS clutter and dependency
    folders."""
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        keep = []
        for d in sorted(dirnames):
            if d in SKIP_DIRS or d.startswith("."):
                continue
            if not include_tests and d in TEST_DIRS and dirpath == folder:
                continue
            keep.append(d)
        dirnames[:] = keep
        for fn in sorted(filenames):
            if fn.startswith(".") or fn.endswith((".pyc", ".pyo")):
                continue
            out.append(os.path.relpath(os.path.join(dirpath, fn), folder).replace(os.sep, "/"))
    return sorted(out)


def is_go_plugin(folder: str, mf: Dict[str, Any]) -> bool:
    """A Go plugin: built from source (its own go.mod, or .go files in a module above, like the SDK examples)."""
    if os.path.isfile(os.path.join(folder, "go.mod")):
        return True
    return any(f.endswith(".go") for f in os.listdir(folder)) and go_binary_name(mf) is not None


def entry_commands(mf: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    run = ((mf.get("entry") or {}).get("run")) or {}
    out = {}
    for k, v in run.items():
        if isinstance(v, str):
            out[k] = {"command": v, "args": []}
        elif isinstance(v, dict):
            out[k] = {"command": v.get("command", ""), "args": list(v.get("args") or [])}
    return out


def runtime_of(mf: Dict[str, Any]) -> Optional[str]:
    c = entry_commands(mf).get("default", {}).get("command")
    return c if c in RUNTIMES else None


def is_content_only(mf: Dict[str, Any]) -> bool:
    """No code to run: a theme, scene or overlay without entry (what the app calls ContentOnly)."""
    return (mf.get("type") in CONTENT_CAPABLE and not mf.get("entry")
            and mf.get("transport") in (None, "", "stdio"))


def go_binary_name(mf: Dict[str, Any]) -> Optional[str]:
    """For a Go plugin: the binary its entry runs (bin/<name>), from entry.run.default."""
    c = entry_commands(mf).get("default", {}).get("command", "")
    c = c.replace("${pluginDir}/", "")
    if c.startswith("bin/") and "/" not in c[4:]:
        return c[4:]
    return None


# ---- a JSON Schema subset (draft 2020-12), enough for plugin.schema.json --------------------------------------

class SchemaError(Exception):
    pass


def _type_ok(v: Any, t: str) -> bool:
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    if t == "string":
        return isinstance(v, str)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool) or (isinstance(v, float) and v.is_integer())
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "null":
        return v is None
    raise SchemaError(f"unknown type {t}")


def _ptr(path: List) -> str:
    return "/" + "/".join(str(p).replace("~", "~0").replace("/", "~1") for p in path) if path else "(the top)"


def _eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b if isinstance(a, bool) and isinstance(b, bool) else False
    return a == b


def schema_errors(value: Any, schema: Any, root: Any = None, path: Optional[List] = None) -> List[str]:
    """Validate value against schema; returns plain-words problems with JSON Pointers."""
    root = schema if root is None else root
    path = path or []
    errs: List[str] = []
    if schema is True or schema == {}:
        return errs
    if schema is False:
        return [f"{_ptr(path)}: is not allowed here"]
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            raise SchemaError(f"only local $ref is supported: {ref}")
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        errs += schema_errors(value, target, root, path)
    where = _ptr(path)
    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_type_ok(value, x) for x in types):
            return errs + [f"{where}: must be {' or '.join(types)}"]
    if "const" in schema and not _eq(value, schema["const"]):
        errs.append(f"{where}: must be {json.dumps(schema['const'])}")
    if "enum" in schema and not any(_eq(value, e) for e in schema["enum"]):
        opts = ", ".join(json.dumps(e) for e in schema["enum"])
        errs.append(f"{where}: {json.dumps(value)} is not one of {opts}")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errs.append(f"{where}: must be at least {schema['minLength']} characters")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errs.append(f"{where}: must be at most {schema['maxLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{where}: {json.dumps(value)} doesn't match the pattern {schema['pattern']}")
        if schema.get("format") == "uri" and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:[^\s]+$", value):
            errs.append(f"{where}: must be a full address (https://…)")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{where}: must be {schema['minimum']} or more")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{where}: must be {schema['maximum']} or less")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errs.append(f"{where}: needs at least {schema['minItems']} item(s)")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{where}: may have at most {schema['maxItems']} item(s)")
        if schema.get("uniqueItems"):
            seen = []
            for v in value:
                s = json.dumps(v, sort_keys=True)
                if s in seen:
                    errs.append(f"{where}: {s} is listed twice")
                seen.append(s)
        if "items" in schema:
            for i, v in enumerate(value):
                errs += schema_errors(v, schema["items"], root, path + [i])
        if "contains" in schema and not any(not schema_errors(v, schema["contains"], root, path) for v in value):
            errs.append(f"{where}: must contain {json.dumps(schema['contains'].get('const', schema['contains']))}")
    if isinstance(value, dict):
        for r in schema.get("required", []):
            if r not in value:
                errs.append(f"{where}: {r} is required")
        if "minProperties" in schema and len(value) < schema["minProperties"]:
            errs.append(f"{where}: must not be empty")
        props = schema.get("properties", {})
        for k, v in value.items():
            if k in props:
                errs += schema_errors(v, props[k], root, path + [k])
            elif "additionalProperties" in schema:
                ap = schema["additionalProperties"]
                if ap is False:
                    errs.append(f"{_ptr(path + [k])}: is not a known field here (known: {', '.join(props) or 'none'})")
                elif isinstance(ap, dict):
                    errs += schema_errors(v, ap, root, path + [k])
            if "propertyNames" in schema:
                for e in schema_errors(k, schema["propertyNames"], root, path + [k]):
                    errs.append(f"{_ptr(path + [k])}: the name {json.dumps(k)} isn't allowed ({e.split(': ', 1)[-1]})")
    for sub in schema.get("allOf", []):
        errs += schema_errors(value, sub, root, path)
    if "anyOf" in schema:
        results = [schema_errors(value, s, root, path) for s in schema["anyOf"]]
        if all(results):
            best = min(results, key=len)
            errs.append(f"{where}: doesn't match any allowed form; closest: {best[0]}")
    if "oneOf" in schema:
        ok = [s for s in schema["oneOf"] if not schema_errors(value, s, root, path)]
        if len(ok) != 1:
            errs.append(f"{where}: must match exactly one allowed form (matches {len(ok)})")
    if "not" in schema and not schema_errors(value, schema["not"], root, path):
        errs.append(f"{where}: has something that isn't allowed here ({_describe_not(schema['not'])})")
    if "if" in schema:
        if not schema_errors(value, schema["if"], root, path):
            if "then" in schema:
                errs += schema_errors(value, schema["then"], root, path)
        elif "else" in schema:
            errs += schema_errors(value, schema["else"], root, path)
    return errs


def _describe_not(s: Dict[str, Any]) -> str:
    if "anyOf" in s and all("required" in x for x in s["anyOf"]):
        return "it may not have " + " or ".join(x["required"][0] for x in s["anyOf"])
    if "required" in s:
        return "it may not have " + ", ".join(s["required"])
    return json.dumps(s)[:120]


_schema_cache: Dict[str, Any] = {}


def manifest_schema() -> Dict[str, Any]:
    if "s" not in _schema_cache:
        _schema_cache["s"] = load_json(SCHEMA_PATH)
    return _schema_cache["s"]


# ---- files: what is binary, what is media ----------------------------------------------------------------------

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
FONT_EXT = {".woff2", ".woff", ".ttf", ".otf"}
VIDEO_EXT = {".mp4", ".webm"}
AUDIO_EXT = {".mp3", ".wav", ".ogg"}
MEDIA_EXT = IMAGE_EXT | FONT_EXT | VIDEO_EXT | AUDIO_EXT
CODE_EXT = {".js", ".mjs", ".cjs", ".ts", ".py", ".go", ".sh", ".bat", ".cmd", ".ps1", ".rb", ".pl", ".php", ".lua",
            ".wasm", ".exe", ".dll", ".so", ".dylib", ".jar", ".class", ".html", ".htm", ".svg", ".xhtml"}
TEXT_EXT = {".json", ".md", ".txt", ".frpview", ".css", ".csv", ".yml", ".yaml", ".toml", ".mod", ".sum", ".html",
            ".htm", ".js", ".mjs", ".cjs", ".ts", ".py", ".go", ".svg", ".ini", ".cfg", ".xml", ".sh", ".gitkeep", ""}
EXECUTABLE_MAGIC = [(b"MZ", "a Windows program"), (b"\x7fELF", "a Linux program"),
                    (b"\xcf\xfa\xed\xfe", "a macOS program"), (b"\xce\xfa\xed\xfe", "a macOS program"),
                    (b"\xca\xfe\xba\xbe", "a macOS program or Java class"), (b"\x00asm", "WebAssembly"),
                    (b"PK\x03\x04", "a zip archive"), (b"\x1f\x8b", "a gzip archive"), (b"7z\xbc\xaf", "a 7-zip archive"),
                    (b"Rar!", "a rar archive")]
MEDIA_MAGIC = {
    ".png": [b"\x89PNG\r\n\x1a\n"], ".jpg": [b"\xff\xd8\xff"], ".jpeg": [b"\xff\xd8\xff"],
    ".gif": [b"GIF87a", b"GIF89a"], ".woff2": [b"wOF2"], ".woff": [b"wOFF"],
    ".ttf": [b"\x00\x01\x00\x00", b"true", b"OTTO"], ".otf": [b"OTTO", b"\x00\x01\x00\x00"],
    ".mp3": [b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"], ".ogg": [b"OggS"], ".webm": [b"\x1a\x45\xdf\xa3"],
}


def sniff(path: str) -> Tuple[str, str]:
    """('text'|'media'|'executable'|'binary', detail) for a file."""
    with open(path, "rb") as f:
        head = f.read(8192)
    ext = os.path.splitext(path)[1].lower()
    for magic, what in EXECUTABLE_MAGIC:
        if head.startswith(magic):
            return "executable", what
    if ext in MEDIA_EXT:
        if ext == ".webp":
            ok = len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"
        elif ext == ".wav":
            ok = head[:4] == b"RIFF" and head[8:12] == b"WAVE"
        elif ext == ".mp4":
            ok = head[4:8] == b"ftyp"
        else:
            ok = any(head.startswith(m) for m in MEDIA_MAGIC.get(ext, []))
        return ("media", ext) if ok else ("binary", f"not real {ext[1:].upper()} data")
    if b"\x00" in head:
        return "binary", "binary data"
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as e:
        if e.start < len(head) - 4:  # a cut multi-byte character at the end is fine
            return "binary", "not UTF-8 text"
    return "text", ext


# ---- packages ---------------------------------------------------------------------------------------------------

def package_files(folder: str, mf: Dict[str, Any]) -> List[str]:
    """The files a plugin's package carries: everything but tests (and, for Go, the source)."""
    files = walk_files(folder, include_tests=False)
    if is_go_plugin(folder, mf):
        files = [f for f in files if not (f.endswith(".go") or f in ("go.mod", "go.sum")) and not f.startswith("bin/")]
    return files


def write_zip(out_path: str, members: Iterable[Tuple[str, bytes, int]]) -> None:
    """A deterministic zip: fixed times, sorted names, fixed modes."""
    members = sorted(members, key=lambda m: m[0])
    tmp = out_path + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data, mode in members:
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100000 | mode) << 16
            info.create_system = 3
            z.writestr(info, data, compresslevel=9)
    os.replace(tmp, out_path)


def build_universal_package(folder: str, mf: Dict[str, Any], out_path: str) -> None:
    members = []
    for f in package_files(folder, mf):
        with open(os.path.join(folder, f), "rb") as fh:
            members.append((f, fh.read(), 0o644))
    write_zip(out_path, members)


def build_go_packages(folder: str, mf: Dict[str, Any], out_dir: str, platforms: List[str],
                      log=lambda s: None) -> Dict[str, str]:
    """Cross-compile a Go plugin (CGO off, trimmed, reproducible) and zip one package per platform."""
    name = go_binary_name(mf)
    if not name:
        raise RuntimeError("a Go plugin's entry.run.default must be bin/<name> (and windows: bin/<name>.exe)")
    base = [f for f in package_files(folder, mf)]
    out = {}
    for plat in platforms:
        goos, goarch = plat.split("-")
        exe = name + (".exe" if goos == "windows" else "")
        tmpbin = os.path.join(out_dir, f".build-{mf['id']}-{plat}", exe)
        os.makedirs(os.path.dirname(tmpbin), exist_ok=True)
        env = dict(os.environ, CGO_ENABLED="0", GOOS=goos, GOARCH=goarch, GOTOOLCHAIN="local", GOFLAGS="-mod=mod")
        log(f"go build {mf['id']} for {plat}")
        subprocess.run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags", "-s -w -buildid=",
                        "-o", tmpbin, "."], cwd=folder, env=env, check=True)
        members = []
        for f in base:
            with open(os.path.join(folder, f), "rb") as fh:
                members.append((f, fh.read(), 0o644))
        with open(tmpbin, "rb") as fh:
            members.append(("bin/" + exe, fh.read(), 0o755))
        zpath = os.path.join(out_dir, f"{mf['id']}-{mf['version']}-{plat}.zip")
        write_zip(zpath, members)
        os.remove(tmpbin)
        os.rmdir(os.path.dirname(tmpbin))
        out[plat] = zpath
    return out


# ---- minisign files (read only: signing uses the minisign program) ---------------------------------------------

def _b64(s: str) -> bytes:
    import base64
    return base64.b64decode(s.strip())


def trusted_key_ids(pub_path: Optional[str] = None) -> List[str]:
    """Key ids (as minisign prints them) of the keys in sdk/keys/plugins.pub."""
    pub_path = pub_path or os.path.join(ROOT, "sdk", "keys", "plugins.pub")
    out = []
    if not os.path.isfile(pub_path):
        return out
    for line in read_text(pub_path).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("untrusted comment:"):
            continue
        try:
            raw = _b64(line)
        except Exception:
            continue
        if len(raw) == 42 and raw[:2] == b"Ed":
            out.append(format(int.from_bytes(raw[2:10], "little"), "016X"))
    return out


def trusted_keys(pub_path: Optional[str] = None) -> List[str]:
    """The base64 key lines of sdk/keys/plugins.pub (for minisign -P)."""
    pub_path = pub_path or os.path.join(ROOT, "sdk", "keys", "plugins.pub")
    out = []
    if not os.path.isfile(pub_path):
        return out
    for line in read_text(pub_path).splitlines():
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("untrusted comment:"):
            out.append(line)
    return out


def minisig_info(path: str) -> Optional[Dict[str, str]]:
    """{keyId, trustedComment} of a .minisig file, or None when it can't be read."""
    try:
        lines = read_text(path).splitlines()
        raw = _b64(lines[1])
        tc = next((l[len("trusted comment: "):] for l in lines if l.startswith("trusted comment: ")), "")
        return {"keyId": format(int.from_bytes(raw[2:10], "little"), "016X"), "trustedComment": tc}
    except Exception:
        return None


def trusted_comment(pid: str, version: str, platform: str, sha: str) -> str:
    return f"plugin:{pid} {version} {platform} sha256:{sha}"


# ---- reading the repository ------------------------------------------------------------------------------------

def categories() -> List[Dict[str, str]]:
    return load_json(os.path.join(ROOT, "categories.json"))["categories"]


def removed() -> List[Dict[str, Any]]:
    path = os.path.join(ROOT, "removed.json")
    return load_json(path)["removed"] if os.path.isfile(path) else []


def codeowners() -> Dict[str, List[str]]:
    """plugins/<folder>/ → owners, from .github/CODEOWNERS."""
    out: Dict[str, List[str]] = {}
    path = os.path.join(ROOT, ".github", "CODEOWNERS")
    if not os.path.isfile(path):
        return out
    for line in read_text(path).splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        m = re.match(r"^/?plugins/([^/]+)/?$", parts[0])
        if m:
            out[m.group(1)] = parts[1:]
    return out


def git(*args: str, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def eprint(*a: Any) -> None:
    print(*a, file=sys.stderr)


# ---- the registry listing ----------------------------------------------------------------------------------------

def _n(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def adds(mf: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What a plugin adds to the app, in plain words (Browse shows it on the card)."""
    out: List[Dict[str, Any]] = []

    def add(kind: str, items: List[str], one: str, many: str, named: bool = True) -> None:
        if items:
            text = _n(len(items), one, many) + (": " + ", ".join(items) if named else "")
            out.append({"kind": kind, "count": len(items), "names": items, "text": text})

    contents = mf.get("contents") or {}
    add("skin", [os.path.basename(str(s).rstrip("/")) for s in contents.get("skins") or []], "skin", "skins", named=False)
    add("screen", [os.path.splitext(os.path.basename(v))[0] for v in contents.get("views") or []],
        "stream screen", "stream screens", named=False)
    add("scene-profile", [p.get("name", p.get("id", "")) for p in contents.get("sceneProfiles") or []],
        "scene profile", "scene profiles")
    caps = mf.get("capabilities") or []
    for cap, text in (("timer", "A timer"), ("voice", "Caller voices"), ("race-format", "Race formats"),
                      ("points", "A points system"), ("video-processor", "Video processing"),
                      ("video-source", "A video source"), ("ai", "An AI provider"), ("hardware", "Hardware control")):
        if cap in caps:
            out.append({"kind": cap, "count": 1, "names": [], "text": text})
    ui = mf.get("ui") or {}
    add("panel", [p.get("title", p.get("id", "")) for p in ui.get("panels") or []], "panel", "panels")
    c = mf.get("contributes") or {}
    add("page", [p.get("title", p.get("id", "")) for p in c.get("pages") or []], "page", "pages")
    add("scene-source", [s.get("name", s.get("id", "")) for s in c.get("sceneSources") or []], "stream scene", "stream scenes")
    add("scene-profile", [s.get("name", s.get("id", "")) for s in c.get("sceneProfiles") or []], "scene profile", "scene profiles")
    add("feed", [f.get("name", f.get("id", "")) for f in c.get("feeds") or []], "data feed for custom screens",
        "data feeds for custom screens")
    add("ai-tool", [t.get("title") or t.get("name", "") for t in c.get("tools") or []], "tool for AI agents", "tools for AI agents")
    add("webhook", [w.get("title") or w.get("id", "") for w in c.get("webhooks") or []], "inbound webhook", "inbound webhooks")
    if c.get("syncProvider"):
        name = c["syncProvider"].get("name", "")
        out.append({"kind": "event-sync", "count": 1, "names": [name], "text": f"Event sync with {name}"})
    add("destination", [d.get("name", d.get("id", "")) for d in c.get("destinations") or []], "place results go", "places results go")
    add("command", [x.get("label", x.get("id", "")) for x in c.get("commands") or []], "⌘K command", "⌘K commands")
    add("action", [a.get("title") or a.get("name", "") for a in mf.get("actions") or [] if not a.get("hidden")],
        "button", "buttons")
    settings = ((mf.get("settings") or {}).get("properties") or {})
    if settings:
        out.append({"kind": "settings", "count": len(settings), "names": [], "text": _n(len(settings), "setting", "settings")})
    return out


def permissions_text(mf: Dict[str, Any]) -> List[Dict[str, str]]:
    out = []
    hosts = mf.get("networkHosts") or []
    for p in mf.get("permissions") or []:
        text = PERMISSION_TEXT.get(p, p)
        if p == "network" and hosts:
            text = "Reach these websites, through fpv-race-pits: " + ", ".join(hosts)
        out.append({"permission": p, "text": text})
    for s in mf.get("apiScopes") or []:
        out.append({"permission": "api:" + s, "text": API_SCOPE_TEXT.get(s, s)})
    return out


def whats_new(folder: str) -> Optional[str]:
    """The newest section of the plugin's CHANGELOG.md (## headings), if it has one."""
    p = os.path.join(folder, "CHANGELOG.md")
    if not os.path.isfile(p):
        return None
    text = read_text(p)
    parts = re.split(r"^## .*$", text, flags=re.M)
    if len(parts) < 2:
        return None
    body = parts[1].strip()
    return body[:1000] or None


def sources() -> Dict[str, Dict[str, Any]]:
    """plugins/.sources.json (written by sources.py): folder name → {repo, path, tag, commit, id, version}."""
    path = os.path.join(ROOT, "plugins", ".sources.json")
    return load_json(path).get("sources", {}) if os.path.isfile(path) else {}


def source_of(folder: str) -> Optional[Dict[str, Any]]:
    """Where a fetched plugin folder came from (its own repository), or None for a folder made here."""
    if os.path.dirname(os.path.abspath(folder)) != os.path.join(ROOT, "plugins"):
        return None
    return sources().get(os.path.basename(folder))


def listing(folder: str, mf: Dict[str, Any], raw: str = RAW, repo_url: str = REPO_URL) -> Dict[str, Any]:
    """Everything Browse plugins needs about a plugin, before its package is known (search fields included).
    A plugin from its own repository links there, at the commit its package is built from."""
    folder_rel = rel(folder)
    src = source_of(folder)
    if src:
        sub = (src.get("path") or "").strip("/")
        raw = f"https://raw.githubusercontent.com/{src['repo']}/{src['commit']}/" + (sub + "/" if sub else "")
        tree = f"https://github.com/{src['repo']}/tree/{src['tag']}" + ("/" + sub if sub else "")
        blob = f"https://github.com/{src['repo']}/blob/{src['tag']}" + ("/" + sub if sub else "")
    else:
        raw = raw + folder_rel + "/"
        tree = f"{repo_url}/tree/main/{folder_rel}"
        blob = f"{repo_url}/blob/main/{folder_rel}"

    def url(p: Optional[str]) -> Optional[str]:
        if not p:
            return None
        return p if str(p).startswith("https://") else raw + p

    t = mf.get("type")
    min_app = mf.get("minAppVersion") or mf.get("minHostVersion")
    return {
        "id": mf["id"],
        "name": mf["name"],
        "version": mf["version"],
        "type": t,
        "description": mf.get("description", ""),
        "author": mf.get("author", ""),
        "license": mf.get("license"),
        "categories": list(mf.get("categories") or []),
        "keywords": list(mf.get("keywords") or []),
        "capabilities": list(mf.get("capabilities") or []),
        "permissions": list(mf.get("permissions") or []),
        "networkHosts": list(mf.get("networkHosts") or []),
        "apiScopes": list(mf.get("apiScopes") or []),
        "permissionsText": permissions_text(mf),
        "adds": adds(mf),
        "contentOnly": is_content_only(mf),
        "runtime": runtime_of(mf),
        "icon": url(mf.get("icon")),
        "screenshots": [url(s) for s in mf.get("screenshots") or []],
        "homepage": mf.get("homepage") or None,
        "sourceUrl": tree if src else (mf.get("sourceUrl") or tree),
        "readmeUrl": f"{blob}/README.md",
        "repo": src["repo"] if src else None,
        "commit": src["commit"] if src else None,
        "minAppVersion": min_app,
        "minHostVersion": min_app,
        "protocol": mf.get("protocol"),
        "whatsNew": whats_new(folder),
    }
