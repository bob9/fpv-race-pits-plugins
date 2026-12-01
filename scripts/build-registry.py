#!/usr/bin/env python3
"""Builds packages/ and registry.json from plugins/*. CI runs it when a pull request is merged; you don't need to.

  python3 scripts/build-registry.py            # build packages, write registry.json and the README table
  python3 scripts/build-registry.py --check    # exit 1 if registry.json or packages/ would change (nothing written)

Each plugin becomes packages/<id>-<version>.zip (Go plugins: one zip per platform, <id>-<version>-<os>-<arch>.zip,
built from the source with CGO off). Zips are deterministic — same files, same bytes, same sha256 — so a rebuild
never changes a published package. registry.json carries everything fpv-race-pits' Browse plugins needs: type,
categories, keywords, author, screenshots, permissions in plain words, what it adds, minAppVersion, and the
download (with sha256) — plus, once scripts/sign-packages.py has signed them with a key in sdk/keys/plugins.pub,
one signed artifact per platform (signedBy, artifacts). See docs/reference/registry.md.
"""
from __future__ import annotations

import argparse
import filecmp
import os
import re
import shutil
import sys
import tempfile
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frplib as L  # noqa: E402

SCHEMA_VERSION = 2
# The first fpv-race-pits that installs content-only plugins (themes and scene packs without code). Older apps
# would list them and fail to install, so the registry gives such entries this minimum. Set it when that app ships.
CONTENT_MIN_APP: Optional[str] = None


def signed_artifacts(pkg_dir: str, raw_packages: str, pid: str, version: str, zips: Dict[str, str],
                     trusted: List[str]) -> Optional[Dict[str, Any]]:
    """{signedBy, artifacts} when every platform's package has a signature by a trusted key for exactly this
    plugin, version, platform and sha256; otherwise None (the entry stays unsigned)."""
    artifacts, keys = {}, set()
    for plat in L.PLATFORMS:
        z = zips.get(plat) or zips.get("any")
        if not z:
            return None
        name = os.path.basename(z)
        sig_name = f"{name}.minisig" if plat in zips else f"{name}.{plat}.minisig"
        sig = os.path.join(pkg_dir, sig_name)
        info = L.minisig_info(sig) if os.path.isfile(sig) else None
        with open(z, "rb") as f:
            data = f.read()
        sha = L.sha256_bytes(data)
        if not info or info["keyId"] not in trusted or info["trustedComment"] != L.trusted_comment(pid, version, plat, sha):
            return None
        keys.add(info["keyId"])
        artifacts[plat] = {"url": raw_packages + name, "sha256": sha, "size": len(data), "minisig": sig_name}
    return {"signedBy": sorted(keys)[0], "artifacts": artifacts}


def build(out_root: str, log=print) -> Dict[str, Any]:
    pkg_dir = os.path.join(out_root, "packages")
    os.makedirs(pkg_dir, exist_ok=True)
    raw_packages = L.RAW + "packages/"
    trusted = L.trusted_key_ids()
    entries: List[Dict[str, Any]] = []
    keep = set()
    for folder in L.plugin_folders():
        mf = L.load_json(os.path.join(folder, "plugin.json"))
        e = L.listing(folder, mf)
        if L.is_go_plugin(folder, mf):
            zips = L.build_go_packages(folder, mf, pkg_dir, L.PLATFORMS, log=lambda s: log("  " + s))
        else:
            z = os.path.join(pkg_dir, f"{mf['id']}-{mf['version']}.zip")
            L.build_universal_package(folder, mf, z)
            zips = {"any": z}
        for z in zips.values():
            keep.add(os.path.basename(z))
        if "any" in zips:
            with open(zips["any"], "rb") as f:
                data = f.read()
            e["downloadUrl"] = raw_packages + os.path.basename(zips["any"])
            e["sha256"] = L.sha256_bytes(data)
            e["size"] = len(data)
        else:
            e["downloadUrl"], e["sha256"], e["size"] = None, None, None  # apps older than 1.2 skip it
        signed = signed_artifacts(pkg_dir, raw_packages, mf["id"], mf["version"], zips, trusted)
        e["signed"] = bool(signed)
        e["signedBy"] = signed["signedBy"] if signed else None
        if signed:
            e["artifacts"] = signed["artifacts"]
            keep.update(a["minisig"] for a in signed["artifacts"].values())
        elif "any" in zips:
            e["artifacts"] = None
        else:  # per-platform packages not signed (yet): listed, but only apps that take unsigned artifacts install them
            e["artifacts"] = {p: {"url": raw_packages + os.path.basename(z), "sha256": L.sha256_bytes(L.read_bytes(z)),
                                  "size": os.path.getsize(z), "minisig": None} for p, z in sorted(zips.items())}
        # Merged plugins were reviewed by the maintainers (apps before 1.2 show this as "Checked"; newer apps
        # check the signature instead).
        e["verified"] = True
        if e["contentOnly"]:
            e["protocol"] = _max_protocol(e.get("protocol"), "1.2")  # apps before 1.2 can't install contents
            if CONTENT_MIN_APP:
                e["minAppVersion"] = e["minHostVersion"] = _max_semver(e.get("minAppVersion"), CONTENT_MIN_APP)
        entries.append(e)
        log(f"{mf['id']} {mf['version']}: {', '.join(os.path.basename(z) for z in zips.values())}"
            f"{' (signed)' if signed else ''}")
    for f in sorted(os.listdir(pkg_dir)):
        if f not in keep and (f.endswith(".zip") or f.endswith(".minisig")):
            os.remove(os.path.join(pkg_dir, f))
            log(f"removed old {f}")
    entries.sort(key=lambda e: e["id"])
    return {
        "$comment": "The fpv-race-pits plugin registry. Built by scripts/build-registry.py from plugins/* when a pull "
                    "request is merged: don't edit by hand. Format: docs/reference/registry.md.",
        "schemaVersion": SCHEMA_VERSION,
        "repository": L.REPO_URL,
        "types": [{"id": t, "name": d["name"], "description": d["description"], "code": d["code"]} for t, d in L.TYPES.items()],
        "categories": L.categories(),
        "removed": sorted(L.removed(), key=lambda r: r["id"]),
        "plugins": entries,
    }


def _max_protocol(a: Optional[str], b: str) -> str:
    def key(v: Optional[str]):
        parts = (v or "1").split(".")
        return (int(parts[0]), int(parts[1]) if len(parts) > 1 else 0)
    return a if a and key(a) >= key(b) else b


def _max_semver(a: Optional[str], b: str) -> str:
    return a if a and not L.semver_gt(b, a) else b


def readme_table(registry: Dict[str, Any]) -> str:
    types = {t["id"]: t["name"] for t in registry["types"]}
    rows = ["| Plugin | Type | What it does |", "| --- | --- | --- |"]
    for e in registry["plugins"]:
        folder = e["sourceUrl"].split("/tree/main/")[-1]
        desc = e["description"].replace("|", "\\|")
        rows.append(f"| [**{e['name']}**]({folder}) | {types.get(e['type'], e['type'])} | {desc} |")
    return "\n".join(rows)


def write_outputs(root: str, registry: Dict[str, Any]) -> None:
    L.dump_json(os.path.join(root, "registry.json"), registry, pretty=False)
    readme = os.path.join(root, "README.md")
    if os.path.isfile(readme):
        text = L.read_text(readme)
        new = re.sub(r"(<!-- registry:start -->\n).*?(\n<!-- registry:end -->)",
                     lambda m: m.group(1) + readme_table(registry) + m.group(2), text, flags=re.S)
        if new != text:
            L.write_text(readme, new)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="only report whether anything would change")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    log = (lambda s: None) if args.quiet else (lambda s: print(s, file=sys.stderr))
    if not args.check:
        reg = build(L.ROOT, log)
        write_outputs(L.ROOT, reg)
        log(f"registry.json: {len(reg['plugins'])} plugins")
        return 0
    tmp = tempfile.mkdtemp(prefix="frp-registry-")
    try:
        # Signatures are made after merge: copy them in so the check sees the same signed state.
        os.makedirs(os.path.join(tmp, "packages"))
        src_pkg = os.path.join(L.ROOT, "packages")
        if os.path.isdir(src_pkg):
            for f in os.listdir(src_pkg):
                if f.endswith(".minisig"):
                    shutil.copy(os.path.join(src_pkg, f), os.path.join(tmp, "packages", f))
        shutil.copy(os.path.join(L.ROOT, "README.md"), os.path.join(tmp, "README.md"))
        reg = build(tmp, lambda s: None)
        write_outputs(tmp, reg)
        changed = []
        for f in ("registry.json", "README.md"):
            a, b = os.path.join(L.ROOT, f), os.path.join(tmp, f)
            if not os.path.isfile(a) or not filecmp.cmp(a, b, shallow=False):
                changed.append(f)
        have = set(os.listdir(src_pkg)) if os.path.isdir(src_pkg) else set()
        want = set(os.listdir(os.path.join(tmp, "packages")))
        for f in sorted(have ^ want):
            changed.append(f"packages/{f}")
        for f in sorted(have & want):
            if not filecmp.cmp(os.path.join(src_pkg, f), os.path.join(tmp, "packages", f), shallow=False):
                changed.append(f"packages/{f}")
        if changed:
            print("would change: " + ", ".join(changed))
            return 1
        print("registry.json and packages/ are up to date")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
