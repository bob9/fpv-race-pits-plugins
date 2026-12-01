#!/usr/bin/env python3
"""Signs the registry's packages with the fpv-race-pits plugin key (minisign). CI runs it after a merge.

  PLUGIN_SIGNING_KEY="$(cat plugins-minisign.key)" python3 scripts/sign-packages.py
  python3 scripts/sign-packages.py --key-file ~/.config/fpv-race-pits/plugins-minisign.key

For every package in registry.json it writes one signature per platform whose trusted comment is exactly what the
app checks — "plugin:<id> <version> <os>-<arch> sha256:<hex>" — as packages/<zip>.<os>-<arch>.minisig (a
platform's own package: packages/<zip>.minisig). Signatures already there and correct are kept. Then run
build-registry.py again: it lists the signed artifacts.

No key (PLUGIN_SIGNING_KEY empty or unset): it says so and does nothing — packages stay unsigned and install as
"Not checked". A key that isn't in sdk/keys/plugins.pub is refused too: the app would reject its signatures, and an
entry with a signature the app rejects can't be installed at all. PLUGIN_SIGNING_PASSWORD is the key's password,
if it has one. Needs the minisign program (https://jedisct1.github.io/minisign/).
"""
from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frplib as L  # noqa: E402


def notice(msg: str) -> None:
    print(f"::notice::{msg}" if os.environ.get("GITHUB_ACTIONS") else msg)


def warning(msg: str) -> None:
    print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"warning: {msg}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--key-file", help="the minisign secret key (default: the PLUGIN_SIGNING_KEY environment variable)")
    ap.add_argument("--pub", default=os.path.join(L.ROOT, "sdk", "keys", "plugins.pub"), help="trusted public keys")
    ap.add_argument("--force", action="store_true", help="sign again even when a correct signature is there")
    args = ap.parse_args(argv)

    key_text = L.read_text(args.key_file) if args.key_file else os.environ.get("PLUGIN_SIGNING_KEY", "")
    if not key_text.strip():
        notice("No signing key (PLUGIN_SIGNING_KEY isn't set): packages stay unsigned and install as \"Not checked\".")
        return 0
    if not shutil.which("minisign"):
        print("minisign isn't installed (apt-get install minisign, brew install minisign)", file=sys.stderr)
        return 1
    trusted_ids = L.trusted_key_ids(args.pub)
    trusted = L.trusted_keys(args.pub)
    if not trusted_ids:
        warning("sdk/keys/plugins.pub lists no key yet, so the app trusts no signature: packages stay unsigned. "
                "Add the public key there (and to the app) first — docs/maintainers.md.")
        return 0
    registry = L.load_json(os.path.join(L.ROOT, "registry.json"))
    pkg_dir = os.path.join(L.ROOT, "packages")
    password = os.environ.get("PLUGIN_SIGNING_PASSWORD", "")

    tmp = tempfile.mkdtemp(prefix="frp-sign-")
    key_path = os.path.join(tmp, "key")
    try:
        with open(key_path, "w", encoding="utf-8") as f:
            f.write(key_text.strip() + "\n")
        os.chmod(key_path, stat.S_IRUSR | stat.S_IWUSR)
        made, kept, checked_key = 0, 0, False
        for e in registry["plugins"]:
            jobs = []  # (zip path, platform, signature path)
            if e.get("downloadUrl"):
                z = os.path.join(pkg_dir, os.path.basename(e["downloadUrl"]))
                jobs = [(z, p, f"{z}.{p}.minisig") for p in L.PLATFORMS]
            else:
                for p, a in sorted((e.get("artifacts") or {}).items()):
                    z = os.path.join(pkg_dir, os.path.basename(a["url"]))
                    jobs.append((z, p, z + ".minisig"))
            for z, plat, sig in jobs:
                if not os.path.isfile(z):
                    print(f"{os.path.basename(z)} is missing: run build-registry.py first", file=sys.stderr)
                    return 1
                sha = L.sha256_bytes(L.read_bytes(z))
                tc = L.trusted_comment(e["id"], e["version"], plat, sha)
                info = L.minisig_info(sig) if os.path.isfile(sig) else None
                if info and info["trustedComment"] == tc and info["keyId"] in trusted_ids and not args.force:
                    kept += 1
                    continue
                new = sig + ".new"  # only replaces a signature once the new one checks out
                r = subprocess.run(["minisign", "-S", "-s", key_path, "-m", z, "-x", new, "-t", tc,
                                    "-c", f"fpv-race-pits plugin {e['id']} {e['version']} for {plat}"],
                                   input=(password + "\n") if password else "", capture_output=True, text=True)
                if r.returncode != 0:
                    print(f"minisign failed for {os.path.basename(sig)}: {r.stderr.strip() or r.stdout.strip()}"
                          f"{' (the key has a password: set PLUGIN_SIGNING_PASSWORD)' if not password else ''}", file=sys.stderr)
                    return 1
                if not checked_key:
                    got = (L.minisig_info(new) or {}).get("keyId")
                    if got not in trusted_ids:
                        os.remove(new)
                        warning(f"the signing key ({got}) isn't in sdk/keys/plugins.pub ({', '.join(trusted_ids)}), so the app "
                                "would refuse its signatures: nothing signed. Add its public key there and to the app.")
                        return 0
                    checked_key = True
                ok = any(subprocess.run(["minisign", "-Vq", "-P", k, "-m", z, "-x", new], capture_output=True).returncode == 0
                         for k in trusted)
                if not ok:
                    os.remove(new)
                    print(f"{os.path.basename(sig)} doesn't verify with sdk/keys/plugins.pub", file=sys.stderr)
                    return 1
                os.replace(new, sig)
                made += 1
        print(f"signed {made} package signature(s), {kept} already signed")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
