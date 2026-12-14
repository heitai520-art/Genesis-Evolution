import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ge_graph


class GraphTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "project"
        self.root.mkdir()

    def build(self, sources):
        for name, body in sources.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(body if isinstance(body, bytes) else body.encode())
        return ge_graph.build(self.root, list(sources))

    def test_long_import_prefix(self):
        line = "from " + "x"*2000 + " import " + ",".join(["item"]*2000)
        self.assertEqual(self.build({"sample.py":line}), {"sample.py":[]})

    def test_python_imports(self):
        graph = self.build({
            "pkg/sub/app.py": "import os, pkg.helper as h\nfrom .. import helper\n"
                              "from .local import y\nfrom ... import outside\nimport pkg.sub.app",
            "pkg/helper.py": "from .sub import local", "pkg/sub/local.py": "",
            "outside.py": "", "main.py": "import pkg.sub",
            "pkg/sub/__init__.py": "raise RuntimeError('must not run')",
        })
        self.assertEqual(graph["pkg/sub/app.py"], ["pkg/helper.py", "pkg/sub/local.py"])
        self.assertEqual(graph["main.py"], ["pkg/sub/__init__.py"])

    def test_script_relative(self):
        graph = self.build({
            "src/main.ts": "import {a} from './a.js'; import './style.css'; export * from '../lib';"
                           "require('./c'); import('./c'); import 'elsewhere';",
            "src/a.ts": "", "src/c.js": "", "lib/index.tsx": "", "src/style.css": "",
            "elsewhere.js": "",
        })
        self.assertEqual(graph["src/main.ts"], ["lib/index.tsx", "src/a.ts", "src/c.js", "src/style.css"])

    def test_markdown_relative_only(self):
        graph = self.build({
            "README.md": "[link](docs/hello%20world.md#top) [self](README.md) [x](https://a.org)"
                         "[hidden](hidden.md) [escape](../README.md)",
            "docs/hello world.md": "[root](../README.md)",
        })
        self.assertEqual(graph, {"README.md": ["docs/hello world.md"], "docs/hello world.md": ["README.md"]})

    def test_malformed_and_oversized(self):
        graph = self.build({"a.py": "import b\n" + " " * ge_graph.MAX_BYTES,
                            "b.py": "import a\n?", "c.ts": b"import './d';\xff", "d.ts": ""})
        self.assertEqual(graph, {"a.py": [], "b.py": [], "c.ts": [], "d.ts": []})

    def test_links_and_escape(self):
        external = self.root.parent / "outside.py"
        external.write_bytes(b"import a")
        os.link(external, self.root / "link.py")
        (self.root / "a.py").write_bytes(b"import link")
        names = ["a.py", "link.py", "../outside.py", str(external), "a.py:stream", "missing.py"]
        self.assertEqual(ge_graph.build(self.root, names), {"a.py": []})

    def test_skip_comments_and_examples(self):
        text = """// import './a'
        /* require('./a') */
        const url = 'https://host'; const sample = "import './a'";
        const message = `require('./a')`;
        obj.require('./a'); import('./a' + id);
        import /* chunk */ ('./b');
        export { item } /* note */ from './c.js';
        """
        graph = self.build({"index.ts": text, "a.js": "", "b/index.ts": "", "c.ts": ""})
        self.assertEqual(graph["index.ts"], ["b/index.ts", "c.ts"])

    def test_literal_dynamic_import(self):
        graph = self.build({"ui.ts": "import(`./box`); import('./draw.jsx?raw'); import(`./${id}`)",
                            "box.ts": "", "draw.tsx": "", "${id}.js": ""})
        self.assertEqual(graph["ui.ts"], ["box.ts", "draw.tsx"])

    def test_markdown_references(self):
        text = """[See][Intro] [details][] [end]
[intro]: <dir/a file.md> "example"
[Details]: b.md#top
[END]: end.md
[unused]: no.md
"""
        graph = self.build({"a.md": text, "dir/a file.md": "", "b.md": "", "end.md": "", "no.md": ""})
        self.assertEqual(graph["a.md"], ["b.md", "dir/a file.md", "end.md"])

    def test_markdown_code_blocks_and_hidden_links(self):
        text = """`[a](a.md)` and ``[a](a.md)``
~~~text
[b](a.md)
~~~
```md
[c](a.md)
```
    [indented](a.md)
<!-- [hidden](a.md) -->
\\[escaped](a.md)
[real](file(v2).md 'notes')
"""
        graph = self.build({"doc.md": text, "a.md": "", "file(v2).md": ""})
        self.assertEqual(graph["doc.md"], ["file(v2).md"])
