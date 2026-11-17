# prompt-optimizer第三轮实际使用轨迹

项目：智能教学推荐系统 V9；版本V9-PROMPT-3；日期2026-11-01。

## 工具形态与调用

实际Skill：C:/Users/wdx/.codex/skills/prompt-optimizer/SKILL.md。通过functions.exec中的tools.exec_command执行Get-Content读取Skill，并读取references/core-patterns.md、model-family-notes.md、meta-optimization-loop.md。目录与说明表明它是指令工作流，未提供独立optimize_prompt API；本轮由当前Codex按说明完成优化，没有远程优化器返回值，不编造调用ID、质量分或A/B提升。

## Capture Contract

- 类型refine；表面为Codex工程用户Prompt及独立阶段Prompt；目标模型为当前Codex推理模型，具体snapshot未指定。
- 目标：修复源码证据/版本、指标、阶段职责、记忆控制和P6验收，将V2冻结为V3；不重做V9、不启动开发。
- 约束：只写revision-v3方案/证据；V2原7文件不变；业务/数据库/配置/密钥/付费服务/依赖安装/提交PR合并均禁止。
- 输出：五文档+输入/轨迹/决策/源码核验/静态检查/保护和最终清单。
- 成功：用户问题逐项落文、独立阶段15字段、M/S/U/W一致、八候选状态、文件保护可核验。

## Inventory External Context

| 输入 | 状态 | 用途 |
|---|---|---|
| 附件Pasted text.txt | loaded，逐字保存INPUT_SNAPSHOT.md | 第三轮完整要求 |
| V2五文档及evidence两文件 | loaded/哈希保护 | 基线与缺陷定位 |
| 候选报告及search/ratings/scores/candidates/module-evidence | loaded，路径与指纹保存 | 审计时间线与评分边界 |
| 固定DT metrics/diff/测试，BK Model/LICENSE/声明，PW commits | loaded，本轮MCP成功响应 | 必要源码补证，不执行源码 |
| 本地Playwright package.json | loaded，仅包版本 | runtime_version与研究pin分开 |
| .env/私密库/业务运行 | out of scope | 未读取、未执行 |

## Shape/Optimize/Return

1. 先核对根目录、main/c89f480b、Git状态与V2实际位置；revision-v3原不存在。
2. 保存PROTECTION_BEFORE.json；读取V2、必要历史JSON和固定源码，不全面扫描业务。
3. 候选A/B和E/H同组案例静态审查见REVISION_DECISIONS.md；选同步契约B。
4. 按M/S/U/W形成四个共享冻结契约并内嵌对应阶段；主Prompt和矩阵同步；报告明确未知与本轮未执行业务。
5. 只用apply_patch/文档证据写入生成revision-v3；Python标准库校验结构、链接、固定值、旧文件哈希/Git diff及输出哈希，未导入业务或上游模块。
6. 记录静态检查/输出清单后停止，等待明确P1授权。没有独立评估模型、没有真实代理回放或业务测试。

## 优化日志与模型适配

本轮核心瓶颈是证据/数据契约，不是换模型或增加角色措辞。A勘误附录不能保证独立复制，B同步契约可避免旧规则残留；因此保留原V9范围，替换冲突规则而非追加一套相反规则。围绕E1—E8与H1/H2收敛，不再扩展实现范围。

用于Codex时遵守更高层平台规则，不请求思维链；换模型后同案例重新做实际行为评测。当前仅静态评估，机械文本检查不证明代理一定遵守约束。Skill及三个reference的字节指纹记录在最终保护/验证证据中。
