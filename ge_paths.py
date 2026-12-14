"""Resolve the organized source tree and the backward-compatible installed layout."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
GROUPS = {
    "learning": ("vault.py", "evolution.py", "matchskills.py", "trends.py"),
    "legacy": ("aftertask.py", "flow.py", "handoff.py", "lifecycle.py", "relay.py", "hook_text.py", "judge.py"),
    "experimental": ("route.py", "training.py", "training.cjs", "holdout.py", "holdout.cjs", "playwright_runtime.cjs"),
}
GROUP = {f: folder for folder, files in GROUPS.items() for f in files}


def source_path(root, rel):
    root = Path(root)
    if rel in GROUP and not (root / "vault.py").is_file() and (root / "learning" / "vault.py").is_file():
        return root / GROUP[rel] / rel
    return root / rel


def activate():
    if source_path(ROOT, "vault.py").parent != ROOT:
        for group in GROUPS:
            path = str(ROOT / group)
            if path not in sys.path:
                sys.path.append(path)
    return ROOT


def profile():
    """V2.2 and unmanaged installations preserve the previous feature set."""
    local_project = (ROOT.name == "genesis-v2" and ROOT.parent.name == ".codex"
                     and ROOT.parent.parent != Path.home().resolve())
    manifest = ROOT / ".ge-install.json"
    if manifest.is_symlink():
        raise ValueError("invalid_manifest")
    try:
        data = json.loads(manifest.read_bytes())
    except FileNotFoundError:
        if local_project:
            raise ValueError("invalid_manifest")
        return "advanced"
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError("invalid_manifest")
    mode = data.get("profile", "advanced")
    if mode not in ("basic", "standard", "advanced"):
        raise ValueError("invalid_profile")
    scope = data.get("scope", "global")
    if local_project and (scope != "project" or "profile" not in data):
        raise ValueError("invalid_manifest")
    if scope not in ("project", "global"):
        raise ValueError("invalid_scope")
    if scope == "project" and not ROOT.parent.parent.samefile(Path.cwd()):
        raise ValueError("project_mismatch")
    return mode

def scoped_prompt(text):
    """Rewrite only internally generated instructions for a project hook."""
    if ROOT.name == "genesis-v2" and ROOT.parent.name == ".codex" and ROOT.parent.parent != Path.home().resolve():
        return text.replace("$HOME/.codex/genesis-v2", "$PWD/.codex/genesis-v2")
    return text
