# 输入快照与真实优化轨迹

日期2026-10-31。以下输入为本轮优化时使用的**规范化输入快照**，不是逐字聊天导出；原始需求与首轮源码报告保留在本对话，既有GitHub Scout文件不等同本轮V9审计文件。

## 输入A：最初完整任务契约

为当前智学系统开展DeepTutor为重点的开源融合：保留FastAPI、Vue3、SQLAlchemy/Alembic、Chroma、统一DeepSeek、三端与协调Worker；Codex开发、DeepSeek运行推理。核对已有画像、推荐、计划任务、班级、资源问答习题、成绩单、公共候选个人知识空间、审核发布索引维护、持久任务、通知反馈看板。不能把规划当实现，不能按项目名推断技术栈。

研究Mastery诊断教学理解练习错因复习门控，L1/L2/L3，Capability/工具与任务恢复，RAG构建解析多路召回排序评估/eval-diff与质量反馈，插件注册权限依赖启停回滚，智能资源生成及学习可视化。保留AURA、RAG-Fusion、GenMentor、Graphiti、RecBole、pyBKT、Playwright，主动搜索十二方向；新候选查真实仓库/源码/许可/维护/依赖后评分。

分A代码复用、B适配重实现、C不建议，不整体复制前端或另建用户/计划/知识库/调度。每模块明确来源地址/commit/文件/函数/功能、目标位置/方式、依赖许可、改动、测试验收。15项交付包括架构/DeepTutor/候选/评分/差异/模块/模型/接口/Vue/智能体/迁移/风险/计划/测试/最终验收。

## 输入B：首轮事实与限制

以当前工作区为准，main，HEAD c89f480b85cc6c1f5c708ef53db02e464e15c6b8，存在既有修改。已有LearningPath/Task、证据评分与不确定性、AssistantMemory基础、协同任务Worker、Chroma知识治理、推荐与三端。RRF试点codex/github-project-scout未进main。

DeepTutor pin 1ea7df155447f4caf0e3abc86b3ff5395479cd4a 的Mastery/三层记忆/Capability/插件/eval-diff已作静态源码核实；掌握度是加权正确率+小样本上限，非BKT；插件venv不代表安全沙箱；默认eval runner可进真实RAG，P1仅纯离线。班级和学科权限不能由上游用户工作空间设计直接推导。完整上游依赖审计、真实模型/效果和生产验收未执行。

其他候选固定commit沿用首轮，详见本包矩阵。历史测试不算本轮通过；源码与运行库迁移状态分开。首轮报告为本对话输出，不谎称另有已落盘V9报告。

## 输入C：本轮增量要求与禁止

唯一目标是使用真实可用的Prompt优化工具，整合最初完整目标与首轮结果为最终开发Prompt。避免重复全面研究。输出五份指定Markdown：优化报告、主Prompt、P1—P6阶段Prompt、融合矩阵、验收门。每阶段必须有15项实施契约，覆盖长期记忆、自适应路径、掌握度、错题复习、注册、师生联动、推荐对照、可视化回归，不能缩成P1。

必须说明Star/静态分/测试目录/根许可/venv/成绩都不等于相应质量、测试、全部授权、沙箱或知识点掌握度。不覆盖原评分，不冒充用户确认，不扩教师/admin私人权限，不让插件绕权。不读取.env/密钥，不修改业务或数据库，不跑Alembic/模型/收费测试，不开发P1—P6、不提交/推送/PR/合并/删原修改。可生成Markdown及优化证据，结束等待指定阶段。

## 实际工具动作

1. `functions.exec` → `tools.exec_command`：执行 `git status --short --branch`、`git rev-parse HEAD`；得到当前main和c89f480b。读取prompt-optimizer/SKILL.md并列目录。
2. 同工具读取该Skill三个references（core-patterns、model-family-notes、meta-optimization-loop），并比较senior-prompt-engineer和prompt-test的说明。检索已暴露MCP工具名；没有专用prompt优化API。
3. 读取DEV_STATE开头、仅定位相关源码路径与已有历史报告目录，不重做源码扫描或远程研究。
4. 按Skill Capture Contract → Inventory Context → Shape/Optimize → Return Package在当前Codex内执行。输入如A/B/C；输出为五文件；不存在远程插件响应/调用ID。
5. 用 `tools.apply_patch` 新建本目录Markdown；随后仅对文档做机械检查，并比对原已修改文件哈希。未运行业务、模型或上游代码。

结构保护快照首次解析时受Git换行warning混入JSON影响，未产生文件变更；改为抑制该只读命令stderr后成功捕获15个既有tracked变更文件状态。该错误不是Prompt优化或业务测试结果。

## 优化候选结构摘录（真实撰写的候选骨架，不是独立模型输出）

### 候选A：最小追加

保留首轮完整主Prompt，在末尾添加：六阶段全目标清单、每阶段15字段、费用权限表、五文件交付。各阶段短Prompt写“遵循主Prompt及通用规则，实施Pn”。

静态审阅：改动小，但复制短Prompt到另一对话会丢失授权、费用和隐私条件；原文本仍把P1写得比其他阶段具体。未选。

### 候选B：结构重构（采用）

主Prompt只持有全局行为/职责/路线/授权；阶段Prompt各自完整列进入条件、最低治理、15字段、执行/交付/停止；矩阵维护全部能力/候选/具体源位置与目标；验收门维护统一权限、成本、故障、效果及回滚；报告记录输入、案例、实际工具和局限。

静态审阅：六阶段均可独立复制并保留最低门，目标不缩减；统一验收可引用，无法引用时不臆造通过。为解决单独复制风险，最低规则在每段保留，此处重复是部署边界所需，而非重复堆砌提醒。

## 优化输出与证据范围

- `../V9_MASTER_IMPLEMENTATION_PROMPT.md`：稳定治理、完整目标、授权及路线。
- `../V9_PHASE_PROMPTS.md`：六份可独立复制Prompt，每份15字段。
- `../V9_OPEN_SOURCE_INTEGRATION_MATRIX.md`：8个固定来源、20项能力映射。
- `../V9_ACCEPTANCE_GATES.md`：进入、技术效果、权限、预算与回滚。
- `../V9_PROMPT_OPTIMIZATION_REPORT.md`：目标、外部上下文、比较、优化日志、案例、适配与局限。

输入快照与输出足以复查本次文字优化，但不构成真实模型A/B benchmark。所有行为案例仅做静态审阅；业务测试、真实学习数据效果、模型质量与远端优化API均未执行。五文件内容哈希、规则检查及原文件保护见VALIDATION.md。
