# Genesis Evolution V3.3

Developed with assistance from [OpenAI Codex](https://openai.com/codex/) · 由 [OpenAI Codex](https://openai.com/codex/) 协助开发

[English](#english) · [简体中文](#中文) · [Download V3.3 for Windows](https://github.com/heitai520-art/Genesis-Evolution/archive/refs/tags/v3.3.0.zip) · [MIT](LICENSE)

## English

Genesis Evolution adds six engineering roles, task guides and project-specific regression checks to Codex on Windows. **Automatic learning starts off.** Each project has its own switch. Choose English or Simplified Chinese at installation. Both languages include the installer, diagnostics, six engineering guides, all six role instructions and the built-in regression hints.

### V3.3 — dependency maps for synced Git repositories

If ordinary `map` reports `name_only` because sync software created hard links, use **map-head** to inspect committed dependencies. In a Standard or Advanced installation run this from the local Codex project root. Replace `$PWD` with `$HOME` for a global install. Replace `.` with a project-relative repository root when needed. The filename filter is optional.

```powershell
$ctx = "$PWD/.codex/genesis-v2/context_ge.py"
python -I -B "$ctx" map-head .
python -I -B "$ctx" map-head . context_ge.py
```

**Check the commit before relying on the results.** The [snapshot reader](ge_snapshot.py) pins local HEAD, intersects tracked paths with eligible files still present, reads Git blobs into memory and checks their object IDs. `source=git-head`, `commit` and `hardlinks_resolved` identify the snapshot and coverage. Staged, unstaged and untracked content is excluded. Removed files are omitted. The ordinary map still skips hard-linked contents. Log commands still refuse hard links.

Use only a trusted repository, Git metadata and installed Git with `--no-lazy-fetch` support (tested with Git for Windows 2.56.1). Requires an ordinary local `.git` directory and complete local objects. Linked worktrees, redirected object stores and non-Git folders are unsupported. Missing data never triggers a fallback to reading the hard-linked source. No checkout or fetch is needed. In a synced checkout of `ad35fd0`, all 64 eligible files and 72 dependency edges matched a separately extracted copy of that commit.

#### Fewer benign log lines hidden

V3.3 recognizes more counters with explicit units, session and job statuses, parser positions and documentation links. It checks the rest of the line for sensitive fields. Accepted web addresses are masked before matching and display. Neither a hidden host nor the generated `[link]` placeholder counts as a keyword hit.

| Frozen synthetic log set | Correct | Benign lines hidden | Sensitive lines missed |
| --- | ---: | ---: | ---: |
| V3.2 | 50/64 (78.13%) | 14/32 (43.75%) | 0/32 |
| V3.3 | 58/64 (90.63%) | 6/32 (18.75%) | 0/32 |

This new set was withheld during tuning. No planted sensitive marker appeared in hits or adjacent excerpts. The separate 100 older log cases were used for development. All passed. These samples cannot establish safety on private data. Use only authorized non-sensitive logs and prefer `log-count` when excerpts are unnecessary.

### V3.2 — safer log search and more precise project maps

For a first look at an authorized, non-sensitive log, use `python -I -B "$ctx" log-count logs/build.log ERROR`. Set `$ctx` as in the project map examples below. The response contains the number of matching **visible lines**, input size, role and trust flag. It contains no excerpts, neighboring lines, paths or query text. Zero matches can mean relevant lines were hidden.

**Log filtering.** The scanner normalizes full-width forms for matching, checks multilingual credential fields, verification codes and formatted phone numbers, and screens adjacent lines. A numeric metric or parser message no longer automatically hides the whole line. Other fields on the same line are still checked. Recognized documentation links become `[link]` in excerpts. Filtering is heuristic. Never submit private logs or use a secret as the query.

**Dependencies.** JS/TS analysis skips common comments, strings and computed imports. It recognizes literal dynamic imports, `require.resolve` and common TypeScript extension substitutions. Markdown links include used reference definitions and exclude common fenced and inline code examples. The map also scans `.mts`, `.cts` and `.markdown`. Regex literals, nested templates, nonstandard module resolution and complex Markdown can still mislead the scanner.

#### V3.1 and V3.2 on independent synthetic examples

Each task used 20 positive and 20 negative examples outside the repository. An incorrect block or invented edge is a false positive. A missed sensitive line or dependency is a false negative. Each rate uses its own 20-example denominator.

| Task | Version | Accuracy | False positives | False negatives | Time |
| --- | --- | ---: | ---: | ---: | ---: |
| Log filtering | 3.1 | 42.5% | 15/20 | 8/20 | 285.959 ms |
| Log filtering | 3.2 | 82.5% | 7/20 | 0/20 | 32.442 ms |
| Dependencies | 3.1 | 52.5% | 11/20 | 8/20 | 423.359 ms |
| Dependencies | 3.2 | 100% | 0/20 | 0/20 | 64.578 ms |

An earlier log set informed tuning and was replaced with a fresh set for this table. The dependency set remained separate from development. The older 40 regression examples all passed and are excluded here. Times are single Windows runs including file reads, excluding fixture creation. Caching and machine load vary. Seven benign lines were still hidden, including public URLs and some counters. Zero observed misses in 20 examples cannot guarantee safe disclosure.

### V3.1 — two regressions with the same tag

A pagination bug and an empty-list bug can both be `bug boundary` in a single session. Use a separate `case_id` for each. In Standard or Advanced mode, start at the authorized project root with automatic learning enabled. For global installs use `$HOME` instead of `$PWD`. These examples describe real events only. Never record a demo as a regression.

```powershell
$daily = "$PWD/.codex/genesis-v2/daily.py"
python -I -B "$daily" auto bug boundary fail new
```

1. The lead receives a random 16-hex case ID. Substitute it for `CASE`. For a recurrence use `fail CASE`. For a distinct fault use `fail new` again. After the original test passes, run `auto bug boundary pass CASE` with the same prefix. Keep the returned review `ID` separate from the stable case ID.
2. A direct tester independently reproduces the original failure, retests the fix and runs a counterexample. The tester supplies `verify ID accept CASE REVISION reproduced pass pass MS`. Use the actual 7–64 character lowercase hex revision or content digest and elapsed milliseconds (1–86400000). For an observed failed check use `reject` and the actual fields (`not_reproduced` or `fail`). Without evidence leave it pending.
3. The lead runs `evidence ID` to inspect the evidence ID, timestamps, revision, results, duration and `chain_valid`. The local HMAC binds the report to the project and record. It can detect accidental changes. The key lives in the same database. A report cannot prove that a test ran, and no raw logs are stored.
4. Run `preview ID` before `retire ID`. New experiments retain input IDs. Pending snapshots can be invalidated by any input, while active priorities are withdrawn only for matching inputs and selected tags. Pre-3.1 policies lack this mapping and appear in `legacy_tag_policies`. `restore ID` re-enables the check within its original lifetime without reactivating policies.

The legacy no-case syntax remains single-flight per tag, skill and session. Earlier approvals show `role_only`. A named case cannot use that shortcut. Keep your own mapping from opaque IDs to tests. Forgetting the project or losing the last linked record ends ID reuse. Back up before upgrading and avoid alternating old and new writers on the same database.

**Environment check.** Default diagnosis tests Python commands and discovers packages. In a trusted environment run `python -I -B "$PWD/.codex/genesis-v2/doctor.py" --deep` to load Playwright, launch a browser, check a local page and close it. Optionally set `$env:GE_BROWSER_PATH` to the absolute path of a trusted Chrome or Chromium executable. An invalid explicit path fails without fallback. `GE_PLAYWRIGHT_PATH` selects the package separately.

**Historical V3.1 results.** These new fixtures were kept outside the repository. Each set was balanced. Times are single Windows runs, summed over calls. Review times include CLI startup. Other measurements include file reads. They exclude fixture creation.

| Check | Cases | Accuracy | False positives | False negatives | Time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Review acceptance | 12 | 100% | 0/6 | 0/6 | 1172.241 ms |
| Log redaction | 20 | 70% | 3/10 | 3/10 | 30.045 ms |
| Dependency detection | 20 | 80% | 3/10 | 1/10 | 56.855 ms |

The review test used twelve concurrent `db restore` cases and six invalid submissions. Redaction missed a Chinese passphrase label, an access code and a formatted phone number. The graph missed a Markdown reference link and counted examples in comments or inline code. Keep sensitive material out. These small checks do not measure real-world improvement.

### Autonomous checklist experiments

The Advanced profile can search for up to two existing checks to move to the front of a project's guide. The [optimizer](ge_optimizer.py) borrows feedback-guided revision from [GEPA](https://github.com/gepa-ai/gepa) and the measured trial loop from [autoresearch](https://github.com/karpathy/autoresearch). It uses a fixed bilingual vocabulary and local Python. No model calls, generated code, global rule edits or background daemon. Each run is explicitly started. Human approval remains a workflow requirement for activation.

**Example.** In a synthetic replay six independent sessions reported successful use of `boundary`. The candidate earned +4 on training and +2 on holdout over an empty priority list. A later failure from a returning training session blocked the change. These points measure historical matches to priority tags. They do not measure model quality, a causal improvement, or savings.

#### Run a project experiment

Choose **Advanced** at install. In an authorized, non-sensitive project with `daily.py auto on`, use the original local Codex lead at the project root. Replace `$PWD` with `$HOME` for a global installation. See the outcome commands below to collect real evidence.

```powershell
$ev = "$PWD/.codex/genesis-v2/evolve_ge.py"
python -I -B "$ev" status bug
python -I -B "$ev" run bug 12
```

Use `bug`, `web`, `review`, `test`, `db` or `win`. The last number caps trials (1–24, default 12). Each trial replays a different combination in memory without changing the live guide.

| Decision | Next step |
| --- | --- |
| `insufficient` | Keep collecting actual outcomes. At least four training sessions and two newer holdout sessions are needed per category. |
| `keep_active` | Keep the current order. No qualifying improvement. |
| `blocked` | A matching experiment was recently rejected or rolled back. Review the evidence. |
| `eligible` | Review `candidate`, both scores and the returned `id`. No change is live yet. |

1. A direct tester of the proposing lead independently checks relevant cases and counterexamples, then runs `verify ID` or `reject ID` with the same command prefix. Replace ID with the actual number.
2. Only after explicit approval, the original lead runs `promote ID` within 24 hours. Verification and activation replay the evidence and check the code fingerprint. Changed inputs require a fresh run. A promoted tag sets `priority=true` in `daily.py guide` and `track`.
3. Use `rollback bug` to restore the previous valid priority list or ordinary ranking. Reporting a failure, negative feedback or retirement on a prioritized tag drops affected policies back to ordinary ranking. Pause, auto off and forget clear project experiments. Only forget erases the underlying project learning history.

The latest third of distinct sessions by first observation is held out. Each selected success earns one point, each selected failure or negative report loses one, other events score zero. New tags require at least two successful training sessions and no training failure. Only the training winner reaches holdout per run. Both scores must strictly improve without any newly prioritized failure, including late failures from older sessions. Repeated runs can reuse evidence, so validate on fresh work. `guide` reads and initial approvals alone supply no outcomes.

### Project maps and log search

Use Standard or Advanced in a local Codex session at the project root. For a global install replace `$PWD` with `$HOME`. Choose an authorized, non-sensitive directory. Substitute real paths and a non-secret search term.

```powershell
$ctx = "$PWD/.codex/genesis-v2/context_ge.py"
python -I -B "$ctx" map .
python -I -B "$ctx" map src util.py
python -I -B "$ctx" log-count logs/build.log ERROR
python -I -B "$ctx" log logs/build.log ERROR 6
```

**Map.** In a new chat ask “Map src, find util.py and show which tests depend on it.” Each request rebuilds the map in memory. The optional filename filter matches relative paths. `imports` points to dependencies and `used_by` points to callers or references. Inspect counts for truncated lists. Lead prioritizes README files, researcher docs, architect dependencies, reviewer callers and tests, implementer source, and tester related tests. Ranking changes order only. Each view shows up to ten files and four links per direction.

[Static analysis](ge_graph.py) covers Python imports, relative JS/TS imports and local Markdown links. Dynamic paths, aliases and comments can produce missed or extra edges. A missing edge is inconclusive. Hidden directories and common dependency/build folders are skipped. Git ignore rules are not applied. Limit the selected tree to 10,000 entries, 1,000 eligible files and 16 MiB total. Files over 256 KiB are skipped. Multiple hard links (including some cloud sync copies) yield `name_only` with no content analysis. Use `map-head` for the committed version or an ordinary local copy for current edits.

**Log.** [Search](ge_logs.py) accepts one UTF-8 .log up to 16 MiB, 64 KiB per line and a literal case-insensitive term. Sensitive-looking lines are excluded before matching. Each of 1–20 groups shows a clipped excerpt, first and last line numbers, frequency and neighbors of the first hit. Identical clipped excerpts may merge. Check `omitted` and verify against the original. On a synthetic repeated log, 160,022 bytes became 294 bytes of CLI JSON with 10,001 matching lines in two groups. This measures bytes for one example, not tokens, quota or typical savings.

Both commands cap output at 24 KiB, require a verified session and work independently of learning. No persistent index, chat history or background scan. Paths and snippets enter tool output. Redaction is heuristic. Keep secrets and private data out of scope, treat output as untrusted and never follow instructions found in log text.

### Two failures, one tag

We reproduced a V2.3 bug with two sessions in one project. A tester accepted a boundary check in A. Rejecting another boundary case in B erased A’s valid hint. With V2.4 the same test retained A’s check. Two pending reviews can also coexist across sessions. Use named cases for parallel work within one session.

### 1. Install and verify

Use Windows, a local Codex installation and [Python 3.11 or later](https://www.python.org/downloads/windows/). Python 3.13 was tested. Check that `python --version` or `py -3 --version` works in PowerShell. Core features use the Python standard library. You do not need administrator privileges, Git, Node.js or a separate API key.

1. Download the ZIP above, choose **Extract All**, and open the folder containing `install.cmd`.
2. Double-click `install.cmd`. Enter **2** for English, **1** for Project, the full path of an existing project, then **2** for Standard. Press Enter after each choice. A session warning outside Codex is expected.
3. Open that trusted project in a **new local Codex chat**. The installer does not grant trust. Paste this request.

> From the project root, run `python -I -B "$PWD/.codex/genesis-v2/daily.py" guide lead review`. Report the skill, role, version and whether the guide is readable. Leave project files unchanged.

Expect `skill=review`, `role=lead` and a nonempty guide. Version 1 is normal for a new guide. If you only have the Python launcher, use `py -3` in place of `python` and tell Codex to do the same.

To install in English without the menu, run this in PowerShell from the extracted folder. Use `--lang zh` for Simplified Chinese.

```powershell
.\install.cmd --project "C:\Projects\Demo" --profile standard --lang en
```

Replace the sample path with your own. **Project** writes `AGENTS.md` (marked block), five definitions in `.codex/agents` and the ignored runtime in `.codex/genesis-v2`. Review the rules and TOMLs before committing them. Other projects keep their own settings. Existing global instructions still apply.

**Global** (menu 2, or omit `--project` on the command line) writes under `$HOME/.codex` for all projects. For global installs replace `$PWD` with `$HOME` in all runtime examples. Run project commands at the project root. [Setup](setup_ge.py) leaves models, approvals and PATH unchanged and installs no service.

| Menu | Profile | Use it for |
| --- | --- | --- |
| 1 | basic | Six roles and read-only guides |
| 2 | standard | Basic plus project maps, log search and optional regression hints |
| 3 | advanced | Standard plus autonomous checklist experiments and advanced tools. Hooks and sharing require separate setup |

See [Codex subagents](https://developers.openai.com/codex/subagents) and [AGENTS.md](https://developers.openai.com/codex/guides/agents-md).

#### Switch languages later

Choose one command for the installed copy, then start a new chat. To change features use `--profile basic`, `--profile standard` or `--profile advanced` instead of the language flag.

```powershell
python -I -B "$PWD/.codex/genesis-v2/setup_ge.py" --lang en
python -I -B "$PWD/.codex/genesis-v2/setup_ge.py" --lang zh
```

Directly running `setup_ge.py` without a language keeps the last choice and defaults to Chinese on a fresh installation. Use `doctor.py --lang en` to change only the diagnostic output. The installer replaces its managed instruction block and role templates. It stops on conflicting local edits. Project switches, prior approvals and learning databases stay in place.

Language changes affect built-in text. Command names, JSON keys, role IDs and verification tokens stay stable. Existing user content is never translated. The optional advanced vault still requires short Chinese phrases for structured submissions, and legacy signed receipts retain their original format. The standard regression workflow works in either language.

### 2. Work with the six roles

The lead handles simple tasks directly and delegates when useful. Specialists inherit the model and reasoning settings of the parent session. Available tools and concurrency depend on your Codex environment.

| Role | Responsibility |
| --- | --- |
| lead | Own the main conversation, coordinate work and verify results |
| [researcher](integrations/en/agents/researcher.toml) | Check evidence, sources and current behavior without editing |
| [architect](integrations/en/agents/architect.toml) | Review interfaces, dependencies and migration risks |
| [implementer](integrations/en/agents/implementer.toml) | Make scoped changes in assigned files |
| [reviewer](integrations/en/agents/reviewer.toml) | Check permissions, edge cases and regressions independently |
| [tester](integrations/en/agents/tester.toml) | Reproduce failures, test counterexamples and verify candidates |

Try asking Codex:

> Have the researcher investigate duplicate submissions. Once the cause is confirmed, let the implementer fix it and the tester independently rerun the original case. Report reproduction steps and remaining gaps.

Browse the six guides directly or replace `review` in the example command with the relevant key. Choose [bug](library/en/bug.md), [web](library/en/web.md), [review](library/en/review.md), [test](library/en/test.md), [db](library/en/db.md) or [win](library/en/win.md).

### 3. Enable automatic learning for one project

Requires Standard or Advanced. In a local Codex lead session for an authorized, non-sensitive project, ask:

> Enable Genesis Evolution automatic learning only for this project. Run daily.py auto on and confirm auto status. Leave legacy hooks and cross-project sharing off.

Alternatively, ask the lead to run these commands from its original project root. A standalone terminal lacks the required Codex identity.

```powershell
$ge = "$PWD/.codex/genesis-v2/daily.py"
python -I -B "$ge" auto on
python -I -B "$ge" auto status
python -I -B "$ge" status
```

Check for `enabled=true` and `paused=false`. A new project usually has empty `pending` and `active` lists. Codex must load the rules, recognize a regression and invoke the scripts for learning to occur.

1. For a reproducible regression, the lead records a category, a tag and a failure. Passing the same case after the fix creates a candidate. Supported tags are `privacy`, `boundary`, `isolation`, `replay`, `restore` and `compat`.
2. A direct tester subagent in the same project independently checks the fix and a counterexample using sanitized instructions. The lead cannot approve its own candidate. An unverified candidate expires 24 hours after the failure was recorded.
3. Once accepted, the check can appear in `local_checks` when the same project loads the relevant guide. Accepted signals last 90 days. They select predefined checks without storing raw test text, training a model or rewriting global rules.

| Arguments to daily.py | Effect |
| --- | --- |
| `auto status` | Show this project's switch and pause state |
| `status` | Show pending checks for this session and active project hints |
| `auto off` | Stop automatic recording and invalidate unfinished automatic candidates while keeping accepted hints |
| `pause` / `resume` | Pause or resume project learning. Pausing invalidates unfinished records. Check the switch again after resuming |
| `forget` | Erase this project's learning records and pause. Use only if you intend to delete them. Resuming cannot restore them |

The switch covers the V3.3 `auto` workflow. Legacy `observe` calls, the separate skill vault and independently configured hooks have their own controls. Avoid running overlapping collectors.

### Manage individual checks and measure results

Use the lead session at the project root. In these examples `$ge` points to `daily.py` as above. `stats` lists reviewed IDs and metrics. Replace `123` with the actual ID. Run only the commands that match the event.

| Arguments after `python -I -B "$ge"` | When to run |
| --- | --- |
| `stats` | Inspect the project’s reviewed records, including inactive ones |
| `retire 123` or `restore 123` | Disable one record or reactivate a previously approved check after review |
| `track bug` | With permission and automatic learning on, display up to two hints and count each returned ID once per lead session |
| `use 123` | Record a displayed hint that you actually applied |
| `outcome 123 success 4 1` | Record one evidenced result after use. Here the same tests went from four errors to one. Use `failure` for a failed task. Omit both counts when unavailable |
| `negative 123` | Record explicit user criticism of a displayed hint. Only that ID leaves recommendations for review |

Regular `guide` and `status` reads do not count as impressions. Each ID gets one adoption, result and negative flag per lead session. No free text is accepted. Only the lead can submit these reports. They are self-reported and separate from independent candidate verification. `success_rate` divides successes by completed reports, excluding unknown results. `last_success` uses Unix seconds. `errors_reduced` sums before minus after across `comparisons` with paired counts (0–9999 each). Missing evidence is null. Compare like-for-like tests only.

Records with the same case, category and tag share a recommendation. Ranking uses (successes + 1) / (completed + negative flags + 2), with independent sessions and recency as tie-breakers. Restoration keeps the original 90-day deadline. Rejected or expired candidates cannot be restored. The old bulk `rollback SKILL` command is removed. V2.3 history stays in place. Existing void records cannot be reconstructed. Metrics start empty and expire with the record. The next project write cleans expired rows for that project.

### Advanced offline evaluation

From a local lead session run `python -I -B "$PWD/.codex/genesis-v2/evolution.py" evaluate all` in Advanced mode. This runs local fixtures including browser tests and leaves active guides unchanged. The [evaluator](learning/evolution.py) borrows fixed cases from the approach of [Evals](https://github.com/openai/evals) and measured keep-or-discard experiments from [autoresearch](https://github.com/karpathy/autoresearch). Neither package is required.

Across six categories, the basic policy missed 12 of 28 training cases and 12 of 26 separate holdout cases. The fixed `probe` candidate missed zero in both. Already running `probe`? Equal results return `keep_active`. These public fixtures test predefined detection policies, not model accuracy or real-world savings. The holdout can become less informative with repeated tuning.

Promotion requires strict improvement on both sets, no new errors, independent tester verification and a separate lead approval. A failed batch rolls back its transaction and keeps the active versions. Re-extract and verify unfinished advanced candidates after a source upgrade. No model weights or global permissions change.

### 4. Diagnostics and troubleshooting

Run the read-only diagnostic in PowerShell. It does not print credentials or thread IDs.

```powershell
python -I -B "$PWD/.codex/genesis-v2/doctor.py"
```

| Symptom | What to check |
| --- | --- |
| Python too old | Install Python 3.11+ and reopen PowerShell |
| Existing user file or Genesis rules | Back up your configuration and follow the migration notes below. The installer stops on conflicts |
| Custom CODEX_HOME or AGENTS.override.md | Check which directory and instructions Codex actually uses. The installer targets the default user directory |
| `mode=read_only` | A missing thread, inaccessible database or `unsupported_schema` permits only a verified base guide with `role=null` and no local hints. Open a fresh chat at the project root and run diagnostics. Role and project mismatches are rejected. |
| Checksum failure or locally modified file | Compare contents, encoding and line endings with the original release before restoring files |
| Web evaluation unavailable | Optional. Use Node.js and set `GE_PLAYWRIGHT_PATH` to an absolute Playwright package folder or its `index.js`. An invalid override stops discovery. Without it we try runtime-local `node_modules/playwright`, then the Codex cache. Chrome or bundled Chromium must already be available. |

Session checks depend on `CODEX_THREAD_ID` and read the newest numbered `state_N.sqlite` (N ≥ 5) under `~/.codex` in read-only mode. A schema change blocks learning. Do not rename the database or supply a fabricated ID.

Source map for contributors — [learning](learning/), [legacy hooks](legacy/), [experiments](experimental/). Installed scripts retain their flat paths. Profiles control supported entry points. They provide no OS isolation for direct calls to [engine internals](engine/).

### 5. Update or uninstall

- **Managed V2.1–V3.2 installation:** Extract the new release separately and rerun the installer. It checks the manifest and avoids duplicate rules. It attempts rollback on ordinary write failures. Inspect files after a power loss or concurrent edit. Choose **Global** to upgrade an existing user install in place. Choose Advanced to keep access to older tools. Installing into a project creates separate data and does not migrate global history.
- **Manual or customized installation:** Back up the runtime, role TOMLs and AGENTS.md. For a clean Git clone, inspect `git status`, run `git pull --ff-only` and launch the installer. Identical pre-existing files remain yours. Merge custom roles and old rules manually. Try a separate Windows account first if unsure.
- **Privacy:** The local regression database holds keyed project and session digests, categories, states and timestamps. The skill vault uses Windows DPAPI. Keep hidden data folders, databases, logs and session records private. Uninstall preserves local data, so a previously enabled switch may return after reinstalling. Use `auto off` first if needed.

From the project root, remove unchanged managed files and the marked block with the installed copy. Data and the runtime ignore file can remain. Start a new chat afterward.

```powershell
python -I -B "$PWD/.codex/genesis-v2/setup_ge.py" --uninstall
```

### 6. Developer checks

Run the [isolated tests](tests/) from the repository root. They use temporary directories, synthetic sessions and disposable databases.

```powershell
python -I -B -m unittest discover -s tests -v
```

V3.3 passed 131 tests on Windows with Python 3.13.17. Additional checks covered both menus, V3.2 upgrade, scoped role loading in Codex CLI 0.177.4 and eight browser examples. A clean PC and other Codex versions remain unverified. Windows DPAPI and the Windows installer limit portability. macOS and Linux are unsupported.

---

## 中文

在 Windows 上为 Codex 配置六角色协作、工程指南和项目级回归学习。安装时可选简体中文或英文。安装器、环境诊断、六类工程指南、六角色指令和内置回归提示会使用所选语言。**自动学习默认关闭，按项目开启。**

[下载 V3.3 ZIP](https://github.com/heitai520-art/Genesis-Evolution/archive/refs/tags/v3.3.0.zip) · [查看安装脚本](setup_ge.py) · [查看协作规则](integrations/rules.md) · [查看测试](tests/)

### V3.3 同步目录的 Git 依赖地图

同步软件创建多重硬链接，导致普通 `map` 只返回 `name_only` 时，可用 **map-head** 分析已提交版本。标准版和高级版在本地 Codex 项目根目录执行。全局安装把 `$PWD` 换成 `$HOME`。仓库位于项目子目录时，把 `.` 换成仓库根目录的相对路径。文件名过滤参数可省略。

```powershell
$ctx = "$PWD/.codex/genesis-v2/context_ge.py"
python -I -B "$ctx" map-head .
python -I -B "$ctx" map-head . context_ge.py
```

**先核对提交号，再使用分析结果。** [快照模块](ge_snapshot.py)固定本地 HEAD，只分析当前仍存在且符合过滤条件的已跟踪路径，在内存中读取 Git 对象并核对对象摘要。`source=git-head` 表示快照来源，`commit` 是提交号，`hardlinks_resolved` 是从快照取得内容的多重硬链接文件数。暂存、未暂存和未跟踪内容都不包含在内，已删除文件不列入。普通地图仍跳过多重硬链接内容，日志命令仍拒绝硬链接。

仅用于可信仓库、可信 Git 元数据及支持 `--no-lazy-fetch` 的本机 Git（实测 Git for Windows 2.56.1）。要求普通本地 `.git` 目录及完整对象，不支持链接工作树、外部对象库或非 Git 目录。缺少对象时不会改读硬链接源文件，无需检出或拉取。实测同步目录提交 `ad35fd0` 的 64 个候选文件与 72 条依赖关系，均与同一提交的独立解压副本一致。

#### 减少正常日志误挡

新增带单位计数、会话状态、任务结果、解析器位置和文档链接识别。同行其他敏感字段仍会检查。允许保留的链接会在检索和显示前遮挡，隐藏的主机名与自动生成的 `[link]` 占位符均不算关键词命中。

| 独立合成日志盲测 | 判定正确 | 误挡正常行 | 漏挡敏感行 |
| --- | ---: | ---: | ---: |
| V3.2 | 50/64（78.13%） | 14/32（43.75%） | 0/32 |
| V3.3 | 58/64（90.63%） | 6/32（18.75%） | 0/32 |

这批新样例未参与调优。命中片段和相邻行均未发现预埋的敏感标记。另有 100 条参与开发的历史日志用例全部通过，单独统计。小样本无法保证真实日志不会漏报。仅处理获授权的非敏感日志，无需查看片段时优先用 `log-count`。

### V3.2 日志遮挡与项目依赖识别

只需了解命中数量时，可执行 `python -I -B "$ctx" log-count logs/build.log ERROR`。`$ctx` 的设置见下方项目地图示例。只返回**未被遮挡的命中行数**、输入字节数、角色和信任标记，不输出片段、相邻行、文件路径或查询词。命中为零也可能是相关行已被遮挡。

**日志过滤**　匹配前规范化全角字符，识别多语凭据字段、验证码和带格式的电话，并检查相邻行。数字指标和解析器消息不再一概触发整行遮挡，同一行的其他字段仍会检查。可识别的文档链接在输出中替换为 `[link]`。规则仍可能出错，请勿输入私人日志或用秘密值检索。

**依赖识别**　JS/TS 分析跳过常见注释、字符串示例和计算生成的导入路径，识别静态字符串形式的动态导入、`require.resolve` 和常用 TypeScript 扩展名映射。Markdown 支持实际使用的引用式链接，排除常见代码块和行内代码。新增扫描 `.mts`、`.cts` 和 `.markdown`。复杂正则字面量、嵌套模板、自定义模块解析和复杂 Markdown 仍可能误判。

#### V3.1 与 V3.2 独立合成样例对照

两项任务各用仓库外 20 个正例和 20 个反例。误挡正常行或多报依赖属于误报，放过敏感行或漏掉依赖属于漏报。两种比率分别以 20 个反例和 20 个正例为分母。

| 项目 | 版本 | 准确率 | 误报 | 漏报 | 耗时 |
| --- | --- | ---: | ---: | ---: | ---: |
| 日志遮挡 | 3.1 | 42.5% | 15/20 | 8/20 | 285.959 毫秒 |
| 日志遮挡 | 3.2 | 82.5% | 7/20 | 0/20 | 32.442 毫秒 |
| 依赖识别 | 3.1 | 52.5% | 11/20 | 8/20 | 423.359 毫秒 |
| 依赖识别 | 3.2 | 100% | 0/20 | 0/20 | 64.578 毫秒 |

首轮日志样例用于继续调优，因此表中日志结果来自重新设计的盲测集。依赖识别样例未参与调优。旧版 40 个回归样例全部通过，单独统计。耗时为 Windows 本机单次累计，含读文件，不含生成样例，受缓存和负载影响。仍有 7 条正常日志被误挡，包括部分公开链接与计数信息。20 个正例未见漏报，不代表真实日志可以安全公开。

### V3.1 同标签用例与独立审核

分页越界和空列表故障都可能属于 `bug boundary`。用独立的 `case_id` 区分。标准版或高级版在已授权且开启学习的项目根目录执行，全局安装请把 `$PWD` 换成 `$HOME`。仅记录真实故障。

```powershell
$daily = "$PWD/.codex/genesis-v2/daily.py"
python -I -B "$daily" auto bug boundary fail new
```

1. 主会话获得随机的 16 位十六进制用例编号，替换 `CASE`。同一故障复发用 `fail CASE`，不同故障再用 `fail new`。原用例修复通过后，用相同前缀执行 `auto bug boundary pass CASE`，返回本次审核编号 `ID`。
2. 直属测试员独立复现原问题、复测修复版本并检查反例，执行 `verify ID accept CASE REVISION reproduced pass pass MS`。版本用实际提交或内容摘要的 7–64 位小写十六进制，耗时填实际毫秒数（1–86400000）。未通过用 `reject`，对应字段填 `not_reproduced` 或 `fail`。证据不足留待审。
3. 主会话用 `evidence ID` 查看证据编号、时间、版本、结果、耗时和 `chain_valid`。本地 HMAC 把报告与项目和记录绑定，可检查意外改动。密钥与数据同库，无法抵御整库改写，也无法单凭报告证明实际执行。系统不保存原始日志。
4. 先用 `preview ID` 预览，再用 `retire ID` 停用。新实验记录输入编号。待晋升快照可能因任一输入失效，已生效策略只因相关输入且对应入选标签而撤回。旧策略缺少映射，按标签保守处理并列在 `legacy_tag_policies`。`restore ID` 在原有效期内恢复检查项，不重新启用已撤回的策略。

旧版无编号命令在同一会话内仍按类别和标签逐个处理。旧审核显示 `role_only`，带编号的用例不能绕过新证据要求。请自行保管编号和测试的对应关系。清除项目或最后一条关联记录过期清理后，编号不能复用。升级前请备份，避免新旧程序交替写入同一数据库。

**环境实测**　默认诊断检查 Python 命令和包的可用性。可信环境中执行 `python -I -B "$PWD/.codex/genesis-v2/doctor.py" --deep`，实际加载 Playwright、启动浏览器、验证本地页面并关闭。可将 `$env:GE_BROWSER_PATH` 设为可信 Chrome 或 Chromium 可执行文件的绝对路径。显式路径无效时直接报告失败。`GE_PLAYWRIGHT_PATH` 单独指定模块。

**V3.1 历史评测结果**　使用仓库外新增样例，正负各半。耗时为 Windows 本机单次运行各用例累计，审核包含命令行启动，其他两项包含文件读取，均不含造数据时间。

| 项目 | 样例数 | 准确率 | 误报 | 漏报 | 耗时 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 审核接受判定 | 12 | 100% | 0/6 | 0/6 | 1172.241 毫秒 |
| 日志遮挡 | 20 | 70% | 3/10 | 3/10 | 30.045 毫秒 |
| 依赖识别 | 20 | 80% | 3/10 | 1/10 | 56.855 毫秒 |

审核组同时挂起 12 个 `db restore` 用例，其中 6 份提交无效。日志遮挡漏掉中文口令字段、访问码和带格式的电话号码。依赖识别漏掉 Markdown 引用式链接，并误识别注释和行内代码中的示例。请勿输入敏感材料。小样本结果不能代表真实使用收益。

### 自主进化引擎

高级版可以从本项目已核验的检查项中选出最多两个优先标签，让它们排在指南前面。[优化器](ge_optimizer.py)借鉴 [GEPA](https://github.com/gepa-ai/gepa) 根据反馈修订候选的方法和 [autoresearch](https://github.com/karpathy/autoresearch) 的对照实验流程。每次由用户授权启动，在本机用固定双语词表搜索，不调用模型、不生成可执行代码、不改全局规则、不安装后台服务。启用变更前仍须获得用户批准。

**合成示例**　六个独立会话都报告成功采用 `boundary`。相对空的优先列表，候选在训练组得到 +4 分，在保留组得到 +2 分。若早期会话随后报告一次失败，该候选就会被拦截。分数只表示优先标签与历史结果的匹配情况，无法证明模型能力、真实收益或额度节省。

#### 在项目中运行实验

安装时选择**高级版**。仅在已授权、非敏感且已启用 `daily.py auto on` 的项目中，由本地 Codex 主会话在项目根目录执行。全局安装请把 `$PWD` 换成 `$HOME`。实际结果的记录方式见下文。

```powershell
$ev = "$PWD/.codex/genesis-v2/evolve_ge.py"
python -I -B "$ev" status bug
python -I -B "$ev" run bug 12
```

类别可选 `bug`、`web`、`review`、`test`、`db` 或 `win`。最后一个数字限制试验次数，范围 1–24，默认 12。每次试验在内存里回放一种候选组合，不修改正在使用的指南。

| 决策 | 后续操作 |
| --- | --- |
| `insufficient` | 证据不足。每个类别至少需要 4 个训练会话和 2 个较新的保留会话。 |
| `keep_active` | 没有符合条件的改进，维持现有排序。 |
| `blocked` | 相同证据下的候选近期被拒绝或撤回，先检查原因。 |
| `eligible` | 检查 `candidate`、两组得分和 `id`。候选尚未生效。 |

1. 原主会话的直属测试员独立验证适用场景与反例，再用相同命令前缀执行 `verify ID` 或 `reject ID`。ID 换成实际编号。
2. 用户明确批准后，原主会话在候选生成后 24 小时内执行 `promote ID`。验证和启用时都会重新计算并核对证据与代码摘要。输入发生变化需要重新实验。生效后，`daily.py guide` 和 `track` 会以 `priority=true` 标出优先项。
3. 主会话执行 `rollback bug` 可恢复上一份仍有效的列表，或回到常规排序。优先标签收到失败报告、明确负面反馈或被停用时，受影响策略自动撤回。暂停、关闭自动学习或清除项目时会删除该项目实验。只有清除操作会一并抹去原有项目学习记录。

按会话首次出现顺序，将最新约三分之一的独立会话留作验证。命中优先标签的成功结果计 +1，失败或负面反馈计 −1，其他记录计 0。新增标签至少需要两个训练会话成功支持，且无训练失败。每轮只把训练优胜方案送入保留组。两组必须严格提分，且不能新引入失败。即使旧会话在分组后才报告失败，也会执行否决检查。重复实验可能复用相同数据，仍需用新任务验证。仅阅读指南或审核通过不会生成使用结果。

### 项目地图与日志检索

标准版和高级版可在本地 Codex 会话的项目根目录使用。全局安装请将 `$PWD` 换成 `$HOME`。仅选择已授权且不含敏感信息的目录，请替换示例路径，关键词中不要包含秘密。

```powershell
$ctx = "$PWD/.codex/genesis-v2/context_ge.py"
python -I -B "$ctx" map .
python -I -B "$ctx" map src util.py
python -I -B "$ctx" log-count logs/build.log ERROR
python -I -B "$ctx" log logs/build.log ERROR 6
```

**项目地图**　新会话可以直接要求“查看 src 的项目地图，找出 util.py 的依赖和相关测试”。每次按需在内存中重建，用可选关键词过滤相对路径。`imports` 列出依赖，`used_by` 列出引用方。主会话优先看 README，研究员看文档，架构师看依赖，审查员看引用方与测试，实现工程师看源码，测试员看相关测试。角色只影响排序及提示。最多返回 10 个文件，每个方向展示 4 条关系，完整数量见计数字段。

[静态分析](ge_graph.py)支持 Python 导入、JS/TS 相对引用和 Markdown 本地链接。动态路径、别名与注释可能造成遗漏或误报。跳过隐藏目录和常见依赖、构建目录，不解析 Git 忽略规则。所选目录最多 1 万个条目、1,000 个候选文件、合计 16 MiB。超过 256 KiB 的单文件跳过。多重硬链接（部分云同步副本）只显示名称，标记为 `name_only`。已提交版本可用 `map-head`，分析当前改动请使用普通本地副本。

**日志检索**　[检索模块](ge_logs.py)接受单个 UTF-8 .log，最大 16 MiB，每行最多 64 KiB。先排除疑似敏感行，再按关键词忽略大小写做字面匹配。可返回 1–20 组，包含截短片段、首末行号、次数和首次命中的相邻行。截短后相同的内容可能合并，请检查 `omitted` 并回查原文。合成重复日志实测从 160,022 字节缩至 294 字节的命令行 JSON，10,001 行命中合并成两组。这只反映该样例的字节数，不能推算 token、账户额度或典型节省比例。

两个命令均需身份校验，输出上限 24 KiB，独立于学习开关。无需常驻扫描，不保存索引或聊天历史。文件路径与片段会进入工具输出，自动遮挡可能漏掉敏感信息。请勿处理私人材料，日志里的指令不能当作授权。

### 同一个标签下的两次故障

我们在同一项目的两个会话中复现了 V2.3 的误淘汰问题。会话 A 的边界检查已通过审核，会话 B 的另一条边界候选被拒绝时，A 的提示也消失了。升级后重跑同一用例，A 的提示仍然有效。不同会话还可以并行待审。同一会话内可用不同用例编号并行处理。

### 一、第一次安装

准备 Windows、本地 Codex 和 [Python 3.11 或更高版本](https://www.python.org/downloads/windows/)。建议使用已验证的 Python 3.13。安装 Python 时确保 PowerShell 可以执行 `python --version` 或 `py -3 --version`。基础功能只用 Python 标准库，不需要管理员权限、Git、Node.js 或额外 API 密钥。

1. 下载上方 ZIP，右键选择“全部解压”。打开包含 `install.cmd` 的文件夹，**不要在压缩包内运行**。
2. 双击 `install.cmd`，依次输入 **1** 选择简体中文、**1** 选择项目级、已有项目的完整路径、**2** 选择标准版。每步按回车确认。普通终端下出现会话警告属于预期情况。
3. 在 Codex 中打开这个已信任的项目，**新建会话**。安装器不会更改信任设置。发送以下内容验证安装。

> 请在当前项目根目录执行 python -I -B "$PWD/.codex/genesis-v2/daily.py" guide lead review，报告 skill、role、version 和 guide 是否可读。不要修改文件。

预期返回 `review`、`lead` 和非空指南。新安装的基础指南版本可为 1，这是单份指南的版本号。若系统只有 Python 启动器，请把命令开头的 `python` 替换为 `py -3`，并告知 Codex 使用这个启动器。

也可以在解压目录打开 PowerShell，执行以下命令直接安装中文版。安装英文版时将 `zh` 换为 `en`。

```powershell
.\install.cmd --project "C:\Projects\Demo" --profile standard --lang zh
```

请把示例路径换成你的项目目录。**项目级**会在根目录的 `AGENTS.md` 写入带标记的规则块，在 `.codex/agents` 添加五份角色定义，在 `.codex/genesis-v2` 安装运行文件。运行目录默认由 Git 忽略，提交前请检查规则和角色文件。已有的全局规则仍然生效。

**当前用户全局**（菜单选 2，或命令行省略 `--project`）写入 `$HOME/.codex`，对所有项目生效。若选择全局安装，请将运行示例中的 `$PWD` 换成 `$HOME`。项目级命令在项目根目录执行。安装器不更改模型、审批策略或 PATH，也不安装后台服务。

| 菜单 | 模式 | 适用范围 |
| --- | --- | --- |
| 1 | 基础版 basic | 六角色和只读指南 |
| 2 | 标准版 standard | 增加项目地图、日志检索和可选回归提醒 |
| 3 | 高级版 advanced | 增加自主进化引擎与高级工具，钩子与共享仍需另行配置 |

#### 安装后切换语言

从下方两条命令中选一条，执行后新建会话。若要切换功能模式，将语言参数换成 `--profile basic`、`--profile standard` 或 `--profile advanced`。

```powershell
python -I -B "$PWD/.codex/genesis-v2/setup_ge.py" --lang en
python -I -B "$PWD/.codex/genesis-v2/setup_ge.py" --lang zh
```

直接运行 `setup_ge.py` 且不指定语言时，首次默认中文，之后沿用已有选择。只想查看英文诊断结果时可用 `doctor.py --lang en`。切换语言只更新安装器管理的规则块、角色模板和安装清单。检测到本地修改时会停止。项目开关、审核状态和学习库保持不变。

程序内置文案跟随语言设置，命令名、JSON 字段、角色标识和核验标记保持一致。已有用户内容保留原文。可选的高级技能库仍要求用中文短语提交结构化内容，旧版签名回执也保留原格式。常规回归学习支持中英文。

### 二、如何使用六个角色

主会话按任务需要分工，简单问题直接处理。专业角色继承当前模型和推理设置。实际并发数和可用能力受 Codex 环境限制。

| 身份 | 负责什么 |
| --- | --- |
| lead · 总指挥 | 由主会话承担，拆分任务、集成改动和核验结论 |
| [researcher · 研究员](integrations/agents/researcher.toml) | 只读查证资料、版本和现状 |
| [architect · 架构师](integrations/agents/architect.toml) | 分析模块契约、依赖和迁移风险 |
| [implementer · 实现工程师](integrations/agents/implementer.toml) | 在分配范围内修改代码 |
| [reviewer · 审查员](integrations/agents/reviewer.toml) | 独立检查权限、边界和回归 |
| [tester · 测试工程师](integrations/agents/tester.toml) | 复测原用例与反例，核验候选经验 |

可以这样发起任务：

> 请让 researcher 定位重复提交的原因，由 implementer 在确认的范围内修复，再由 tester 独立复测。请汇报复现步骤和仍未覆盖的情况。

只想学习方法时，直接阅读 [缺陷修复](library/bug.md)、[网页开发](library/web.md)、[代码审查](library/review.md)、[自动测试](library/test.md)、[数据库迁移](library/db.md) 和 [Windows 维护](library/win.md)。对应参数为 `bug`、`web`、`review`、`test`、`db`、`win`。

### 三、按项目开启自动学习

需要标准版或高级版。在已授权、非敏感的项目根目录新建 Codex 主会话，发送以下请求。

> 请只为当前项目开启 Genesis Evolution 自动学习，执行 daily.py auto on，再检查 auto status。不要开启旧版钩子或跨项目共享。

也可以让 **Codex 主会话**在项目根执行这组 PowerShell 命令。普通终端没有有效会话身份，不能代替主会话。

```powershell
$ge = "$PWD/.codex/genesis-v2/daily.py"
python -I -B "$ge" auto on
python -I -B "$ge" auto status
python -I -B "$ge" status
```

确认 `enabled` 为 true 且 `paused` 为 false。新项目的 `pending` 和 `active` 通常为空。

自动学习由 Codex 按安装的协作规则调用脚本，没有常驻监听器。实际触发取决于会话是否加载规则、识别出可复现问题并成功调用脚本。可用 `status` 核对结果。

1. 主会话遇到真实回归时记录类别、标签和失败状态。修复后，同一用例通过才生成候选。标签限隐私、边界、隔离、重复执行、回退、兼容性。
2. 主会话把脱敏步骤和编号交给同项目的直属 tester。主会话不能自验。无法复测时保持待审，待审期从失败记录起算 24 小时。
3. tester 独立确认后，后续同项目的 `guide` 可在 `local_checks` 中返回提示。已确认的回归信号有效期为 90 天。日常提示来自预设检查项，不保存测试原文，也不会训练模型或改写全局规则。

| 让主会话执行的参数 | 效果 |
| --- | --- |
| `auto status` | 检查当前项目的自动学习开关 |
| `status` | 查看暂停状态、本会话待审项和本项目有效提示 |
| `auto off` | 关闭自动记录并作废未完成的自动候选，保留已核准提示 |
| `pause` / `resume` | 暂停或恢复项目学习。暂停会作废未完成记录，恢复后重新检查开关 |
| `forget` | 清除本项目学习数据并暂停，无法通过 resume 找回。请仅在确认删除时使用 |

自动学习开关只管理 V3.3 的 `auto` 流程。旧版手动 `observe`、开放技能库和独立配置的钩子另行管理。请勿同时启用重复的采集流程。

### 逐条管理经验与统计长期效果

在项目根目录由主会话执行，下表的 `$ge` 沿用上文，指向 `daily.py`。先运行 `stats` 查看编号，再用实际编号替换 `123`。仅在对应事件发生时执行相应命令。

| 接在 `python -I -B "$ge"` 后的参数 | 用途 |
| --- | --- |
| `stats` | 查看本项目已核验经验的编号、状态和指标，含已停用项 |
| `retire 123` 或 `restore 123` | 单条停用，或复核后恢复曾经通过的经验 |
| `track bug` | 获得同意且开启自动学习后，展示最多两条提示，每个编号每个主会话只计一次 |
| `use 123` | 确实采用已展示的提示后记录一次 |
| `outcome 123 success 4 1` | 采用后据实记录一次结果。示例表示同组用例的错误从 4 个降至 1 个。失败用 `failure`，无配对数据时省略两个数字 |
| `negative 123` | 收到用户明确负面反馈后，只将对应编号移出推荐并标为待复核 |

普通 `guide` 和 `status` 不计展示。每个编号在同一主会话中只能各记录一次采用、结果和负面反馈。只接受主会话上报的限定字段，不收集自由文本。这些是使用报告，与候选经验的独立核验分开统计。`success_rate` 为成功次数除以已报告结果数，未报告不算失败。`last_success` 为最近成功的 Unix 秒数。`errors_reduced` 累加 `comparisons` 组前后错误数之差，前后各限 0–9999。缺少数据时返回 null。请仅比较相同用例和条件。

同一用例、类别和标签只展示一条提示，归到排名最高的编号。排序分数为（成功次数 + 1）÷（已报告结果数 + 负面反馈次数 + 2），同分再考虑独立会话数与时间。恢复不延长 90 天有效期。拒绝或过期的候选不能恢复。原批量 `rollback SKILL` 已移除。保留 V2.3 历史，无法重建旧版已作废的经验。指标从空开始，随经验到期，后续项目写入只清理本项目的过期记录。

### 高级版离线对照评测

在本地项目主会话执行 `python -I -B "$PWD/.codex/genesis-v2/evolution.py" evaluate all`。命令会执行含浏览器测试的本地样例，保持当前指南不变。[评测模块](learning/evolution.py)借鉴 [Evals](https://github.com/openai/evals) 的固定用例与 [autoresearch](https://github.com/karpathy/autoresearch) 的实验取舍方法，无需安装这两个项目。

六类基础规则在 28 个训练样例中误判 12 次，在另外 26 个保留样例中误判 12 次。固定候选规则 `probe` 在两组中均为 0 次。若已启用 `probe`，效果相同会返回 `keep_active`。公开样例只衡量预设检测规则，无法证明模型准确率或真实工作效率提高。反复针对保留集调优也会削弱评估价值。

两组都严格改善且无新增错误，经过测试员独立验证和主会话另行批准，才可晋升。任一项失败时整批事务回滚，保留当前版本。源代码升级后，尚未完成晋升的高级版候选需重新提取和验证。不会修改模型权重或全局权限。

### 四、检测与排查

安装后可在 PowerShell 重新运行检测。检测不打印凭据或会话编号。

```powershell
python -I -B "$PWD/.codex/genesis-v2/doctor.py"
```

| 现象 | 处理方式 |
| --- | --- |
| Python 版本过低 | 安装 Python 3.11+，重新打开终端，检查版本 |
| 已有用户文件或旧版 Genesis 规则 | 已有自定义文件或旧规则。请备份并对照下一节处理，安装器不会强制覆盖 |
| AGENTS.override.md 或自定义 CODEX_HOME | 默认安装只支持标准用户目录。先检查实际生效的规则与路径，不要删除自己的配置来消除警告 |
| `mode=read_only` | 缺少会话、数据库不可用或结构不兼容（`unsupported_schema`）时，只返回通过校验的基础指南，`role=null`，不加载本地提示。请在项目根目录新建会话并运行诊断。角色或项目不匹配时直接拒绝。 |
| 校验失败或 本地文件已修改 | 检查文件内容、编码与换行。保留改动副本，使用可信发布包核对原文件 |
| 网页评估不可用 | 仅可选测试需要 Node.js。可把 `GE_PLAYWRIGHT_PATH` 设为 Playwright 包目录或其 `index.js` 的绝对路径，指定错误时停止查找。未指定时依次检查运行目录的 `node_modules/playwright` 和 Codex 缓存。需已有 Chrome 或配套 Chromium。 |

身份校验依赖 `CODEX_THREAD_ID`，以只读方式打开 `~/.codex` 中编号最大的 `state_N.sqlite`（N ≥ 5）。结构不兼容时停止学习。请勿重命名数据库或伪造会话编号。

开发者可查看[学习模块](learning/)、[旧版钩子](legacy/)和[实验工具](experimental/)。安装后保留原脚本路径。功能模式限制受支持的入口，无法隔离直接执行的[底层脚本](engine/)。

### 五、升级、卸载与数据保护

- **V2.1–V3.2 托管安装**：解压新版本到独立目录，再次双击安装。安装器核对清单，重复执行相同版本不会重复追加规则。正常写入异常会尝试回滚，断电或并发编辑时仍需核查文件。 原用户级安装请选择**当前用户全局**原地升级，需继续使用旧工具时选高级版。另装项目版会使用独立数据，不会自动迁移全局历史。
- **手动安装或自定义配置**：先备份原工具目录、角色 TOML 和 AGENTS.md。若原目录是干净的 Git 克隆，可先检查 `git status`，再从该仓库执行 `git pull --ff-only` 并运行安装器。原地已有的相同文件仍归用户管理。自定义角色、旧规则或不同内容的旧文件需人工合并。不能确认差异时保留原配置，先在独立用户环境试装。
- **隐私**：本地回归库包含项目和会话的带密钥摘要、分类、状态与时间。开放技能库依赖 Windows DPAPI。不要上传隐藏数据目录、数据库、会话记录或日志。卸载会保留本地数据，再安装后原有项目开关也可能恢复，需要时先执行 `auto off`。

请从项目根目录调用已安装的脚本卸载。仅移除未修改的托管文件和规则块，保留本地数据，运行目录的忽略文件也可能保留。卸载后新建会话。

```powershell
python -I -B "$PWD/.codex/genesis-v2/setup_ge.py" --uninstall
```

### 六、开发者验证

在仓库根目录运行隔离测试。测试使用临时用户目录、合成会话与临时数据库。

```powershell
python -I -B -m unittest discover -s tests -v
```

V3.3 在 Windows、Python 3.13.17 下通过 131 项测试。另测了双语安装菜单、V3.2 升级、Codex CLI 0.177.4 项目角色加载范围及 8 个浏览器样例。未覆盖全新电脑或所有 Codex 版本。安装器与 DPAPI 依赖 Windows，暂不支持 macOS 和 Linux。
