#!/usr/bin/env python3
"""Builds packages/<id>-<version>.zip for every plugins/<name>/plugin.json and writes registry.json.

Run it after adding or changing a plugin:  python3 scripts/build-registry.py
fpv-race-pits reads registry.json (Settings → Plugins → Browse) and installs a plugin by downloading its zip and
checking the sha256 written here.
"""
import hashlib, json, os, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/bob9/fpv-race-pits-plugins/main/"
FIXED = (1980, 1, 1, 0, 0, 0)  # the same zip for the same files, so the sha256 only changes with the plugin


def package(folder):
    with open(os.path.join(folder, "plugin.json")) as f:
        mf = json.load(f)
    name = f"{mf['id']}-{mf['version']}.zip"
    out = os.path.join(ROOT, "packages", name)
    files = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith((".", "node_modules", "__pycache__")))
        for fn in sorted(filenames):
            if not fn.startswith("."):
                files.append(os.path.join(dirpath, fn))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in files:
            info = zipfile.ZipInfo(os.path.relpath(path, folder), FIXED)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(path, "rb") as f:
                z.writestr(info, f.read())
    with open(out, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    run = ((mf.get("entry") or {}).get("run") or {}).get("default") or {}
    entry = {
        "id": mf["id"], "name": mf["name"], "version": mf["version"], "author": mf.get("author", ""),
        "description": mf.get("description", ""), "capabilities": mf.get("capabilities", []),
        "permissions": mf.get("permissions", []), "downloadUrl": RAW + "packages/" + name, "sha256": sha,
        "homepage": mf.get("homepage") or None, "verified": os.path.basename(folder) in VERIFIED,
    }
    if run.get("command") in ("node", "python3", "python", "deno", "bun"):
        entry["runtime"] = run["command"]
    return entry


VERIFIED = {"lap-ticker", "race-log"}  # checked by the fpv-race-pits team

if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "packages"), exist_ok=True)
    plugins = []
    base = os.path.join(ROOT, "plugins")
    for name in sorted(os.listdir(base)):
        folder = os.path.join(base, name)
        if os.path.isfile(os.path.join(folder, "plugin.json")):
            plugins.append(package(folder))
    index = {
        "$comment": "The fpv-race-pits plugin registry. Built by scripts/build-registry.py from plugins/*: don't edit by hand.",
        "plugins": plugins,
    }
    with open(os.path.join(ROOT, "registry.json"), "w") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"registry.json: {len(plugins)} plugins", file=sys.stderr)
