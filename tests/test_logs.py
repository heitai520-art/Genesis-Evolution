"""Synthetic files only. No access to live sessions or project logs."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ge_logs as logs


class LogSearch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "测试.log"

    def test_duplicates_context_and_output_size(self):
        raw = b"start\r\n" + b"ERROR repeated\r\n" * 10000 + b"ok\r\nerror final"
        self.path.write_bytes(raw)
        result = logs.search(self.path, "error", 20)
        self.assertEqual(result["input_bytes"], len(raw))
        self.assertEqual(result["matches"], 10001)
        first, last = result["rows"]
        self.assertEqual((first["line"], first["last_line"], first["count"]), (2, 10001, 10000))
        self.assertEqual((first["before"], first["after"]), ("start", "ERROR repeated"))
        self.assertEqual((last["line"], last["before"], last["after"]), (10003, "ok", ""))
        self.assertLess(len(json.dumps(result).encode()), len(raw) // 100)
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_private_hits_and_neighbors(self):
        lines = ["Authorization: Bearer hidden1", "error", "person@example.org",
                 "error password=hidden2", "error " + " " * 160 + "api_key=hidden3",
                 "error C:\\Users\\hidden4\\source", "-----BEGIN PRIVATE KEY-----",
                 "error hidden5", "-----END PRIVATE KEY-----", "error ghp_hidden6"]
        self.path.write_text("\n".join(lines), encoding="utf8")
        result = logs.search(self.path, "error", 5)
        self.assertEqual(result["matches"], 1)
        self.assertEqual(result["rows"][0]["after"], "[redacted]")
        self.assertNotIn("hidden", json.dumps(result))
        self.assertNotIn("example.org", json.dumps(result))

    def test_multiline_and_short_fields(self):
        self.path.write_bytes(b"pwd:\n  sampleValue\nerror\ndb_pass=sampleValue\npin=1234")
        self.assertEqual(logs.search(self.path,"sampleValue",2)["matches"],0)
        self.assertEqual(logs.search(self.path,"1234",2)["matches"],0)
        self.assertNotIn("sampleValue",json.dumps(logs.search(self.path,"error",2)))

    def test_limits_and_malformed_files(self):
        self.path.write_bytes(b"")
        self.assertEqual(logs.search(self.path, "x", 1)["rows"], [])
        for query, limit in [("", 1), ("  ", 1), ("x\n", 1), ("y"*129, 1),
                             ("x", 0), ("x", True), ("x", 21)]:
            with self.assertRaises(ValueError):
                logs.search(self.path, query, limit)
        for raw in (b"\xff", b"a\x00", b"x"*(logs.MAX_LINE+1)):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                logs.search(self.path, "x", 1)
        with self.path.open("wb") as stream:
            stream.truncate(logs.MAX_BYTES+1)
        with self.assertRaises(ValueError):
            logs.search(self.path, "x", 1)

    def test_unicode_literal_and_omission(self):
        self.path.write_bytes("错误[1]\n错误[2]\n错误[1]\n错误3".encode("utf-8-sig"))
        result = logs.search(self.path, "错误[", 1)
        self.assertEqual((result["matches"], result["omitted"]), (3, 1))
        self.assertEqual(result["rows"][0]["count"], 2)
        self.assertEqual(logs.search(self.path, "missing", 2)["matches"], 0)

    def test_wrong_type_and_alias(self):
        self.path.write_bytes(b"hello")
        sibling = self.path.with_suffix(".txt")
        sibling.write_bytes(b"hello")
        with self.assertRaises(ValueError):
            logs.search(sibling, "hello", 1)
        os.link(self.path, self.path.with_name("alias.log"))
        with self.assertRaises(ValueError):
            logs.search(self.path, "hello", 1)
