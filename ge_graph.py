"""Best-effort, bounded static dependencies between allowed project files."""
import ast
import os
from pathlib import Path
import posixpath
import re
import stat
from urllib.parse import unquote
import warnings


MAX_BYTES = 256 * 1024
JS_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")

JS_TOKEN = re.compile(
    r"""//[^\r\n]*|/\*.*?(?:\*/|\Z)|"(?:\\.|[^"\\\r\n])*(?:"|(?=[\r\n]|\Z))"""
    r"""|'(?:\\.|[^'\\\r\n])*(?:'|(?=[\r\n]|\Z))|`(?:\\.|[^`\\])*(?:`|\Z)"""
    r"""|[\w$]+|[^\s]""", re.S
)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
DEST = r"""(?:<([^>\r\n]{1,512})>|((?:[^()<>\s\\]|\([^()\s]{1,128}\)|\\[()]){1,512}))"""
TITLE = r"""(?:\s+(?:"[^"\n]*"|'[^'\n]*'|\([^)\n]*\)))?"""
DEFINITION = re.compile(r"^ {0,3}\[([^\[\]\n]{1,256})\]:\s*" + DEST + TITLE + r"\s*$")
LABEL = re.compile(r"(?<!\\)\[([^\[\]\n]{0,256})\](?:\[([^\[\]\n]{0,256})\])?")
INLINE = re.compile(r"\(\s*" + DEST + TITLE + r"\s*\)")


def _script_refs(text):
    """Tokenize once. Quoted examples, comments and computed specifiers are opaque."""
    tokens = [m[0] for m in JS_TOKEN.finditer(text) if not m[0].startswith(("//", "/*"))]
    for index, token in enumerate(tokens):
        if token not in ("import", "export", "require") or (index and tokens[index-1] == "."):
            continue
        i = index + 1
        if i >= len(tokens):
            break
        if token == "require" and tokens[i:i+2] == [".", "resolve"]:
            i += 2
            if i >= len(tokens):
                continue
        call = tokens[i] == "("
        if call:
            i += 1
            if token == "export" or i+1 >= len(tokens) or tokens[i+1] not in (")", ","):
                continue
        elif token == "require" or (token == "export" and tokens[i] not in ("{", "*", "type")):
            continue
        elif not tokens[i].startswith(("'", '"')):
            # Static declarations can span multiple lines, but stop at another declaration.
            while i < min(index + 256, len(tokens)) and tokens[i] not in (";", "import", "export", "from"):
                i += 1
            if i+1 >= len(tokens) or tokens[i] != "from":
                continue
            i += 1
        literal = tokens[i]
        if (4 <= len(literal) <= 514 and literal[0] == literal[-1]
                and (literal[0] in "'\"" or (call and literal[0] == "`" and "${" not in literal))
                and literal[1:].startswith(("./", "../"))):
            yield literal[1:-1]


def _markdown_refs(text):
    """Resolve used definitions after removing non-rendered code and comments."""
    definitions, uses = {}, set()
    fence = None
    lines = []
    for line in text.splitlines():
        marker = FENCE.match(line)
        if fence:
            if (marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
                    and not marker[2].strip()):
                fence = None
            continue
        if marker:
            fence = marker[1]
        elif not line.startswith(("    ", "\t")):
            lines.append(line)
    visible = re.sub(r"<!--.*?(?:-->|\Z)|(?<!`)(`{1,32})(?!`).*?(?<!`)\1(?!`)",
                     " ", "\n".join(lines), flags=re.S)
    for line in visible.splitlines():
        definition = DEFINITION.match(line)
        if definition:
            key = " ".join(definition[1].casefold().split())
            definitions.setdefault(key, definition[2] or definition[3])
            continue
        for label in LABEL.finditer(line):
            if label[2] is None and line.startswith("(", label.end()):
                inline = INLINE.match(line, label.end())
                if inline:
                    yield (inline[1] or inline[2]).replace(r"\(", "(").replace(r"\)", ")")
            else:
                uses.add(" ".join((label[2] or label[1]).casefold().split()))
    for key in uses.intersection(definitions):
        yield definitions[key]


def _file(root, name):
    """Reject noncanonical components, NTFS streams, reparse points and hardlinks."""
    if not isinstance(name, str) or "\\" in name or ":" in name or "\0" in name:
        return None
    path = root
    try:
        for part in name.split("/"):
            if (not part or part.endswith((".", " ")) or
                    re.fullmatch(r"(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[1-9¹²³])",
                                 part.partition(".")[0].rstrip(), re.I)):
                return None
            path /= part
            info = path.lstat()
            if (stat.S_ISLNK(info.st_mode) or
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                return None
        if (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and path.resolve(strict=True).is_relative_to(root)):
            return path, info
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def _python(name, text, allowed):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(text)
    package = name.split("/")[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name.replace(".", "/") for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level > len(package) or len(node.module or "") > 240:
                continue
            base = package[:len(package) + 1 - node.level] if node.level else []
            if node.module:
                base += node.module.split(".")
            prefix = "/".join(base)
            if len(prefix) > 240:
                continue
            modules = [prefix] if node.module else []
            modules.extend(prefix + "/" + alias.name for alias in node.names[:512]
                           if alias.name != "*" and len(alias.name) <= 240)
        else:
            continue
        for module in modules:
            for target in (module + "/__init__.py", module + ".py"):
                if target in allowed:
                    yield target
                    break


def _relative(name, text, allowed, js):
    for ref in (_script_refs(text) if js else _markdown_refs(text)):
        ref = unquote(ref.partition("#")[0].partition("?")[0])
        if not ref or ref.startswith("/") or ":" in ref or "\\" in ref:
            continue
        path = posixpath.normpath(posixpath.join(posixpath.dirname(name), ref))
        if path in allowed:
            yield path
        elif js:
            candidates = [path + ext for ext in JS_EXTENSIONS]
            candidates += [path + "/index" + ext for ext in JS_EXTENSIONS]
            stem, extension = posixpath.splitext(path)
            substitutions = {".js": (".ts", ".tsx"), ".jsx": (".tsx",),
                             ".mjs": (".mts",), ".cjs": (".cts",)}
            candidates = [stem + ext for ext in substitutions.get(extension, ())] + candidates
            for target in candidates:
                if target in allowed:
                    yield target
                    break


def build(root: Path, files: list[str]) -> dict[str, list[str]]:
    """No project imports or execution. Oversized or malformed nodes have no outgoing edges."""
    try:
        if getattr(root.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or root.is_symlink():
            return {}
        root = root.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return {}
    allowed = {name: path for name in files if (path := _file(root, name))}
    graph = {}
    for name in sorted(allowed):
        path, expected = allowed[name]
        graph[name] = []
        ext = path.suffix.lower()
        if ext not in JS_EXTENSIONS + (".md", ".markdown", ".py"):
            continue
        try:
            with path.open("rb") as source:
                current = os.fstat(source.fileno())
                if not os.path.samestat(current, expected) or current.st_nlink != 1:
                    continue
                data = source.read(MAX_BYTES + 1)
            graph[name] = _edges(name,data,allowed)
        except (OSError, SyntaxError, ValueError, RecursionError, OverflowError):
            continue
    return graph


def _edges(name,data,allowed):
    ext = posixpath.splitext(name)[1].lower()
    if len(data) > MAX_BYTES or b"\0" in data:
        return []
    text = data.decode("utf-8-sig")
    edges = (_python(name, text, allowed) if ext == ".py" else
             _relative(name, text, allowed, ext in JS_EXTENSIONS))
    return sorted(set(edges) - {name})


def from_snapshot(blobs):
    graph = {}
    for name,data in blobs.items():
        try:
            graph[name] = _edges(name,data,blobs)
        except (SyntaxError,ValueError,RecursionError,OverflowError):
            graph[name] = []
    return graph
