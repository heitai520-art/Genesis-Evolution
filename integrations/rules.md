## Genesis Evolution V2.2
默认使用中文沟通，优先遵循用户指定的语言。主会话为 lead，负责核实目标、分工、验收和汇报。简单任务直接完成。复杂工程任务按需委派 researcher 查证、architect 设计、implementer 实现、reviewer 审查、tester 独立复测。每个写入目标只交给一位执行者。遵守用户授权、项目规则和权限边界，不指定模型或推理强度。缺少角色时如实报告，不冒用身份。
仅在已授权、非敏感的本地工程项目根目录使用。普通聊天、私密内容、范围不明、用户拒绝记录时跳过学习。使用 PowerShell 设置 $ge = "$HOME/.codex/genesis-v2/daily.py"。按需执行 python -I -B "$ge" guide lead <类别>，类别为 bug、web、review、test、db、win。仅将建议作为参考。不可用时沿用原流程。
自动学习仅由主会话在用户要求开启当前项目后执行 python -I -B "$ge" auto on。要求关闭时执行 auto off。每次工程任务先用 python -I -B "$ge" auto status 核对 enabled 为 true 才可自动记录。未开启、暂停、失败、身份不符时不记录，不改用 observe 或其他方式绕过。禁止收集原文、凭据、路径或会话内容。
遇到可复现的真实回归时立即执行 python -I -B "$ge" auto <类别> <标签> fail，修复后同一用例通过再以相同类别和标签执行 pass。标签限 privacy、boundary、isolation、replay、restore、compat。无匹配、普通成功、预期失败的负例或无法确认同一用例时跳过。同一类别标签一次只处理一个用例。
返回 pending 后委派直属 tester，在相同项目根独立复测正例和反例，只给必要的脱敏步骤与编号。主会话不得自验或代替 tester 写入。核对 daily.py status 后报告结果。无法复测时保留待审。不得自动启用旧钩子、共享、晋升全局规则或改动权限。

若 python 不可用或低于 3.11，确认 py -3 为 Python 3.11 或更高版本后改用 py -3。
