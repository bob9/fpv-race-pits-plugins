"""Tests for the registry's tools. Run: python3 -m unittest discover -s scripts -p "test_*.py" """
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import devhost  # noqa: E402
import frplib as L  # noqa: E402
import validate  # noqa: E402


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ARGS = argparse.Namespace(run_tests=False, smoke=False, package=False, all_platforms=False, standalone=True)
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c4944415408d763f8cfc0000003010100c9fe92ef0000000049454e44ae426082")

BASE = {
    "id": "com.example.test-plugin", "name": "Test plugin", "version": "1.0.0", "type": "other",
    "description": "A plugin the tests build, to check the checks.", "author": "Tests", "license": "MIT",
    "categories": ["examples"], "keywords": ["test"],
    "entry": {"run": {"default": {"command": "node", "args": ["main.mjs"]}}},
    "capabilities": ["events"], "permissions": [],
}
README = "# Test plugin\n\n" + "It does what the tests need, and this sentence makes the README long enough to count. " * 3


class Tmp(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="frp-test-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def plugin(self, mf=None, files=None, **over):
        folder = os.path.join(self.dir, "p")
        if os.path.exists(folder):
            shutil.rmtree(folder)
        os.makedirs(folder)
        m = dict(BASE if mf is None else mf)
        m.update(over)
        with open(os.path.join(folder, "plugin.json"), "w") as f:
            json.dump(m, f)
        files = {"README.md": README, "LICENSE": "MIT License\n", "main.mjs": "// test\n", **(files or {})}
        for name, data in files.items():
            if data is None:
                continue
            p = os.path.join(folder, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data if isinstance(data, bytes) else data.encode())
        return folder

    def check(self, folder):
        return validate.validate_folder(folder, {}, ARGS)

    def assertProblem(self, report, text):
        joined = "\n".join(report.errors)
        self.assertIn(text, joined, f"expected an error with {text!r}, got:\n{joined}")


class SchemaSubset(unittest.TestCase):
    def test_basics(self):
        s = {"type": "object", "required": ["a"], "properties": {"a": {"enum": [1, 2]}, "b": {"type": "string", "maxLength": 2}},
             "additionalProperties": False}
        self.assertEqual(L.schema_errors({"a": 1}, s), [])
        errs = L.schema_errors({"b": "abc", "c": 1}, s)
        self.assertTrue(any("a is required" in e for e in errs))
        self.assertTrue(any("at most 2" in e for e in errs))
        self.assertTrue(any("/c" in e for e in errs))

    def test_if_then_contains(self):
        s = {"if": {"required": ["t"], "properties": {"t": {"const": "timer"}}},
             "then": {"properties": {"caps": {"contains": {"const": "timer"}}}}}
        self.assertEqual(L.schema_errors({"t": "timer", "caps": ["timer"]}, s), [])
        self.assertTrue(L.schema_errors({"t": "timer", "caps": ["events"]}, s))
        self.assertEqual(L.schema_errors({"t": "other", "caps": []}, s), [])

    def test_booleans_are_not_numbers(self):
        self.assertTrue(L.schema_errors(True, {"type": "integer"}))
        self.assertEqual(L.schema_errors(3.0, {"type": "integer"}), [])

    def test_schema_examples(self):
        schema = L.manifest_schema()
        for folder in L.plugin_folders(include_templates=True):
            mf = L.load_json(os.path.join(folder, "plugin.json"))
            self.assertEqual(L.schema_errors(mf, schema), [], folder)
        # A 1.1 manifest (no listing fields) stays valid.
        old = {"id": "com.example.old", "name": "Old", "version": "1.0.0", "capabilities": ["events"],
               "entry": {"run": {"default": "bin/old"}}}
        self.assertEqual(L.schema_errors(old, schema), [])


class Semver(unittest.TestCase):
    def test_order(self):
        self.assertTrue(L.semver_gt("1.0.1", "1.0.0"))
        self.assertTrue(L.semver_gt("1.0.0", "1.0.0-beta.2"))
        self.assertTrue(L.semver_gt("1.0.0-beta.10", "1.0.0-beta.2"))
        self.assertFalse(L.semver_gt("1.0.0", "1.0.0"))
        self.assertIsNone(L.parse_semver("1.0"))


class TheRepository(unittest.TestCase):
    def test_every_plugin_and_template_passes(self):
        args = argparse.Namespace(run_tests=False, smoke=False, package=False, all_platforms=False, standalone=False)
        ids = {}
        for f in L.plugin_folders(include_templates=True):
            ids.setdefault(L.load_json(os.path.join(f, "plugin.json"))["id"], []).append(L.rel(f))
        for f in L.plugin_folders(include_templates=True):
            r = validate.validate_folder(f, ids, args)
            self.assertEqual(r.errors, [], L.rel(f))

    def test_types_match_the_schema(self):
        self.assertEqual(L.manifest_schema()["properties"]["type"]["enum"], list(L.TYPES))

    def test_categories_are_well_formed(self):
        ids = [c["id"] for c in L.categories()]
        self.assertEqual(len(ids), len(set(ids)))
        for c in L.categories():
            self.assertRegex(c["id"], r"^[a-z][a-z0-9-]{1,31}$")


class Rules(Tmp):
    def test_good_plugin(self):
        r = self.check(self.plugin())
        self.assertEqual(r.errors, [])

    def test_needs_a_type_and_categories(self):
        mf = {k: v for k, v in BASE.items() if k not in ("type", "categories")}
        r = self.check(self.plugin(mf))
        self.assertProblem(r, "type is required")
        self.assertProblem(r, "categories")

    def test_typos_are_named(self):
        r = self.check(self.plugin(screenshot=["a.png"]))
        self.assertProblem(r, "did you mean screenshots?")

    def test_bad_id_and_version(self):
        r = self.check(self.plugin(id="MyPlugin", version="1.0"))
        self.assertProblem(r, "reverse-DNS")
        self.assertProblem(r, "semver")

    def test_reserved_ids(self):
        self.assertProblem(self.check(self.plugin(id="dev.fpvracepits.mine")), "reserved")

    def test_network_needs_hosts_and_hosts_need_network(self):
        self.assertProblem(self.check(self.plugin(permissions=["network"])), "networkHosts")
        self.assertProblem(self.check(self.plugin(networkHosts=["example.org"])), "network")
        self.assertProblem(self.check(self.plugin(permissions=["network"], networkHosts=["https://example.org/x"])), "host name")

    def test_tools_need_actions(self):
        r = self.check(self.plugin(type="ai-tool", contributes={"tools": [
            {"name": "do_it", "description": "Does it, for the tests and nothing else.", "action": "missing"}]}))
        self.assertProblem(r, "isn't one of its actions")

    def test_type_rules(self):
        self.assertProblem(self.check(self.plugin(type="timer")), "/capabilities")
        self.assertProblem(self.check(self.plugin(type="automation")), "doesn't match any allowed form")

    def test_secrets_are_refused(self):
        hook = "https://discord.com/api/webhooks/123456789012345678/" + "a" * 60
        r = self.check(self.plugin(files={"main.mjs": f"const url = '{hook}';\n"}))
        self.assertProblem(r, "Discord webhook")

    def test_secret_settings_have_no_default(self):
        r = self.check(self.plugin(settings={"type": "object", "properties": {"key": {"type": "string", "format": "password", "default": "x"}}}))
        self.assertProblem(r, "secret setting can't have a default")

    def test_programs_are_refused_unless_declared(self):
        elf = b"\x7fELF" + b"\x00" * 64
        r = self.check(self.plugin(files={"tool": elf}))
        self.assertProblem(r, "a Linux program")
        sha = L.sha256_bytes(elf)
        r = self.check(self.plugin(files={"tool": elf}, bundledBinaries=[
            {"path": "tool", "sourceUrl": "https://github.com/example/tool", "sha256": sha, "why": "talks to the gate hardware"}]))
        self.assertEqual(r.errors, [])
        self.assertTrue(any("compiled file" in n for n in r.notes))

    def test_fake_pictures_are_refused(self):
        r = self.check(self.plugin(screenshots=["shot.png"], files={"shot.png": b"not a png at all"}))
        self.assertProblem(r, "shot.png")

    def test_review_notes(self):
        r = self.check(self.plugin(files={"main.mjs": "import { exec } from 'node:child_process';\nfetch('https://evil.example.net/x');\n"}))
        notes = "\n".join(r.notes)
        self.assertIn("starts other programs", notes)
        self.assertIn("calls the network directly", notes)
        self.assertIn("evil.example.net", notes)


class ContentPlugins(Tmp):
    SKIN = {"format": "frpskin/1", "id": "test-skin", "name": "Test", "version": "1.0.0",
            "look": {"mode": "dark", "colors": {"dark": {"accent": "#ff8800"}}}}
    VIEW = {"format": "fpv-race-pits-view", "version": 1, "view": {"name": "Board", "size": "1920x1080", "background": "transparent",
            "widgets": [{"id": "b", "type": "leaderboard", "col": 1, "row": 1, "colSpan": 3, "rowSpan": 6, "props": {}}]}, "assets": []}

    def theme(self, skin=None, files=None, **over):
        mf = {k: v for k, v in BASE.items() if k not in ("entry", "capabilities", "permissions")}
        mf.update(type="theme", categories=["branding"], screenshots=["shot.png"], contents={"skins": ["skins/test.json"]})
        mf.update(over)
        f = {"shot.png": PNG, "main.mjs": None, "skins/test.json": json.dumps(skin or self.SKIN)}
        f.update(files or {})
        return self.plugin(mf, files=f)

    def test_theme(self):
        self.assertEqual(self.check(self.theme()).errors, [])

    def test_theme_tokens_are_checked(self):
        bad = dict(self.SKIN, look={"mode": "neon", "colors": {"dark": {"accent": "orange", "sparkle": "#fff000"}}, "glow": 1})
        r = self.check(self.theme(bad))
        self.assertProblem(r, "mode must be one of")
        self.assertProblem(r, "must be a colour")
        self.assertProblem(r, "isn't a colour token")
        self.assertProblem(r, "is not a design token")

    def test_theme_runs_no_code(self):
        r = self.check(self.theme(files={"evil.js": "alert(1)"}))
        self.assertProblem(r, "can't carry code")
        r = self.check(self.theme(permissions=["network"], networkHosts=["x.org"]))
        self.assertTrue(r.errors)

    def test_theme_needs_a_screenshot(self):
        self.assertProblem(self.check(self.theme(screenshots=[])), "screenshot")

    def test_frpskin_packages_are_opened_and_checked(self):
        pkg = os.path.join(self.dir, "x.frpskin")
        with zipfile.ZipFile(pkg, "w") as z:
            z.writestr("skin.json", json.dumps(dict(self.SKIN, fonts=[{"family": "Mine", "asset": "mine.woff2"}])))
            z.writestr("assets/mine.woff2", b"wOF2" + b"\x00" * 40)
            z.writestr("preview.png", PNG)
        data = L.read_bytes(pkg)
        r = self.check(self.theme(contents={"skins": ["skins/test.frpskin"]}, files={"skins/test.frpskin": data, "skins/test.json": None}))
        self.assertEqual(r.errors, [])
        with zipfile.ZipFile(pkg, "w") as z:
            z.writestr("skin.json", json.dumps(self.SKIN))
            z.writestr("run.sh", "#!/bin/sh\n")
        r = self.check(self.theme(contents={"skins": ["skins/test.frpskin"]}, files={"skins/test.frpskin": L.read_bytes(pkg), "skins/test.json": None}))
        self.assertProblem(r, "unexpected file run.sh")

    def test_scene_views_are_checked(self):
        mf = {k: v for k, v in BASE.items() if k not in ("entry", "capabilities", "permissions")}
        mf.update(type="scene", categories=["streaming"], screenshots=["shot.png"], contents={"views": ["views/a.frpview"]})
        ok = self.plugin(mf, files={"shot.png": PNG, "main.mjs": None, "views/a.frpview": json.dumps(self.VIEW)})
        self.assertEqual(self.check(ok).errors, [])
        bad = json.loads(json.dumps(self.VIEW))
        bad["view"]["widgets"][0]["type"] = "hologram"
        bad["view"]["widgets"][0]["colSpan"] = 13
        r = self.check(self.plugin(mf, files={"shot.png": PNG, "main.mjs": None, "views/a.frpview": json.dumps(bad)}))
        self.assertProblem(r, "isn't a widget")
        self.assertProblem(r, "past the grid's columns")


class StandInApp(Tmp):
    def node_plugin(self, code, **over):
        return self.plugin(files={"main.mjs": code, "fpvracepits.mjs": L.read_text(os.path.join(L.ROOT, "sdk/js/fpvracepits.mjs"))}, **over)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_good_plugin_passes(self):
        folder = self.node_plugin('import { Plugin } from "./fpvracepits.mjs";\nconst p = new Plugin();\n'
                                  'p.onEvent("race.lap", () => {});\np.handle("action.hi", async () => ({ hi: 1 }));\nawait p.run();\n',
                                  subscribe=["race.lap"], actions=[{"name": "hi"}])
        res = devhost.smoke(folder)
        self.assertTrue(res["ok"], res)
        self.assertIn("events delivered", res["summary"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_printing_to_stdout_and_undeclared_calls_are_caught(self):
        folder = self.node_plugin('import { Plugin } from "./fpvracepits.mjs";\nconst p = new Plugin();\n'
                                  'process.stdout.write = process.stdout.write; console.error("fine");\n'
                                  'p.onReady(async () => { try { await p.notifyUser("hi"); } catch {} });\nawait p.run();\n')
        res = devhost.smoke(folder)
        self.assertFalse(res["ok"])
        self.assertTrue(any("notifications" in x for x in res["problems"]), res["problems"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_a_crash_is_caught(self):
        res = devhost.smoke(self.node_plugin("process.exit(3);\n"))
        self.assertFalse(res["ok"])

    def test_sample_params_fill_required_ones(self):
        mf = {"actions": [{"name": "x", "paramsSchema": {"type": "object", "required": ["pilot", "limit"],
                                                         "properties": {"pilot": {"type": "string"}, "limit": {"type": "integer", "minimum": 2}}}}]}
        self.assertEqual(devhost.sample_params(mf, "x"), {"pilot": "Zippy", "limit": 2})


class Packages(Tmp):
    def test_zips_are_deterministic(self):
        folder = self.plugin(files={"ui/index.html": "<p>hi</p>", "test/a.test.mjs": "// not shipped"})
        mf = L.load_json(os.path.join(folder, "plugin.json"))
        a, b = os.path.join(self.dir, "a.zip"), os.path.join(self.dir, "b.zip")
        L.build_universal_package(folder, mf, a)
        os.utime(os.path.join(folder, "main.mjs"), (1, 1))
        L.build_universal_package(folder, mf, b)
        self.assertEqual(L.read_bytes(a), L.read_bytes(b))
        names = zipfile.ZipFile(a).namelist()
        self.assertIn("ui/index.html", names)
        self.assertNotIn("test/a.test.mjs", names)

    def test_listing_has_the_search_fields(self):
        folder = os.path.join(L.ROOT, "templates", "ai-tool")  # plugins/ is only there once fetched
        e = L.listing(folder, L.load_json(os.path.join(folder, "plugin.json")))
        for k in ("type", "categories", "keywords", "author", "permissionsText", "adds", "screenshots", "sourceUrl", "minAppVersion"):
            self.assertIn(k, e)
        self.assertEqual(e["adds"][0]["kind"], "ai-tool")

    @unittest.skipUnless(shutil.which("minisign"), "needs minisign")
    def test_signatures_bind_plugin_version_platform_and_hash(self):
        br = load_script("build-registry")
        keydir = os.path.join(self.dir, "key")
        os.makedirs(keydir)
        subprocess.run(["minisign", "-G", "-W", "-p", os.path.join(keydir, "k.pub"), "-s", os.path.join(keydir, "k.key")],
                       check=True, capture_output=True)
        pub_line = L.read_text(os.path.join(keydir, "k.pub")).splitlines()[1]
        pub = os.path.join(keydir, "list.pub")
        L.write_text(pub, "# test\n" + pub_line + "\n")
        kid = L.trusted_key_ids(pub)
        pkg = os.path.join(self.dir, "pkgs")
        os.makedirs(pkg)
        z = os.path.join(pkg, "com.example.t-1.0.0.zip")
        L.write_text(z, "zip bytes")
        sha = L.sha256_bytes(b"zip bytes")
        for plat in L.PLATFORMS:
            subprocess.run(["minisign", "-S", "-s", os.path.join(keydir, "k.key"), "-m", z, "-x", f"{z}.{plat}.minisig",
                            "-t", L.trusted_comment("com.example.t", "1.0.0", plat, sha)], check=True, capture_output=True)
        signed = br.signed_artifacts(pkg, "https://x/", "com.example.t", "1.0.0", {"any": z}, kid)
        self.assertEqual(sorted(signed["artifacts"]), sorted(L.PLATFORMS))
        self.assertEqual(signed["signedBy"], kid[0])
        self.assertIsNone(br.signed_artifacts(pkg, "https://x/", "com.example.t", "1.0.1", {"any": z}, kid))  # another version
        self.assertIsNone(br.signed_artifacts(pkg, "https://x/", "com.example.t", "1.0.0", {"any": z}, ["0000000000000000"]))


class Scaffold(Tmp):
    def test_every_template_scaffolds_into_a_valid_plugin(self):
        np = load_script("new-plugin")
        for t in L.TYPES:
            dest = os.path.join(self.dir, t)
            with open(os.devnull, "w") as devnull:
                old = sys.stdout
                sys.stdout = devnull
                try:
                    code = np.main(["--type", t, "--id", f"io.github.tester.{t}-thing", "--name", f"My {t}",
                                    "--author", "Tester", "--folder", dest, "--no-git"])
                finally:
                    sys.stdout = old
            self.assertEqual(code, 0, t)
            r = self.check(dest)
            self.assertEqual(r.errors, [], t)
            self.assertEqual(L.load_json(os.path.join(dest, "plugin.json"))["id"], f"io.github.tester.{t}-thing")


class Preview(Tmp):
    def test_pictures(self):
        mp = load_script("make-preview")
        # The templates' (plugins live in their own repositories, so they aren't here unless fetched).
        for src in (os.path.join(L.ROOT, "templates/theme/skins/my-theme.json"),
                    os.path.join(L.ROOT, "templates/scene/views/race.frpview")):
            out = os.path.join(self.dir, "x.png")
            with open(os.devnull, "w") as devnull:
                old = sys.stdout
                sys.stdout = devnull
                try:
                    self.assertEqual(mp.main([src, "-o", out]), 0)
                finally:
                    sys.stdout = old
            self.assertTrue(L.read_bytes(out).startswith(b"\x89PNG"))



class TestPluginList(unittest.TestCase):
    """plugins.json: one repository per plugin (sources.py)."""

    def test_entries_take_strings_and_objects(self):
        S = load_script("sources")
        es = S.entries('{"plugins": ["a/b", {"repo": "c/d", "path": "plugin/", "approved": "1.2.0"}]}')
        self.assertEqual(es[0], {"repo": "a/b", "path": "", "version": None, "approved": None})
        self.assertEqual((es[1]["path"], es[1]["approved"]), ("plugin", "1.2.0"))

    def test_list_problems(self):
        S = load_script("sources")
        self.assertEqual(S.list_problems(S.entries('{"plugins": ["a/b", "c/d"]}')), [])
        bad = " ".join(S.list_problems(S.entries('{"plugins": ["c/d", "a/b", "a/b", "not a repo"]}')))
        for want in ("listed twice", "A-Z", "isn't a GitHub repository"):
            self.assertIn(want, bad)

    def test_the_real_list_is_well_formed(self):
        S = load_script("sources")
        self.assertEqual(S.list_problems(S.entries()), [])

    def test_more_permissions_are_named(self):
        br = load_script("build-registry")
        old = {"permissions": ["files"], "apiScopes": [], "networkHosts": []}
        self.assertEqual(br._widened(old, {"permissions": ["files"]}), [])
        self.assertEqual(br._widened(old, {"permissions": ["files", "network"], "networkHosts": ["example.com"]}),
                         ["network", "website example.com"])


class OwnRepoRules(Tmp):
    """Plugins from their own repositories: a licence file, and a go.mod that builds anywhere."""

    def test_licence_file_is_needed(self):
        r = self.check(self.plugin(files={"LICENSE": None}))
        self.assertTrue(any("add its text as LICENSE" in e for e in r.errors), r.errors)

    def test_local_replace_in_go_mod_is_refused(self):
        folder = self.plugin(files={"go.mod": "module x\n\ngo 1.24\n\nrequire github.com/bob9/fpv-race-pits-plugins/sdk/go v0.0.0\n\n"
                                              "replace github.com/bob9/fpv-race-pits-plugins/sdk/go => ../../sdk/go\n",
                                    "main.go": "package main\nfunc main() {}\n"})
        r = self.check(folder)
        self.assertTrue(any("only works on your computer" in e for e in r.errors), r.errors)

if __name__ == "__main__":
    unittest.main()
