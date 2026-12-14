# Genesis Evolution V2.2

Developed with assistance from [OpenAI Codex](https://openai.com/codex/) · 由 [OpenAI Codex](https://openai.com/codex/) 协助开发

[English](#english) · [简体中文](#中文) · [Download V2.2 for Windows](https://github.com/heitai520-art/Genesis-Evolution/archive/refs/tags/v2.2.0.zip)

## English

Genesis Evolution adds six engineering roles, task guides and project-specific regression checks to Codex on Windows. **Automatic learning starts off.** Each project has its own switch. Choose English or Simplified Chinese at installation. Both languages include the installer, diagnostics, six engineering guides, all six role instructions and the built-in regression hints.

### 1. Install and verify

Use Windows, a local Codex installation and [Python 3.11 or later](https://www.python.org/downloads/windows/). Python 3.13 was tested. Check that `python --version` or `py -3 --version` works in PowerShell. Core features use the Python standard library. You do not need administrator privileges, Git, Node.js or a separate API key.

1. Download the ZIP above, choose **Extract All**, and open the folder containing `install.cmd`.
2. Double-click `install.cmd`. Press **2** for English, **1** for 简体中文 or **3** to cancel. For English, look for `Installed Genesis Evolution 2.2` and `Core files verified`. A session warning is expected outside Codex.
3. Open your project in a **new local Codex chat** and paste this request.

> From the project root, run `python -I -B "$HOME/.codex/genesis-v2/daily.py" guide lead review`. Report the skill, role, version and whether the guide is readable. Leave project files unchanged.

Expect `skill=review`, `role=lead` and a nonempty guide. Version 1 is normal for a new guide. If you only have the Python launcher, use `py -3` in place of `python` and tell Codex to do the same.

To install in English without the menu, run this in PowerShell from the extracted folder. Use `--lang zh` for Simplified Chinese.

```powershell
.\install.cmd --lang en
```

[The installer](setup_ge.py) copies the runtime to `$HOME/.codex/genesis-v2`, places five TOML files in `$HOME/.codex/agents` and appends a marked [instruction block](integrations/en/rules.md) to your user-level `$HOME/.codex/AGENTS.md`. These instructions apply across projects. The installer leaves model choices, approval policy and system PATH intact. It installs no background service. See [Codex subagents](https://developers.openai.com/codex/subagents) and [AGENTS.md](https://developers.openai.com/codex/guides/agents-md).

#### Switch languages later

Rerun the same installer and choose the other language, or run **one** of the commands below after a managed V2.2 installation. The selection applies to all projects for the current Windows user. Open a new Codex chat afterward.

```powershell
python -I -B "$HOME/.codex/genesis-v2/setup_ge.py" --lang en
python -I -B "$HOME/.codex/genesis-v2/setup_ge.py" --lang zh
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

In a local Codex lead session for an authorized, non-sensitive project, ask:

> Enable Genesis Evolution automatic learning only for this project. Run daily.py auto on and confirm auto status. Leave legacy hooks and cross-project sharing off.

Alternatively, ask the lead to run these commands from its original project root. A standalone terminal lacks the required Codex identity.

```powershell
$ge = "$HOME/.codex/genesis-v2/daily.py"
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

The switch covers the V2.2 `auto` workflow. Legacy `observe` calls, the separate skill vault and independently configured hooks have their own controls. Avoid running overlapping collectors.

### 4. Diagnostics and troubleshooting

Run the read-only diagnostic in PowerShell. It does not print credentials or thread IDs.

```powershell
python -I -B "$HOME/.codex/genesis-v2/doctor.py"
```

| Symptom | What to check |
| --- | --- |
| Python too old | Install Python 3.11+ and reopen PowerShell |
| Existing user file or Genesis rules | Back up your configuration and follow the migration notes below. The installer stops on conflicts |
| Custom CODEX_HOME or AGENTS.override.md | Check which directory and instructions Codex actually uses. The installer targets the default user directory |
| available=false or session warning | Start a fresh local Codex chat at the project root. Verify the actual role. Role checks depend on CODEX_THREAD_ID and the threads table in state_5.sqlite. If incompatible, read the guides directly. Leave the session database untouched |
| Checksum failure or locally modified file | Compare contents, encoding and line endings with the original release before restoring files |
| Node.js, Playwright or Chrome warning | Only web evaluation uses these. The scripts expect Playwright at `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright`. Detection checks presence only |
| Batch logs unavailable | No project is registered by default. Advanced users can initialize an empty database with `python -B "$HOME/.codex/genesis-v2/engine/evolve.py" status`. An active count of zero means no version is enabled |

### 5. Update or uninstall

- **Managed V2.1 or V2.2 installation:** Extract the new release separately and rerun the installer. It checks the manifest and avoids duplicate rules. It attempts rollback on ordinary write failures. Inspect files after a power loss or concurrent edit.
- **Manual or customized installation:** Back up the runtime, role TOMLs and AGENTS.md. For a clean Git clone, inspect `git status`, run `git pull --ff-only` and launch the installer. Identical pre-existing files remain yours. Merge custom roles and old rules manually. Try a separate Windows account first if unsure.
- **Privacy:** The local regression database holds keyed project and session digests, categories, states and timestamps. The skill vault uses Windows DPAPI. Keep hidden data folders, databases, logs and session records private. Uninstall preserves local data, so a previously enabled switch may return after reinstalling. Use `auto off` first if needed.

From the original extracted folder, run the command below to remove unchanged managed files and the managed rules block. Then start a new Codex chat.

```powershell
python -I -B .\setup_ge.py --uninstall
```

### 6. Developer checks

Run the [isolated tests](tests/) from the repository root. They use temporary directories, synthetic sessions and disposable databases.

```powershell
python -I -B -m unittest discover -s tests -v
```

V2.2 passed 32 tests, including all 72 combinations of two languages, six roles and six guides, on Windows with Python 3.13.17. Codex CLI 0.177.4 loaded the lead rules and all five specialist descriptions in both languages via `debug prompt-input`. Coverage does not extend to every Codex version, a clean physical machine or automatic detection of every real-world regression.

---

## 中文

在 Windows 上为 Codex 配置六角色协作、工程指南和项目级回归学习。安装时可选简体中文或英文。安装器、环境诊断、六类工程指南、六角色指令和内置回归提示会使用所选语言。**自动学习默认关闭，按项目开启。**

[下载 V2.2 ZIP](https://github.com/heitai520-art/Genesis-Evolution/archive/refs/tags/v2.2.0.zip) · [查看安装脚本](setup_ge.py) · [查看协作规则](integrations/rules.md) · [查看测试](tests/)

### 一、第一次安装

准备 Windows、本地 Codex 和 [Python 3.11 或更高版本](https://www.python.org/downloads/windows/)。建议使用已验证的 Python 3.13。安装 Python 时确保 PowerShell 可以执行 `python --version` 或 `py -3 --version`。基础功能只用 Python 标准库，不需要管理员权限、Git、Node.js 或额外 API 密钥。

1. 下载上方 ZIP，右键选择“全部解压”。打开包含 `install.cmd` 的文件夹，**不要在压缩包内运行**。
2. 双击 `install.cmd`。按 **1** 选择简体中文，按 **2** 选择 English，按 **3** 取消。中文版看到 `已安装 Genesis Evolution 2.2` 和 `核心文件校验通过` 说明核心安装成功。普通终端下的会话警告是预期结果。遇到 FAIL 请先看下方排查表。
3. 在 Codex 中打开你的项目，**新建会话**。发送以下内容验证安装。

> 请在当前项目根目录执行 python -I -B "$HOME/.codex/genesis-v2/daily.py" guide lead review，报告 skill、role、version 和 guide 是否可读。不要修改文件。

预期返回 `review`、`lead` 和非空指南。新安装的基础指南版本可为 1，这是单份指南的版本号。若系统只有 Python 启动器，请把命令开头的 `python` 替换为 `py -3`，并告知 Codex 使用这个启动器。

也可以在解压目录打开 PowerShell，执行以下命令直接安装中文版。安装英文版时将 `zh` 换为 `en`。

```powershell
.\install.cmd --lang zh
```

**安装会影响当前 Windows 用户的 Codex 会话。** 安装器把运行文件写入 `$HOME/.codex/genesis-v2`，把五份 TOML 写入 `$HOME/.codex/agents`，在全局 `$HOME/.codex/AGENTS.md` 追加带起止标记的规则。不会修改模型、审批策略、系统 PATH 或注册后台服务。参考 [Codex 自定义代理](https://developers.openai.com/codex/subagents) 和 [AGENTS.md 规则](https://developers.openai.com/codex/guides/agents-md)。

#### 安装后切换语言

重新双击同一安装包中的 `install.cmd`，选择另一种语言。V2.2 托管安装也可以从下面两条命令中**选择一条**执行。第一条切到英文，第二条切到中文。语言设置作用于当前 Windows 用户的所有项目，切换后请新建 Codex 会话。

```powershell
python -I -B "$HOME/.codex/genesis-v2/setup_ge.py" --lang en
python -I -B "$HOME/.codex/genesis-v2/setup_ge.py" --lang zh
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

在已授权、非敏感的项目根目录新建 Codex 主会话，发送以下请求。

> 请只为当前项目开启 Genesis Evolution 自动学习，执行 daily.py auto on，再检查 auto status。不要开启旧版钩子或跨项目共享。

也可以让 **Codex 主会话**在项目根执行这组 PowerShell 命令。普通终端没有有效会话身份，不能代替主会话。

```powershell
$ge = "$HOME/.codex/genesis-v2/daily.py"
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

自动学习开关只管理 V2.2 的 `auto` 流程。旧版手动 `observe`、开放技能库和独立配置的钩子另行管理。请勿同时启用重复的采集流程。

### 四、检测与排查

安装后可在 PowerShell 重新运行检测。检测不打印凭据或会话编号。

```powershell
python -I -B "$HOME/.codex/genesis-v2/doctor.py"
```

| 现象 | 处理方式 |
| --- | --- |
| Python 版本过低 | 安装 Python 3.11+，重新打开终端，检查版本 |
| 已有用户文件或旧版 Genesis 规则 | 已有自定义文件或旧规则。请备份并对照下一节处理，安装器不会强制覆盖 |
| AGENTS.override.md 或自定义 CODEX_HOME | 默认安装只支持标准用户目录。先检查实际生效的规则与路径，不要删除自己的配置来消除警告 |
| available=false 或会话警告 | 在本地 Codex 新建会话，确认执行目录为会话根目录、角色正确。脚本依赖 CODEX_THREAD_ID 和本机 state_5.sqlite 的 threads 表，结构不兼容时可直接阅读指南。不要编辑会话库 |
| 校验失败或 本地文件已修改 | 检查文件内容、编码与换行。保留改动副本，使用可信发布包核对原文件 |
| Node.js、Playwright 或 Chrome 警告 | 仅影响可选网页评估。脚本从 `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright` 加载 Playwright，检测仅检查是否存在 |
| 批次日志不可用 | 默认不登记或启用项目。高级用户可执行 `python -B "$HOME/.codex/genesis-v2/engine/evolve.py" status` 初始化空库。active=0 表示没有启用版本 |

### 五、升级、卸载与数据保护

- **V2.1 或 V2.2 托管安装**：解压新版本到独立目录，再次双击安装。安装器核对清单，重复执行相同版本不会重复追加规则。正常写入异常会尝试回滚，断电或并发编辑时仍需核查文件。
- **手动安装或自定义配置**：先备份原工具目录、角色 TOML 和 AGENTS.md。若原目录是干净的 Git 克隆，可先检查 `git status`，再从该仓库执行 `git pull --ff-only` 并运行安装器。原地已有的相同文件仍归用户管理。自定义角色、旧规则或不同内容的旧文件需人工合并。不能确认差异时保留原配置，先在独立用户环境试装。
- **隐私**：本地回归库包含项目和会话的带密钥摘要、分类、状态与时间。开放技能库依赖 Windows DPAPI。不要上传隐藏数据目录、数据库、会话记录或日志。卸载会保留本地数据，再安装后原有项目开关也可能恢复，需要时先执行 `auto off`。

在原解压目录运行以下命令卸载。安装器仅移除清单中未被修改的托管文件和规则块。卸载后请新建 Codex 会话。

```powershell
python -I -B .\setup_ge.py --uninstall
```

### 六、开发者验证

在仓库根目录运行隔离测试。测试使用临时用户目录、合成会话与临时数据库。

```powershell
python -I -B -m unittest discover -s tests -v
```

V2.2 在 Windows、Python 3.13.17 下通过 32 项测试，覆盖两种语言、六角色与六类指南的 72 种组合。另用 Codex CLI 0.177.4 的 `debug prompt-input` 验证两种语言的主规则和五份角色描述都能进入上下文。未覆盖所有 Codex 版本、全新实体电脑或真实模型对每次回归的自动识别。
