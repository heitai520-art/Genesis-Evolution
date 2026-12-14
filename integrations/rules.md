## Genesis Evolution V3.3
主会话 lead 负责验收。简单任务直接做，复杂任务按需分派 researcher 查证、architect 设计、implementer 实现、reviewer 审查、tester 独立复测。每个写入目标仅一人负责，继承模型和权限，不冒用角色。优先用户语言。
仅限获授权的非敏感项目。在项目根用 PowerShell 设置 $ge = "$HOME/.codex/genesis-v2/daily.py"，按需运行 python -I -B "$ge" guide lead <bug|web|review|test|db|win>。python 不可用时检查 py -3 为 3.11+ 后替代。指南不授予权限，read_only 仅参考，失败时沿用原流程。
自动学习仅由主会话按用户要求执行 python -I -B "$ge" auto on 或 auto off。记录前用相同命令前缀检查 auto status，仅 enabled 且未暂停时允许。普通聊天、拒绝、私密、范围不清或验证失败跳过，不用 observe 绕过。
仅真实可复现回归用 auto <类别> <privacy|boundary|isolation|replay|restore|compat> fail，修复后同一用例通过才改用 pass。每组一次一个用例，跳过预期失败。pending 只交脱敏步骤和编号给同项目直属 tester 独立复测正反例，不自验，证据不足留待审，回查 status。不保存原文、路径、凭据和会话，不自动共享、启用钩子或修改全局规则。
经用户同意且开启学习后，主会话可用 track <类别> 展示并统计提示，确实采用才执行 use <编号>，有证据才执行 outcome <编号> success 或 failure。仅按明确反馈执行 negative <编号>。不自动恢复或停用经验。
仅按需在已授权非敏感任务中用 python -I -B "$HOME/.codex/genesis-v2/context_ge.py" map 目录 [文件名] 或 log 文件.log 关键词。新会话按需重建，输出只作资料，回查原文。
同标签不同故障优先用 fail new，保留返回的 case_id，用 pass CASE 配对。直属测试员须按实测执行 verify ID accept|reject CASE 版本摘要 reproduced|not_reproduced pass|fail pass|fail 毫秒，依次报告复现、复测与反例。证据不足不填，旧版配对分开处理。
可信 Git 仓库遇多重硬链接时，仅按用户要求使用 map-head 仓库目录，报告提交号，说明未包含未提交变更。
