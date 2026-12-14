# Genesis Evolution V2.0

为 Windows 上的 Codex 提供六类工程指南、按项目保存的回归经验和独立核验流程。下载后即可阅读指南。要让脚本识别角色、读取项目经验，需要兼容的本地 Codex 会话。

**第一次使用，先读一份指南，再验证 Codex 能否识别主会话。** 本项目没有图形安装程序，不会自动创建代理、修改全局规则或启动后台服务。

## 1. 下载与安装

只想看内容？直接打开 [代码审查](library/review.md)、[修复缺陷](library/bug.md)、[网页开发](library/web.md)、[自动测试](library/test.md)、[数据库迁移](library/db.md) 或 [Windows 维护](library/win.md)。

要运行脚本，请使用 Windows PowerShell 和 [Python 3](https://www.python.org/downloads/windows/)。建议使用已验证的 Python 3.13。基础指南只依赖 Python 标准库，无需 pip、Node.js 或管理员权限。

在 PowerShell 中先运行 `python --version`。如果只有 `py -3` 可用，下面的 `python` 可替换为 `py -3`。选择一种下载方式即可。

### 方式 A · Git 克隆（方便更新）

已安装 [Git for Windows](https://git-scm.com/download/win) 的用户可执行以下命令。

```powershell
$ge = Join-Path $HOME '.codex\genesis-v2'
git clone https://github.com/heitai520-art/Genesis-Evolution.git "$ge"
```

### 方式 B · 下载 ZIP（无需 Git）

[下载 main 分支 ZIP](https://github.com/heitai520-art/Genesis-Evolution/archive/refs/heads/main.zip)。手动解压时，将内层 `Genesis-Evolution-main` 文件夹改名为 `genesis-v2`，放到用户目录下的 `.codex` 中。也可以用下面的命令自动下载并解压。

```powershell
$ge = Join-Path $HOME '.codex\genesis-v2'
if (Test-Path -LiteralPath $ge) { throw '目标目录已存在，请先检查旧版本，避免覆盖本地数据。' }
$tmp = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $tmp -ErrorAction Stop | Out-Null
Invoke-WebRequest -UseBasicParsing -Uri 'https://codeload.github.com/heitai520-art/Genesis-Evolution/zip/refs/heads/main' -OutFile "$tmp\main.zip" -ErrorAction Stop
Expand-Archive -LiteralPath "$tmp\main.zip" -DestinationPath $tmp -ErrorAction Stop
New-Item -ItemType Directory -Force -Path "$HOME\.codex" | Out-Null
Move-Item -LiteralPath "$tmp\Genesis-Evolution-main" -Destination $ge -ErrorAction Stop
```

已有同名目录时，先核对内容并备份。不要把 ZIP 解压到旧安装上。以下示例假定 `daily.py` 就在 `genesis-v2` 下，没有多套一层目录。

## 2. 在普通 PowerShell 中检查安装

每次新开终端都要重新设置 `$ge`。此步骤无需登录 Codex。

```powershell
$ge = Join-Path $HOME '.codex\genesis-v2'
Test-Path "$ge\daily.py"
python -I -B "$ge\engineering.py" --help
Get-Content -Encoding UTF8 "$ge\library\review.md"
```

依次看到 `True`、角色和技能参数列表、中文审查指南，说明脚本与文档已就位。这一步不验证 Codex 身份。普通终端缺少会话时，执行角色命令会返回 `{"available":false}`。

## 3. 在 Codex 中首次使用

用 Windows 本地 Codex 打开要处理的项目，启动主会话。**让 Codex 在该会话的项目根目录执行命令**，保持当前工作目录不变。工具装在用户目录，项目可以在其他位置。

可以直接把下面这段话发给 Codex。

> 请在当前项目根目录执行 `python -I -B "$HOME/.codex/genesis-v2/daily.py" guide lead review`。先告诉我返回的 skill、role 和 version，再按指南只读审查当前改动。如果不可用，请报告原因，不写学习记录。

首次安装通常返回 `skill=review`、`role=lead`、`version=1` 和非空的 `guide`。这里的版本号属于单份指南。新项目的 `local_checks` 通常为空。

| 想做什么 | 把命令末尾的 review 换成 |
| --- | --- |
| 复现并修复缺陷 | `bug` |
| 检查网页布局与交互 | `web` |
| 审查代码改动 | `review` |
| 设计自动化测试 | `test` |
| 验证数据库迁移 | `db` |
| 维护 Windows 环境 | `win` |

`lead` 表示主会话。其余角色为 `researcher`、`architect`、`implementer`、`reviewer` 和 `tester`。角色名必须与 Codex 实际分配的身份一致。修改参数不能切换身份。只使用主会话指南无需配置子代理。

### 可选 · 让当前项目按需读取指南

首次验证成功后，可把下面的内容合并到目标项目的 `AGENTS.md`，保留原有规则。只想手动使用时跳过此步。

```markdown
在 Windows Codex 主会话中处理非简单工程任务时，从当前项目根目录执行
python -I -B "$HOME/.codex/genesis-v2/daily.py" guide lead <类别>
将 <类别> 替换为 bug、web、review、test、db 或 win 中最相关的一项。
指南不可用时沿用原流程。仅加载指南，不自动记录、登记或共享经验。
```

## 4. 可选功能与边界

### 查看项目经验

在已授权的非敏感项目中，让 Codex 主会话从项目根执行以下命令。首次查询可能在安装目录创建本地 SQLite 文件，需要写权限。

```powershell
python -I -B "$HOME/.codex/genesis-v2/daily.py" status
python -I -B "$HOME/.codex/genesis-v2/vault.py" list
```

新项目通常显示 `paused=false`、空的 `pending` 与 `active` 列表。只读指南不会自动产生经验。日常回归流程要求主会话记录同一用例的真实失败与修复通过，再由独立的 `tester` 子会话核验。未配置该角色时，请停留在指南使用阶段。不要用模拟失败填充经验库。

### 高级模块

- **批次日志**。仅在默认安装路径运行真实项目的 route.py，其他位置的副本不会执行同样的角色校验，只适合隔离测试。新下载的版本没有预建引擎数据库或已启用的技能。若仅想初始化空库并查看状态，可运行 `python -B "$HOME/.codex/genesis-v2/engine/evolve.py" status`。这里不要加 `-I`，脚本需导入同目录模块。`active=0` 表示没有启用版本。初始化不会登记项目，也不会让 `route.py lookup` 立即可用。
- **网页评估**。阅读 web 指南无需浏览器依赖。运行 `training.cjs`、`holdout.cjs` 需要 Node.js、Google Chrome，并且脚本按固定路径加载 `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright`。单独在仓库安装 npm 包无法满足这个路径。
- **本地存储**。技能库加密依赖 Windows DPAPI。不要提交或公开 `.daily/`、`.evolution/`、`.local/`、`engine/.local/`、日志或数据库。跨机器复制加密数据可能无法解密。

## 5. 常见问题

| 现象 | 排查方法 |
| --- | --- |
| 找不到脚本 | 检查 `Test-Path "$HOME/.codex/genesis-v2/daily.py"`，确认 ZIP 没有多套一层目录。 |
| 帮助可用，指南返回 available=false | 确认命令由本地 Codex 主会话执行。脚本依赖 `CODEX_THREAD_ID` 和 `~/.codex/state_5.sqlite` 的 threads 表。版本或表结构不兼容时可以直接读 Markdown。不要伪造身份或修改会话数据库。 |
| 指南可用，status 或 list 不可用 | 检查当前目录是否等于会话启动时的项目根目录，角色是否为 lead，安装目录是否可写。 |
| 只有一份指南不可用 | 程序会校验指南原始字节的 SHA-256。编辑内容、编码或换行均可能影响校验，请对照同一版本的原文件。 |
| route.py 返回 unavailable 或 not_registered | 分别检查引擎数据库和项目登记状态。未授权时不要登记或启用。 |

## 6. 更新与停用

Git 安装可先运行 `git -C "$HOME/.codex/genesis-v2" status --short` 检查修改，备份后用 `git -C "$HOME/.codex/genesis-v2" pull --ff-only` 更新。ZIP 安装建议先在新目录验证新版，再决定如何迁移数据。

要停止自动读取指南，移除自己添加到项目规则中的相关段落。卸载前先备份本地数据，确认没有其他项目引用该安装目录。无需删除整个 `.codex` 目录。
