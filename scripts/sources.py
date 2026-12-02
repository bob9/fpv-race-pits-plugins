#!/usr/bin/env python3
"""Fetches the plugins listed in plugins.json — each lives in its own GitHub repository — into plugins/.

  python3 scripts/sources.py                         # every listed plugin, at its latest release
  python3 scripts/sources.py --changed origin/main   # only what a pull request adds or changes in plugins.json
  python3 scripts/sources.py --only you/your-plugin  # one (or a few) repositories
  python3 scripts/sources.py --local ../             # use checkouts in ../<repo name>/ instead of GitHub (testing)

A plugin's code is never committed here: plugins/ is a scratch folder (git ignores it) that this script fills, and
validate.py and build-registry.py read. Each repository is taken at its latest published release (the newest
pre-release if it has no other), pinned to that release's commit; an entry in plugins.json can pin a version, or
name the folder that holds plugin.json. plugins/.sources.json records where every folder came from, so the
registry links each plugin to its own repository and the exact commit its package was built from.

Standard library only. Set GITHUB_TOKEN (CI does) for GitHub's higher rate limit.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import sys
import tarfile
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frplib as L  # noqa: E402

LIST_PATH = os.path.join(L.ROOT, "plugins.json")
OUT = os.path.join(L.ROOT, "plugins")
SOURCES = os.path.join(OUT, ".sources.json")
API = "https://api.github.com"
REPO_RE = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
# Changing these can change how every plugin is checked or built, so a pull request that touches them checks them all.
RULE_FILES = ("scripts/", "sdk/", "docs/plugin.schema.json", "categories.json", "removed.json")


class SourceError(Exception):
    pass


def entries(text: Optional[str] = None) -> List[Dict[str, Any]]:
    """plugins.json as a list of {"repo", "path", "version", "approved"}: a plain "owner/repo" string is the
    usual entry; an object adds options."""
    data = json.loads(text) if text is not None else L.load_json(LIST_PATH)
    out = []
    for e in data.get("plugins", []):
        e = {"repo": e} if isinstance(e, str) else dict(e)
        out.append({"repo": str(e.get("repo", "")), "path": str(e.get("path") or "").strip("/"),
                    "version": e.get("version"), "approved": e.get("approved")})
    return out


def list_problems(es: List[Dict[str, Any]]) -> List[str]:
    """What's wrong with plugins.json itself (no network)."""
    problems, seen = [], {}
    gone = {str(r.get("repo", "")).lower() for r in L.removed() if r.get("repo")}
    for e in es:
        repo = e["repo"]
        if not REPO_RE.match(repo):
            problems.append(f"plugins.json: {repo!r} isn't a GitHub repository (\"owner/name\")")
            continue
        key = (repo.lower(), e["path"])
        if key in seen:
            problems.append(f"plugins.json: {repo} is listed twice")
        seen[key] = True
        if repo.lower() in gone:
            problems.append(f"plugins.json: {repo} was removed from the registry (removed.json); it can't be listed again")
    names = [e["repo"] if not e["path"] else f"{e['repo']}/{e['path']}" for e in es]
    if names != sorted(names, key=str.lower):
        problems.append("plugins.json: keep the list in A-Z order (python3 scripts/sources.py --sort)")
    return problems


def _get(url: str, binary: bool = False) -> Any:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "fpv-race-pits-plugins"})
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise SourceError(f"GitHub answered {err.code} for {url}") from err
    except urllib.error.URLError as err:
        raise SourceError(f"couldn't reach GitHub ({err.reason})") from err
    return body if binary else json.loads(body)


def resolve(e: Dict[str, Any]) -> Dict[str, Any]:
    """The release to take: its tag and commit. Raises SourceError with a plain reason."""
    repo = e["repo"]
    info = _get(f"{API}/repos/{repo}")
    if not info:
        raise SourceError(f"{repo}: no such public repository on GitHub")
    if info.get("full_name") != repo:
        raise SourceError(f"{repo}: write it exactly as GitHub does: {info.get('full_name')}")
    if info.get("private"):
        raise SourceError(f"{repo}: the repository is private; the registry only lists public code")
    if e.get("version"):
        v = str(e["version"]).lstrip("v")
        rel = _get(f"{API}/repos/{repo}/releases/tags/v{v}") or _get(f"{API}/repos/{repo}/releases/tags/{v}")
        if not rel:
            raise SourceError(f"{repo}: plugins.json pins version {v}, but there's no release tagged v{v}")
    else:
        rel = _get(f"{API}/repos/{repo}/releases/latest")
        if not rel:  # no stable release: the newest pre-release
            rel = next((r for r in (_get(f"{API}/repos/{repo}/releases?per_page=20") or []) if not r.get("draft")), None)
        if not rel:
            raise SourceError(f"{repo}: publish a release first (GitHub → Releases → Draft a new release, tag v<version>)")
    tag = rel["tag_name"]
    commit = (_get(f"{API}/repos/{repo}/commits/{tag}") or {}).get("sha")
    if not commit:
        raise SourceError(f"{repo}: couldn't find the commit of release {tag}")
    return {"repo": repo, "path": e["path"], "tag": tag, "commit": commit, "archived": bool(info.get("archived"))}


def _extract(data: bytes, dest: str, sub: str) -> None:
    """A GitHub tarball's <sub> folder into dest: plain files and folders only (no links, nothing outside dest)."""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        for m in tf.getmembers():
            parts = m.name.split("/")[1:]  # drop GitHub's "<owner>-<repo>-<sha>/" folder
            if sub:
                if parts[: len(sub.split("/"))] != sub.split("/"):
                    continue
                parts = parts[len(sub.split("/")):]
            if not parts or parts == [""] or ".." in parts or not (m.isfile() or m.isdir()):
                continue
            target = os.path.join(dest, *parts)
            if m.isdir():
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            f = tf.extractfile(m)
            with open(target, "wb") as out:
                shutil.copyfileobj(f, out)
            if m.mode & 0o111:
                os.chmod(target, 0o755)


def fetch(e: Dict[str, Any], local: Optional[str] = None) -> Dict[str, Any]:
    """Puts one plugin in plugins/<folder>/ and returns its source record."""
    tmp = os.path.join(OUT, ".incoming")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    if local:
        src_dir = os.path.join(local, e["repo"].split("/")[1], e["path"])
        if not os.path.isfile(os.path.join(src_dir, "plugin.json")):
            raise SourceError(f"{e['repo']}: no plugin.json in {src_dir}")
        commit = L.git("-C", src_dir, "rev-parse", "HEAD", check=False).strip() or "local"
        tag = L.git("-C", src_dir, "describe", "--tags", "--exact-match", check=False).strip() or "local"
        src = {"repo": e["repo"], "path": e["path"], "tag": tag, "commit": commit, "archived": False}
        shutil.copytree(src_dir, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*L.SKIP_DIRS))
    else:
        src = resolve(e)
        data = _get(f"{API}/repos/{src['repo']}/tarball/{src['commit']}", binary=True)
        if not data:
            raise SourceError(f"{e['repo']}: couldn't download release {src['tag']}")
        _extract(data, tmp, e["path"])
    mf_path = os.path.join(tmp, "plugin.json")
    if not os.path.isfile(mf_path):
        where = f" in {e['path']}/" if e["path"] else " at the top of the repository"
        raise SourceError(f"{e['repo']}: release {src['tag']} has no plugin.json{where} (plugins.json can name its folder: \"path\")")
    try:
        mf = L.load_json(mf_path)
        pid, version = str(mf["id"]), str(mf["version"])
    except Exception as err:
        raise SourceError(f"{e['repo']}: plugin.json can't be read ({err})") from err
    if src["tag"] != "local" and src["tag"].lstrip("v") != version:
        raise SourceError(f"{e['repo']}: release {src['tag']} has plugin.json version {version}; tag the release v{version}")
    src.update(id=pid, version=version)
    folder = pid.split(".")[-1]
    if os.path.exists(os.path.join(OUT, folder)):
        folder = pid
    if os.path.exists(os.path.join(OUT, folder)):
        raise SourceError(f"{e['repo']}: the id {pid} is already taken by another listed plugin")
    os.rename(tmp, os.path.join(OUT, folder))
    src["folder"] = folder
    return src


def changed_entries(base: str, es: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
    """The entries a pull request adds or changes; None when it changes the rules or tools (check them all)."""
    diff = L.git("diff", "--name-only", f"{base}...HEAD", check=False).splitlines()
    diff += L.git("diff", "--name-only", check=False).splitlines()
    if any(f.startswith(RULE_FILES) for f in diff):
        return None
    try:
        old = {json.dumps(x, sort_keys=True) for x in entries(L.git("show", f"{base}:plugins.json", check=False) or '{"plugins": []}')}
    except ValueError:
        old = set()
    return [e for e in es if json.dumps(e, sort_keys=True) not in old]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--changed", metavar="BASE", help="only entries added or changed since this git ref (a pull request)")
    ap.add_argument("--only", nargs="+", metavar="OWNER/REPO", help="only these repositories")
    ap.add_argument("--local", metavar="DIR", help="take each plugin from DIR/<repo name>/ instead of GitHub")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any plugin can't be fetched (pull requests)")
    ap.add_argument("--sort", action="store_true", help="sort plugins.json A-Z and stop")
    args = ap.parse_args(argv)

    if args.sort:
        data = L.load_json(LIST_PATH)
        data["plugins"] = sorted(data["plugins"], key=lambda e: (e if isinstance(e, str) else e["repo"] + "/" + e.get("path", "")).lower())
        L.write_text(LIST_PATH, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        return 0
    es = entries()
    problems = list_problems(es)
    for p in problems:
        print(f"error: {p}")
    todo = es
    if args.changed:
        todo = changed_entries(args.changed, es)
        if todo is None:
            print("the rules or tools changed: fetching every plugin")
            todo = es
    if args.only:
        want = {r.lower() for r in args.only}
        todo = [e for e in todo if e["repo"].lower() in want]

    # plugins/ holds only what this run fetched.
    if os.path.isdir(OUT):
        for name in os.listdir(OUT):
            p = os.path.join(OUT, name)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(OUT, exist_ok=True)
    sources, failed = {}, []
    for e in todo:
        try:
            src = fetch(e, args.local)
            sources[src["folder"]] = src
            print(f"ok   {e['repo']} {src['tag']} ({src['commit'][:7]}) → plugins/{src['folder']}/"
                  + ("  (archived on GitHub)" if src.get("archived") else ""))
        except SourceError as err:
            failed.append({"repo": e["repo"], "error": str(err)})
            print(f"FAIL {err}")
    shutil.rmtree(os.path.join(OUT, ".incoming"), ignore_errors=True)
    L.dump_json(SOURCES, {"$comment": "Written by scripts/sources.py: where each folder came from.",
                          "sources": sources, "failed": failed})
    print(f"\n{len(sources)} fetched, {len(failed)} failed" if todo else "nothing to fetch")
    return 1 if problems or (args.strict and failed) else 0


if __name__ == "__main__":
    sys.exit(main())
