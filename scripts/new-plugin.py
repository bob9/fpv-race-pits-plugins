#!/usr/bin/env python3
"""Starts a new plugin from a template, as its own repository: copies templates/<type>/ to ../<name>/ (next to this
checkout), fills in its id, name, author and description, copies the current SDK, adds a LICENSE and the
registry's check as a GitHub workflow, and makes it a git repository.

  python3 scripts/new-plugin.py --type overlay --id com.myclub.lap-board --name "Lap board" --author "My Club" --github my-github-name
  python3 scripts/new-plugin.py --type theme --id io.github.alice.neon --name "Neon" --github alice --description "…"
  python3 scripts/new-plugin.py --list

Then edit the files, and check it:  python3 scripts/validate.py ../<name> --smoke
Types: theme, scene (content only: no code), overlay, integration, timer, voice, ai-tool, automation, other.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frplib as L  # noqa: E402

CHECK_WORKFLOW = """# Checks this plugin the way the fpv-race-pits plugin registry does: plugin.json, the files, its tests and a run
# in a stand-in app. The registry runs the same check on every release before clubs see it.
name: Check
on: [push, pull_request]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "20" }
      - uses: bob9/fpv-race-pits-plugins@main
        with: { path: . }
"""

TEXT_EXT = {".json", ".md", ".mjs", ".js", ".py", ".html", ".frpview", ".txt", ".go", ".mod"}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "my-plugin"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--type", choices=list(L.TYPES), help="what kind of plugin")
    ap.add_argument("--id", help="reverse-DNS id you own: com.yourclub.thing or io.github.yourname.thing")
    ap.add_argument("--name", help="what the app shows, 40 characters or fewer")
    ap.add_argument("--author", default="", help="you or your club")
    ap.add_argument("--description", default="", help="20-300 characters on what it does for a club")
    ap.add_argument("--github", help="your GitHub name (for the next steps it prints)")
    ap.add_argument("--folder", help="where to make it (default ../<last part of the id>, next to this checkout)")
    ap.add_argument("--no-git", action="store_true", help="don't make it a git repository")
    ap.add_argument("--list", action="store_true", help="list the templates")
    args = ap.parse_args(argv)

    if args.list or not (args.type and args.id and args.name):
        for t, d in L.TYPES.items():
            print(f"  {t:12} {d['name']}: {d['description']}")
        if not args.list:
            print("\nneeds --type, --id and --name (see --help)")
            return 2
        return 0
    if not L.ID_RE.match(args.id):
        print(f"--id {args.id!r} must be lowercase reverse-DNS like com.yourclub.lap-board", file=sys.stderr)
        return 2
    if any(args.id.startswith(p) for p in L.RESERVED_ID_PREFIXES) and args.author != L.CORE_AUTHOR:
        print(f"ids starting with {', '.join(L.RESERVED_ID_PREFIXES)} are reserved; use a domain or GitHub name you own", file=sys.stderr)
        return 2
    src = os.path.join(L.ROOT, "templates", args.type)
    dest = os.path.abspath(args.folder or os.path.join(os.path.dirname(L.ROOT), args.id.split(".")[-1]))
    if os.path.exists(dest):
        print(f"{dest} already exists: pick another --folder", file=sys.stderr)
        return 1
    try:
        listed = {e["id"]: e for e in L.load_json(os.path.join(L.ROOT, "registry.json")).get("plugins", [])}
    except Exception:
        listed = {}
    if args.id in listed:
        print(f"{args.id} is already a plugin in the registry ({listed[args.id].get('repo') or listed[args.id].get('sourceUrl')})", file=sys.stderr)
        return 1

    tmf = L.load_json(os.path.join(src, "plugin.json"))
    old_id, old_name = tmf["id"], tmf["name"]
    old_short, new_short = old_id.split(".")[-1], args.id.split(".")[-1]
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("node_modules", "__pycache__", "*.pyc", ".*"))

    # The SDK, as it is now.
    for fn, sdk in (("fpvracepits.mjs", "sdk/js/fpvracepits.mjs"), ("fpvracepits.py", "sdk/python/fpvracepits.py")):
        if os.path.isfile(os.path.join(dest, fn)):
            shutil.copyfile(os.path.join(L.ROOT, sdk), os.path.join(dest, fn))

    # Names inside the files.
    skin_slug = slug(args.name)
    for dirpath, _, files in os.walk(dest):
        for fn in files:
            p = os.path.join(dirpath, fn)
            if os.path.splitext(fn)[1] not in TEXT_EXT or fn in ("fpvracepits.mjs", "fpvracepits.py"):
                continue
            s = L.read_text(p)
            t = s.replace(old_id, args.id).replace(f"templates/{args.type}", L.rel(dest) if dest.startswith(L.ROOT) else dest)
            t = t.replace(old_short + "__", new_short + "__").replace(f"# {old_name}\n", f"# {args.name}\n", 1)
            if t != s:
                L.write_text(p, t)

    # A theme's skin takes the plugin's name.
    mf = L.load_json(os.path.join(dest, "plugin.json"))
    if args.type == "theme":
        old_rel = mf["contents"]["skins"][0]
        new_rel = f"skins/{skin_slug}.json"
        os.rename(os.path.join(dest, old_rel), os.path.join(dest, new_rel))
        skin = L.load_json(os.path.join(dest, new_rel))
        skin.update(id=skin_slug, name=args.name, author=args.author or skin.get("author", ""),
                    description=args.description or skin.get("description", ""))
        L.dump_json(os.path.join(dest, new_rel), skin)
        mf["contents"]["skins"] = [new_rel]
        readme = os.path.join(dest, "README.md")
        L.write_text(readme, L.read_text(readme).replace(old_rel, new_rel).replace("my-theme.json", f"{skin_slug}.json"))

    mf["id"], mf["name"], mf["version"] = args.id, args.name, "1.0.0"
    if args.author:
        mf["author"] = args.author
    if args.description:
        mf["description"] = args.description
    L.dump_json(os.path.join(dest, "plugin.json"), mf)

    # Its own repository: a licence, the registry's check on every push, git.
    if mf.get("license") == "MIT" and not os.path.exists(os.path.join(dest, "LICENSE")):
        lic = L.read_text(os.path.join(L.ROOT, "LICENSE"))
        L.write_text(os.path.join(dest, "LICENSE"), re.sub(r"Copyright \(c\) (\d{4}) .*", lambda m: f"Copyright (c) {m.group(1)} {mf.get('author') or args.name}", lic, count=1))
    os.makedirs(os.path.join(dest, ".github", "workflows"), exist_ok=True)
    L.write_text(os.path.join(dest, ".github", "workflows", "check.yml"), CHECK_WORKFLOW)
    if not args.no_git and shutil.which("git"):
        L.git("init", "-q", "-b", "main", dest, check=False)

    where = os.path.relpath(dest)
    repo = f"{args.github.lstrip('@')}/{os.path.basename(dest)}" if args.github else f"<you>/{os.path.basename(dest)}"
    tools = os.path.relpath(L.ROOT, dest)
    print(f"made {where}/ from templates/{args.type}/")
    print("\nnext:")
    print(f"  1. edit {where}/plugin.json (description, categories, keywords, screenshots) and its README.md")
    if L.is_content_only(mf):
        print(f"  2. replace the content, then draw or take a screenshot (scripts/make-preview.py)")
    else:
        print(f"  2. write the code, then run it (from {where}):  python3 {tools}/scripts/devhost.py . --race")
    print(f"  3. check it (from {where}):  python3 {tools}/scripts/validate.py . --standalone --smoke --run-tests")
    print(f"  4. put it on GitHub as a public repository ({repo}) and publish a release tagged v{mf['version']}")
    print(f"  5. open a pull request here that adds \"{repo}\" to plugins.json (docs/publishing.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
