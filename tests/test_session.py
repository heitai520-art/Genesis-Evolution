"""Codex compatibility tests with fabricated metadata only."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ge_session as session


class SessionCompatibility(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.codex = self.home / ".codex"
        self.codex.mkdir()
        self.root = self.home / "工程 [1] #"
        self.root.mkdir()
        for ctx in (patch.object(Path, "home", return_value=self.home),
                    patch.object(Path, "cwd", return_value=self.root),
                    patch.dict(os.environ, CODEX_THREAD_ID="primary")):
            ctx.start()
            self.addCleanup(ctx.stop)

    def create(self, version=5, token="primary"):
        file = self.codex / f"state_{version}.sqlite"
        with closing(sqlite3.connect(file)) as db, db:
            db.execute("CREATE TABLE threads(id TEXT, agent_path TEXT, agent_role TEXT, source TEXT, cwd TEXT)")
            db.execute("INSERT INTO threads VALUES(?, '/root', NULL, NULL, ?)", (token, str(self.root)))
        return file

    def denied(self, code):
        self.assertEqual(session.probe(), (False, code))
        self.assertIsNone(session.current_role())
        with self.assertRaises(session.SessionError) as error:
            session.identity()
        self.assertEqual(str(error.exception), code)

    def test_read_only_and_legacy_project_key(self):
        file = self.create()
        before = file.read_bytes()
        self.assertEqual(session.probe(self.codex), (True, "ok"))
        stat = self.root.stat()
        key = [os.path.normcase(str(self.root)), stat.st_dev, stat.st_ino,
               getattr(stat, "st_birthtime_ns", 0)]
        self.assertEqual(session.identity(), ("lead", key, "primary"))
        with closing(sqlite3.connect(session.state_uri(), uri=True)) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM threads")
        self.assertEqual(file.read_bytes(), before)

    def test_missing_identity_or_storage_never_creates_database(self):
        self.denied("no_database")
        self.assertEqual(list(self.codex.iterdir()), [])
        self.create(4)
        self.denied("no_database")
        self.create()
        del os.environ["CODEX_THREAD_ID"]
        self.denied("no_thread")

    def test_highest_version_only_no_stale_fallback(self):
        self.create(5)
        self.create(9)
        self.create(10, "obsolete")
        self.denied("unknown_thread")
        with closing(sqlite3.connect(self.codex / "state_11.sqlite")) as db:
            db.execute("CREATE TABLE threads(id,agent_path,agent_role,cwd)")
        self.denied("unsupported_schema")
        (self.codex / "state_12.sqlite").write_bytes(b"invalid sqlite")
        self.denied("database_unavailable")
        self.create(13)
        self.assertEqual(session.current_role(), "lead")
        self.assertIn("state_13.sqlite?mode=ro", session.state_uri())

    def test_only_direct_children_of_same_project(self):
        file = self.create()
        source = json.dumps({"subagent": {"thread_spawn": {"parent_thread_id": "primary"}}})
        with closing(sqlite3.connect(file)) as db:
            db.execute("INSERT INTO threads VALUES('test', '/root/test', 'tester', ?, ?)",
                       (source, str(self.root)))
            db.commit()
            os.environ["CODEX_THREAD_ID"] = "test"
            self.assertEqual(session.identity()[::2], ("tester", "primary"))
            for change, value, code in [
                ("UPDATE threads SET agent_role=? WHERE id='test'", "guest", "invalid_role"),
                ("UPDATE threads SET agent_path=? WHERE id='test'", "/root", "invalid_role"),
                ("UPDATE threads SET source=? WHERE id='test'", "bad json", "invalid_parent"),
                ("UPDATE threads SET source=? WHERE id='test'", source.replace("primary", "test"), "invalid_parent"),
                ("UPDATE threads SET agent_role=? WHERE id='primary'", "reviewer", "invalid_parent"),
                ("UPDATE threads SET cwd=? WHERE id='primary'", str(self.home), "project_mismatch"),
                ("UPDATE threads SET cwd=? WHERE id='test'", str(self.home), "project_mismatch"),
            ]:
                with self.subTest(change=change, value=value):
                    db.execute(change, (value,))
                    db.commit()
                    self.denied(code)
                    db.execute("UPDATE threads SET agent_role='tester',agent_path='/root/test',source=?,cwd=? "
                               "WHERE id='test'", (source, str(self.root)))
                    db.execute("UPDATE threads SET agent_role=NULL,cwd=? WHERE id='primary'", (str(self.root),))
                    db.commit()

    def test_duplicate_identity_and_relative_path_are_rejected(self):
        with closing(sqlite3.connect(self.create())) as db:
            db.execute("UPDATE threads SET cwd='.'")
            db.commit()
            self.denied("project_mismatch")
            db.execute("INSERT INTO threads SELECT * FROM threads")
            db.commit()
            self.denied("unknown_thread")

    @unittest.skipUnless(os.name == "nt", "Windows extended path syntax")
    def test_extended_path_for_same_directory(self):
        with closing(sqlite3.connect(self.create())) as db, db:
            db.execute("UPDATE threads SET cwd=?", ("\\\\?\\" + str(self.root),))
        self.assertEqual(session.probe(), (True, "ok"))


if __name__ == "__main__":
    unittest.main()
