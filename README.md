# Genesis Evolution V2.0

面向 Windows 版 Codex 的本地工程经验工具。六种角色可以按任务读取工程指南，在项目范围内记录回归结果，并交由独立测试角色核验候选经验。

## 从只读指南开始

在支持角色识别的 Codex 主会话中，从仓库根目录运行以下命令。

```powershell
python -I -B engineering.py lead review
```

指南涵盖 bug、web、review、test、db 和 win。也可以直接阅读 [代码审查指南](library/review.md)。请保留原始文件换行，程序会检查指南的 SHA-256。

## 模块

- engineering.py 与 library/ 提供六类内置指南。
- daily.py 与 vault.py 管理项目反馈、候选技能和验证流程。
- route.py 与 engine/ 处理已授权项目中的批次日志。
- training.py 与 holdout.py 提供训练和独立评估用例。

## 环境与数据边界

使用 Python 3。部分功能依赖 Windows DPAPI、CODEX_THREAD_ID 和本地 Codex 的 state_5.sqlite 结构。网页用例还依赖 Node.js 和 Playwright。缺少会话信息时，角色检查可能返回 unavailable。

此仓库仅提供源码和基础指南，不含个人配置、学习数据库、项目登记、原始日志或会话记录。克隆不会自动配置角色或启用学习。只在获授权的非敏感项目中使用记录和共享功能。
