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
JS = re.compile(
    r"""(?:\b(?:import|export)\s+[^;'"]{0,512}?\bfrom\s*|\bimport\s*|\b(?:import|require)\s*\(\s*)"""
    r"""(['"])(\.\.?/[^'"\r\n]{1,512})\1"""
)
LINK = re.compile(r"""\]\(\s*(?:<([^>\r\n]{1,512})>|([^\s)]{1,512}))""")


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
    for match in (JS if js else LINK).finditer(text):
        ref = match[2] if js else match[1] or match[2]
        ref = unquote(ref.partition("#")[0].partition("?")[0])
        if not ref or ref.startswith("/") or ":" in ref or "\\" in ref:
            continue
        path = posixpath.normpath(posixpath.join(posixpath.dirname(name), ref))
        if path in allowed:
            yield path
        elif js:
            candidates = [path + ext for ext in JS_EXTENSIONS]
            candidates += [path + "/index" + ext for ext in JS_EXTENSIONS]
            if path.endswith(".js"):
                candidates = [path[:-3] + ext for ext in (".ts", ".tsx")] + candidates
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
            if len(data) > MAX_BYTES or b"\0" in data:
                continue
            text = data.decode("utf-8-sig")
            edges = (_python(name, text, allowed) if ext == ".py" else
                     _relative(name, text, allowed, ext in JS_EXTENSIONS))
            graph[name] = sorted(set(edges) - {name})
        except (OSError, SyntaxError, ValueError, RecursionError, OverflowError):
            continue
    return graph
