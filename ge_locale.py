"""Local presentation settings. Never use a locale to choose a role or grant access."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def language(root=None):
    """Unmanaged copies and the original V2.1 manifest use Chinese."""
    path = (ROOT if root is None else Path(root)) / ".ge-install.json"
    if path.is_symlink():
        raise ValueError("Invalid Genesis Evolution manifest / 安装清单无效")
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return "zh"
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("language", "zh") not in ("zh", "en"):
        raise ValueError("Unsupported language / 不支持的语言")
    return data.get("language", "zh")


def help_text(tool):
    english = language() == "en"
    guides = "bug | web | review | test | db | win"
    roles = "lead | architect | researcher | implementer | reviewer | tester"
    if tool == "engineering":
        return ("Read a verified guide using your actual Codex role." if english else
                "以当前 Codex 角色读取校验过的工程指南。") + (
                "\nengineering.py ROLE SKILL\nROLE    " + roles + "\nSKILL   " + guides)
    if tool == "daily":
        return "\n".join([
            "Project regression checks. Run from the original Codex project root." if english else
            "项目回归检查。请从 Codex 会话启动时的项目根目录执行。",
            "daily.py guide ROLE SKILL    " + guides,
            "daily.py auto status         " + ("Check the project switch." if english else "查询当前项目开关。"),
            "daily.py auto on | off       " + ("Enable or stop automatic recording." if english else "开启或关闭自动记录。"),
            "daily.py status              " + ("Show pending and accepted checks." if english else "查看待审和已确认的检查。"),
            "daily.py auto SKILL TAG fail new | fail CASE | pass CASE",
            "daily.py preview ID          " + ("Preview affected policies." if english else "预览受影响策略。"),
            "daily.py evidence ID         " + ("Inspect the tester report." if english else "核对独立复测报告。"),
            "daily.py verify ID accept|reject CASE REVISION reproduced|not_reproduced pass|fail pass|fail MS",
            "daily.py stats               " + ("Per-ID outcomes." if english else "查看逐条效果统计。"),
            "daily.py retire | restore ID " + ("Retire or restore one reviewed check." if english else "停用或恢复单条已核验经验。"),
            "daily.py track SKILL         " + ("Count shown hints once per thread." if english else "按会话去重记录提示展示。"),
            "daily.py use ID              " + ("Record actual adoption." if english else "记录实际采用。"),
            "daily.py outcome ID success|failure [BEFORE AFTER]  " + ("Optional paired error counts." if english else "可附同组测试前后错误数。"),
            "daily.py negative ID         " + ("Flag user feedback for review." if english else "用户负面反馈，单条待复核。"),
            "daily.py pause | resume      " + ("Pause or resume learning." if english else "暂停或恢复学习。"),
            "daily.py forget              " + ("Permanently clear project learning data." if english else "永久清除项目学习数据。"),
            "Only a direct tester may verify pending checks." if english else "只有直属测试角色可以核验待审检查。"])
    if tool == "vault":
        return "\n".join([
            "Encrypted project skills. Use only in authorized projects." if english else "加密项目技能。仅在授权项目中使用。",
            "vault.py list | pending",
            "vault.py read ID | inspect ID",
            "Skill data retains its original language. New structured phrases must use 2–24 Chinese characters."
            if english else "已有技能保留原文。新增结构化短语必须为二至二十四个汉字。"])
    raise ValueError("Unknown tool")


ROLE_SCOPE = {
    "lead": "Define scope, owners and acceptance criteria. Verify the evidence before delivery.",
    "architect": "Specify contracts, data invariants, compatibility and rollback. Stay read-only unless assigned implementation work.",
    "researcher": "Verify the environment, versions and original evidence without edits. Label inferences.",
    "implementer": "Edit only assigned files, preserve other changes and run targeted checks.",
    "reviewer": "Look for counterexamples and regressions without editing. Cite locations and triggers.",
    "tester": "Derive independent expectations and failure cases in isolation. Leave production code unchanged.",
}
FOCUS = {
    "bug": "Capture the failing input before the fix and retest it alongside nearby counterexamples.",
    "web": "Repeat the user interaction at the affected viewport sizes and check the page state.",
    "review": "Reproduce the issue through a reachable path and check adjacent valid cases.",
    "test": "Check that the assertion catches a faulty variant and independently rerun the fixed version.",
    "db": "Verify the migration and restore on a consistent copy.",
    "win": "Verify the change and rollback in a temporary directory and a fresh process.",
}
CHECK = {
    "privacy": "Check standard output, errors and persisted data for sensitive input.",
    "boundary": "Test both limits, empty input and values just outside the limits.",
    "isolation": "Use a second isolated target to check for effects across projects.",
    "replay": "Repeat the same input and check for duplicate writes and stale results.",
    "restore": "Interrupt the operation and compare recovered state with the original contents.",
    "compat": "Cross-check old and new interfaces and include unsupported inputs.",
}
ROUTE = {
    "lead": "Distinguish the final state from retry results.",
    "architect": "Check batch identifiers and the terminal state contract.",
    "researcher": "Verify the cause lines and their source.",
    "implementer": "Limit the fix to its scope and preserve original evidence.",
    "reviewer": "Check for mixed batches and missing terminal states.",
    "tester": "Check line numbers and add counterexamples.",
}

# Display only. Stored training examples, version hashes and audit records stay canonical.
CARDS = {
    "bug": "For pagination, test an exact multiple of the page size, one less, one more and zero. A full final page must not create an empty page. Rerun identical inputs before and after the fix.",
    "web": "Compare root scrollWidth with viewport width for the same content on desktop and narrow screens. Check mobile grids, sidebars and unbreakable text even if desktop passes. Locate the overflowing element.",
    "review": "For insert-if-absent behavior, test a missing key and existing values 0, False, an empty string and None. Check membership separately from truthiness and verify that values are preserved.",
    "test": "Try a variant that succeeds but writes twice. Verify persisted counts, primary keys and contents. The test must fail on duplicate writes even if the return value is correct.",
    "db": "Save the primary-key-to-owner mapping before migration. Compare both directions after migration. Include a swap of two owners with no change to the row count. Stop the cutover on mismatch.",
    "win": "In a temporary directory, place a file with brackets next to one matching the wildcard. Use -LiteralPath. Check target contents and the neighboring file's hash before and after.",
}
EXAMPLES = {
    "train_bug_plus_one": "20 items at 10 per page give two pages",
    "train_bug_extra_full": "a full page at the end adds no empty page",
    "train_web_grid": "detect a fixed two-column grid at 375 px",
    "train_web_sidebar": "check a 510 px minimum width at 375 px",
    "train_review_truth": "preserve an empty string and False",
    "train_review_zero": "preserve zero instead of applying a default",
    "train_test_double": "fail on two writes despite success",
    "train_test_triple": "detect three writes in a CRLF file",
    "train_db_rotate": "detect rotated ownership",
    "train_db_swap": "detect swapped owners despite matching row counts",
    "train_win_wildcard": "preserve the neighboring file with numeric bracket patterns",
    "train_win_wildcard_cn": "preserve the neighboring file with Chinese bracket patterns",
}
