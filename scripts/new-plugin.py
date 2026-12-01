#!/usr/bin/env python3
"""Starts a new plugin from a template: copies templates/<type>/ to plugins/<name>/, fills in its id, name,
author and description, copies the current SDK, and adds you to .github/CODEOWNERS for it.

  python3 scripts/new-plugin.py --type overlay --id com.myclub.lap-board --name "Lap board" --author "My Club" --github my-github-name
  python3 scripts/new-plugin.py --type theme --id io.github.alice.neon --name "Neon" --github alice --description "…"
  python3 scripts/new-plugin.py --list

Then edit the files, and check it:  python3 scripts/validate.py plugins/<name> --smoke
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
    ap.add_argument("--github", help="your GitHub name, for CODEOWNERS (you review changes to your plugin)")
    ap.add_argument("--folder", help="where to make it (default plugins/<last part of the id>)")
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
    dest = os.path.abspath(args.folder or os.path.join(L.ROOT, "plugins", args.id.split(".")[-1]))
    if os.path.exists(dest):
        print(f"{L.rel(dest) if dest.startswith(L.ROOT) else dest} already exists: pick another --folder (the full id works: plugins/{args.id})", file=sys.stderr)
        return 1
    for f in L.plugin_folders():
        try:
            if L.load_json(os.path.join(f, "plugin.json")).get("id") == args.id:
                print(f"{args.id} is already used by {L.rel(f)}", file=sys.stderr)
                return 1
        except Exception:
            pass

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

    where = L.rel(dest) if dest.startswith(L.ROOT) else dest
    print(f"made {where}/ from templates/{args.type}/")
    if dest.startswith(os.path.join(L.ROOT, "plugins") + os.sep):
        owners = os.path.join(L.ROOT, ".github", "CODEOWNERS")
        if args.github:
            owners_list = list(dict.fromkeys([f"@{args.github.lstrip('@')}", "@bob9"]))
            line = f"{'/' + where + '/':<32}{' '.join(owners_list)}\n"
            text = L.read_text(owners) if os.path.isfile(owners) else ""
            if f"/{where}/ " not in text:
                with open(owners, "a", encoding="utf-8") as f:
                    f.write(("" if text.endswith("\n") or not text else "\n") + line)
                print(f"added /{where}/ to .github/CODEOWNERS for @{args.github.lstrip('@')}")
        else:
            print(f"! add a line to .github/CODEOWNERS:  /{where}/ @<your GitHub name> @bob9   (or pass --github)")
    print("\nnext:")
    print(f"  1. edit {where}/plugin.json (description, categories, keywords, screenshots) and its README.md")
    if L.is_content_only(mf):
        print(f"  2. replace the content, then draw or take a screenshot (scripts/make-preview.py)")
    else:
        print(f"  2. write the code, then run it:  python3 scripts/devhost.py {where} --race")
    print(f"  3. check it:  python3 scripts/validate.py {where} --smoke --run-tests")
    print("  4. open a pull request (docs/publishing.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
