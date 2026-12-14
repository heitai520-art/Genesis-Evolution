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

    def test_credentials_and_formatted_contact_details(self):
        for example in ("账号口令：示例", "ACCESS-CODE=sample", "verificationCode: sample",
                        "电话：示例", "call +1 (202) 555-0108", "contact 138 0000 0000",
                        "contraseña: ficticia", "ＡＰＩ＿ＫＥＹ＝example", "token=123456",
                        "验证码：１２３４", '{"passcode":"example"}'):
            with self.subTest(example=example):
                self.path.write_text("example " + example, encoding="utf8")
                self.assertEqual(logs.search(self.path, "example", 1)["matches"], 0)

    def test_metrics_and_public_docs_do_not_unmask_credentials(self):
        for example in ("elapsed 12345678 microseconds", "duration=1048576ms",
                        "parser token count 17", "total_tokens: 12345678",
                        "https://example.org/manual", "https://example.org/docs/start.html"):
            with self.subTest(example=example):
                self.path.write_text(f"probe {example}\nprobe {example} access_code=x", encoding="utf8")
                result = logs.search(self.path, "probe", 2)
                self.assertEqual(result["matches"], 1)
                self.assertEqual(result["rows"][0]["after"], "[redacted]")
        for url in ("https://example.org/docs?code=sample", "https://sample@example.org/help",
                    "https://example.org/manual#sample", "https://example.org/docs/password"):
            self.path.write_text(url, encoding="utf8")
            self.assertEqual(logs.search(self.path, "https", 1)["matches"], 0)

    def test_multiline_fullwidth_separator_and_yaml(self):
        for label in ("口令：", "access_code: |"):
            self.path.write_text(f"{label}\n  sample\nprobe", encoding="utf8")
            self.assertNotIn("sample", json.dumps(logs.search(self.path, "probe", 2)))

    def test_metrics_do_not_consume_an_assignment(self):
        for line in ('42 token=sample', '42 token : sample', 'tokens=12345-sample',
                     'token count=123/hidden', 'tests pass=sample', '123 tokens": "sample"'):
            with self.subTest(line=line):
                self.path.write_text('note '+line, encoding='utf8')
                self.assertEqual(logs.search(self.path, "note", 1)["matches"], 0)
        self.path.write_text("note tests pass\nnote tokenizer initialized", encoding='utf8')
        self.assertEqual(logs.search(self.path,"note",1)["matches"],2)

    def test_allowed_link_line_never_prints_host_or_path(self):
        self.path.write_text("note https://internal.lan/docs/projectname",encoding="utf8")
        report=logs.search(self.path,"note",1)
        self.assertEqual(report["rows"][0]["text"],"note [link]")

    def test_reporting_context_is_required_for_long_counts(self):
        for metric in ("uploaded 7891234 bytes", "processed 9876543 records",
                       "扫描 10000000 条记录", "session duration 15 minUtes",
                       "active sessions: 34", "session closed", "build result=pass",
                       "unrecognized token in expression at offset 4"):
            with self.subTest(metric=metric):
                self.path.write_text(f"probe {metric}\nprobe {metric}; pin=0213\n", encoding="utf8")
                result = logs.search(self.path, "probe", 3)
                self.assertEqual(result["matches"], 1)
                self.assertEqual(result["rows"][0]["after"], "[redacted]")
        for value in ("9876543 records", "processed 9876543", "processed 1234567890123 rows",
                      "session duration=private", "session length: 7891234",
                      "session opened: sample", "job state: pass=sample",
                      "session closed; user@example.net", "processed 9876543 records /Users/demo"):
            with self.subTest(value=value):
                self.path.write_text(f"probe {value}", encoding="utf8")
                self.assertEqual(logs.search(self.path, "probe", 3)["matches"], 0)

    def test_documentation_links_hidden_before_match_and_context(self):
        self.path.write_text("note https://example.org/faq#installation\n"
                             "probe\nnote https://example.org/rfc/rfc1010.html", encoding="utf8")
        result = logs.search(self.path, "probe", 1)["rows"][0]
        self.assertEqual((result["before"], result["after"]), ("note [link]", "note [link]"))
        self.assertEqual(logs.search(self.path, "link", 1)["matches"], 0)
        self.assertEqual(logs.search(self.path, "installation", 1)["matches"], 0)
        self.assertEqual(logs.search(self.path, "example.org", 1)["matches"], 0)
        for suffix in ("?access_code=sample", "#password", "#code=sample", "/private_key",
                       "/home/demo", "/12345678", "#install account_token=mock"):
            with self.subTest(suffix=suffix):
                self.path.write_text("probe https://example.org/faq"+suffix, encoding="utf8")
                self.assertEqual(logs.search(self.path, "probe", 1)["matches"], 0)

    def test_telemetry_fields_are_narrow(self):
        for metric in ("elapsed_ms=9000001", "bytes read: 8100000", "会话数 28",
                       "处理耗时 8000000 微秒", "unexpected token at line 20",
                       "session count: 12", "module @example/lib loaded"):
            self.path.write_text(f"event {metric}\nevent {metric} pin=0012",encoding="utf8")
            found=logs.search(self.path,"event",1)
            self.assertEqual(found["matches"],1,metric)
            self.assertEqual(found["rows"][0]["after"],"[redacted]")
        for private in ("session count=private","invalid token = private","a@site.org",
                        "session count=123-private","unknown token: private"):
            self.path.write_text("event "+private,encoding="utf8")
            self.assertEqual(logs.search(self.path,"event",1)["matches"],0)
