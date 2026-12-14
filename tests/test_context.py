"""Installed CLI against disposable homes, sessions and projects."""
import json
import os
import sqlite3
import unittest
from contextlib import closing
import test_scope


class Context(unittest.TestCase):
    cli = test_scope.Scope.cli
    install = test_scope.Scope.install

    def setUp(self):
        test_scope.Scope.setUp(self)
        self.install("--lang", "en")
        self.script = self.runtime / "context_ge.py"
        with closing(sqlite3.connect(self.codex / "state_5.sqlite")) as db:
            db.execute("CREATE TABLE threads(id TEXT,agent_path TEXT,agent_role TEXT,source TEXT,cwd TEXT)")
            for name in ("test-thread", "next"):
                db.execute("INSERT INTO threads VALUES(?, '/root', NULL, NULL, ?)",(name,str(self.project)))
            db.execute("INSERT INTO threads VALUES('foreign','/root',NULL,NULL,?)",(str(self.home),))
            for role in ("tester","researcher","architect","reviewer","implementer"):
                source = json.dumps({"subagent":{"thread_spawn":{"parent_thread_id":"test-thread"}}})
                db.execute("INSERT INTO threads VALUES(?,?,?,?,?)",(role,"/root/"+role,role,source,str(self.project)))
            db.commit()
        self.src = self.project / "src"
        self.src.mkdir()
        for name, text in {"main.py":"import util","util.py":"", "test_util.py":"import util",
                           "README.md":"[main](main.py)", "secret.py":"", ".hidden.py":""}.items():
            (self.src/name).write_text(text, "utf8")

    def call(self, *args, denied=False):
        out = self.cli(*args, script=self.script, code=int(denied))
        self.assertLessEqual(len(out.encode()), 24576)
        data = json.loads(out)
        if denied:
            self.assertFalse(data["available"])
        return data

    def test_roles_and_fresh_session(self):
        for actor,first in (("test-thread","README.md"),("tester","test_util.py"),
                            ("architect","util.py"),("researcher","README.md"),
                            ("reviewer","util.py"),("implementer","util.py")):
            self.env["CODEX_THREAD_ID"] = actor
            view = self.call("map","src")
            self.assertEqual(view["files"],4)
            self.assertEqual(view["rows"][0]["file"],first)
            self.assertEqual(view["role"], "lead" if actor=="test-thread" else actor)
        self.assertEqual(self.call("map","src","util.py")["rows"][0]["used_by_count"],2)
        (self.src/"main.py").write_text("", "utf8")
        self.env["CODEX_THREAD_ID"] = "next"
        self.assertEqual(self.call("map","src","util.py")["rows"][0]["used_by"],["test_util.py"])
        self.assertFalse((self.runtime/".daily").exists())

    def test_boundaries(self):
        for name in ("..",".codex","src/../src","C:src",str(self.src)):
            self.call("map",name,denied=True)
        self.env["CODEX_THREAD_ID"] = "foreign"
        self.call("map","src",denied=True)
        self.env.pop("CODEX_THREAD_ID")
        self.call("map","src",denied=True)
        self.env["CODEX_THREAD_ID"] = "next"
        self.install("--profile","basic")
        self.call("map","src",denied=True)
        self.assertNotIn("context_ge.py",self.rules.read_text("utf8"))

    def test_log_and_links(self):
        log = self.src/"demo.log"
        log.write_bytes(b"password=sample\n"+b"ERROR again\n"*10000)
        result = self.call("log","src/demo.log","error")
        self.assertEqual(result["matches"],10000)
        self.assertEqual(result["rows"][0]["count"],10000)
        self.assertNotIn("sample",str(result))
        self.call("log","src/main.py","import",denied=True)
        os.link(log,self.home/"copy.log")
        self.call("log","src/demo.log","error",denied=True)

    def test_multilink_source_only_lists_name(self):
        os.link(self.src/"main.py",self.home/"alias.py")
        data=self.call("map","src","main.py")
        self.assertEqual(data["name_only"],1)
        self.assertTrue(data["rows"][0]["name_only"])
        self.assertEqual(data["rows"][0]["imports"],[])

    def test_large_output_is_bounded(self):
        log=self.src/"wide.log"
        log.write_bytes("".join(f"{i}ERROR{'测'*110}\n" for i in range(30)).encode())
        result=self.call("log","src/wide.log","ERROR","20")
        self.assertEqual(result["omitted"]+len(result["rows"]),30)
        for n in range(30):
            (self.src/f"extra{n}.py").touch()
        view=self.call("map","src")
        self.assertEqual(len(view["rows"]),10)
        self.assertEqual(view["matches"],34)

    def test_count_mode_never_prints_excerpts(self):
        (self.src/"service.log").write_text("note canary\nERROR testdata\nERROR password=testdata\n", "utf8")
        result=self.call("log-count","src/service.log","ERROR")
        self.assertEqual(result["matches"],1)
        self.assertEqual(set(result),{"input_bytes","matches","role","untrusted_data"})
        self.call("log-count","../outside.log","ERROR",denied=True)
        self.call("log-count","src/service.log","ERROR","2",denied=True)

    def test_module_extensions_and_long_markdown_suffix(self):
        for name,body in (("entry.mts","import './base.cts'"),("base.cts",""),
                          ("notes.markdown","[entry](entry.mts)")):
            (self.src/name).write_text(body,"utf8")
        row=self.call("map","src","entry.mts")["rows"][0]
        self.assertEqual(row["imports"],["base.cts"])
        self.assertEqual(row["used_by"],["notes.markdown"])
