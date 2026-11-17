# V9 开源融合矩阵

项目：智能教学推荐系统 V9；版本：V9-PROMPT-3；冻结日期：2026-11-01（Asia/Shanghai）。业务验收初始均为未执行。

本轮只补查pyBKT、Playwright及DeepTutor指标/测试等冲突证据，其余复用历史工件，不重做全仓审计。源码核验、依赖声明、安全审计与运行测试分别标记，固定commit不代表全部通过。

## 来源登记

| 来源ID | 仓库 | 固定commit | 已知许可及证据边界 |
|---|---|---|---|
| DT | https://github.com/HKUDS/DeepTutor | 1ea7df155447f4caf0e3abc86b3ff5395479cd4a | Apache-2.0根文本与依赖声明已读；选取文件/第三方归属实施前再核对 |
| AU | https://github.com/cdz-hy/aura-mas | 5923cf6cd766a58b112f24f02371bb87da1fa904 | MIT根许可；部分素材/技能有各自许可，不整体移植 |
| RF | https://github.com/Raudaschl/rag-fusion | 1a2a820d1150fc1b9b95dee91f56fd73353ef730 | MIT原文已读；算法改编已有独立试点，非main已完成 |
| GM | https://github.com/GeminiLight/gen-mentor | 79fc182c5d8027297f5233f9a6e790081da616f2 | 根CC0-1.0，分文件/素材/依赖边界仍需核对 |
| GR | https://github.com/getzep/graphiti | 72b5c59c06607e09ea855be61b6ff5a3446fc951 | Apache-2.0；未全量依赖审计，不新增整个图记忆服务 |
| RC | https://github.com/RUCAIBox/RecBole | 7b02be5ec80a88310f2d04a27a82adfcbb5dc211 | MIT；Torch/Dataset适配与旧依赖范围需评估 |
| BK | https://github.com/CAHLR/pyBKT | dddb7be5702bd749f73a3dcbc9db2f5640f8345e | 本轮已核实根MIT/接口/声明依赖；文件覆盖及完整安全待验证。研究候选，正式分数为空、禁止正式复用 |
| PW | https://github.com/microsoft/playwright | research_commit=eac236da288cdc3d0891278a61e1a876348950a0 | 补充研究pin a6fb02f5aa494764a21a637f2db6ea1031461935真实存在；runtime_version=1.61.1，runtime_commit待验证，二者不混用 |

未正式纳入：VX18484646674/Springboot-Smart-Teaching-Recommendation-system（首轮公开树README+ZIP、许可未声明）；h4ksclaw/learnharness（首轮许可未确认）。保持待验证，不抄ZIP、不填假分。其他新增项目必须通过源码、许可、维护与适配审查。

## 能力、源码、目标与取舍

表中A=局部代码复用；B=借鉴/适配/重新实现；C=不直接引入。目标标“拟”代表规划。以下各模块均沿用上表对应完整commit。

| ID/能力 | 当前系统及证据入口 | 开源文件/函数/类 | 融合方式与目标位置 | 风险及替代方案 | 阶段/优先级 |
|---|---|---|---|---|---|
| M01 检索指标 | rag.py已有检索，缺统一离线口径 | DT `deeptutor/services/rag/eval/metrics.py::evaluate_hits/aggregate_query_metrics`及固定ref的test_eval_metrics.py | A适配，拟common/retrieval_eval和离线CLI，严格按验收门M节v9-passage-dedup-1 | 明确实际返回数分母/重复槽位/无gold不适用/macro与micro；上游测试只读取 | P1/高 |
| M02 eval-diff | 既有日志不能替代固定集比较 | DT `deeptutor/services/rag/eval/diff.py::diff_reports`及test_eval_diff.py | A适配，拒绝缺指标填0，严格版本/集合可比，配置允许不同 | 上游只强制k；本地需指纹与失败阻断。先剥离runner，不默认调用模型 | P1/高 |
| M03 RRF | main词法命中即返，独立试点未合并 | RF `main.py::reciprocal_rank_fusion` | A，比较试点common/rank_fusion.py与当前rag.py后局部适配 | 可见性/缓存/topk、两路开销；保留默认hybrid及回退策略 | P2/高 |
| M04 知识发布和来源元数据 | knowledge_publication.py::visible_chunks/对账；resource_generation.py已有生成 | 本地发布机制继续使用；DT评估仅作对照 | B，P2只建立来源/引用/知识版本传递provider契约 | 不改变教学目标/难度/门控/错因/复习；P4只消费，不重写检索与发布 | P2/高 |
| M05 L1事件 | ChatMessage/AnswerRecord/活动记录 | DT `services/memory/store.py::MemoryStore.emit`、`paths.py` | B，引用既有事件，不复制JSONL库 | 重复投递、私人原文污染、跨课程范围 | P3/高 |
| M06 L2阶段总结 | AssistantMemory为用户确认事实 | DT `services/memory/store.py::update_l2/read_doc`；`recall.py::recent` | B派生摘要及七项用户控制；六状态按U节适配，复用数据库与Worker | 不是另建用户记忆库；数据模型审查不授权AI；防源失效/停用后复活 | P3/高 |
| M07 L3长期特征 | 画像与课程记忆已有 | DT `services/memory/paths.py::l3_file`，`store.py::read_l3_concat` | B，派生推断与本人确认分离，学生可查来源 | 跨面全局特征不等于跨学生/班级可读；GR仅待核验备选 | P3/高 |
| M08 Mastery门控 | LearningPath/Task、path_adaptation已有 | DT `learning/policy.py::next_objective/is_assessed_mastered`；`capabilities/mastery/pipeline.py::MasteryLoopPipeline` | B，扩展现有任务与预览确认 | 不移植SQLite学习库；证据不足保持未知 | P4/高 |
| M09 掌握度算法 | common/learning_evidence.py已有评分/去重/区间 | DT `learning/mastery.py::compute_mastery` | C，作为实验对照，不替换原评分 | 上游是近期加权准确率+低样本cap，不是BKT；现有证据更丰富 | P4/P5/高 |
| M10 错题诊断 | 现有作答/错题/教学反馈 | DT `learning/grading.py::grade_answer/classify_error` | B流程参考，C不采用字符串规则作为通用正式评分 | 相似度/关键词不能处理所有题型；保留现有评分和待诊断状态 | P4/高 |
| M11 间隔复习 | 现有任务/闪卡/学习工具需先定位复用 | DT `learning/scheduler.py::SpacedRepetitionScheduler` | B，映射现有任务/工具，拟V9复习策略 | 提示依赖、重复刷题、时间窗、时区和旧计划兼容 | P4/高 |
| M12 路径反馈 | 现有preview/confirm接口 | GM `app/src/lib/agents/path.ts::schedulePath` | B借鉴create/refine/reschedule契约，FastAPI实现 | 不移植Next/React，不再建LearningPath | P4/中 |
| M13 自适应资源与习题生成 | resource_generation.py及已有课件/习题链 | DT MasteryLoopPipeline目标上下文；AU profile_maintainer_node作流程参考 | B，P4负责目标/难度/内容/错因/复习/师生反馈，消费P2来源契约 | 不重做RRF/发布；共享文件逐契约限定diff，越界先报设计差异 | P4/高 |
| M14 BKT研究候选 | 原证据评分/成绩单已存在 | BK固定ref的`source-py/pyBKT/models/Model.py::fit/predict/evaluate/crossvalidate`本轮MCP已核 | B仅研究/本地接口设计，文件许可/安全/测试完成前不得正式复用和评分 | 根MIT不足；C++回落/依赖未解析；pickle/load与下载风险，保持原评分 | P5/研究待验证 |
| M15 推荐基线 | resource_manager.py用户/物品协同已有 | RC `recbole/model/general_recommender/itemknn.py::ComputeSimilarity/ItemKNN` | B离线比较，不安装全套在线训练 | Torch/稀疏矩阵/授权过滤与计算成本，不能重复推荐系统 | P5/中 |
| M16 图记忆备选 | 已有Neo4j/知识图谱 | GR `graphiti_core/search/search_utils.py::fulltext_query`（已读）；失效写入模块待补证 | B仅研究必要算法，不引完整服务 | 已读搜索过滤不证明生命周期/隔离完整；需要时补查再正式评分 | P3/P5/低 |
| M17 Capability与工具 | coordinator.py、能力接口、task/Worker已有 | DT `capabilities/registry.py::all_loop_capabilities`、`protocol.py::LoopExtension` | B声明/注册/归属/角色/启停/撤销/审计，复用Worker | 不另建持久调度；P6.1独立验收 | P6.1/高 |
| M18 受控插件与Skill治理 | 配置/能力入口已有；本机Skill不是学生插件 | DT `plugins/manifest.py::parse_manifest`、`loader.py::load_plugin_capability`、`lifecycle.py::PluginLifecycleManager` | B限受控manifest/指令包；Codex Skills/DT插件/智学Capability/未来第三方插件严格分开 | venv非沙箱，C不引任意第三方执行；P6.2独立验收 | P6.2/高 |
| M19 教师分析与三端可视化 | 既有教师聚合、RadarChart、OperationsDashboard | AU StatsService.getDashboardStats；本地阶段契约 | B：路径/画像/记忆来源/掌握趋势/推荐分析/知识库和任务状态；真实Vue回归 | 不复制Java/Next前端，null非0；P6.3未完成不得完成V9 | P4/P5/P6.3/高 |
| M20 多角色回归 | tests/unit、integration、e2e及Vue测试已存在 | PW已安装Playwright API/BrowserContext | A工具使用，新增本项目真实Vue用例，不抄引擎 | Context隔离不代替DB权限；夹具页面不等于VueE2E | P2—P6/高 |

## 分类与评分边界

V2/早期scores.json保留为历史，不在本轮覆盖或重算；pyBKT的历史71分不作为正式候选评分，V3正式分数为空。即使某历史模块>=75，也不替代当前具体文件许可、安全、隔离和实际测试门。

所有目标代码位置在实施前局部对照当前仓库；上游路径没有对应新版本时沿固定pin核查，不编造源码。目标中已有能力优先复用，复杂模块不从V9目标中消失：若最终不适用，保留理由、源码证据、替代方案及验收影响。

维护/依赖/许可/测试完整审查仍按阶段补缺，不执行候选安装器、不进行真实模型调用。P1选纯模块不意味着DeepTutor全仓已安全审计。

## 八候选统一证据状态（范围限定，非全项通过）

| 项目 | 源码 | 许可证 | 依赖 | 具体模块 | 测试 | 当前采用门 |
|---|---|---|---|---|---|---|
| DeepTutor | 已核实源码：本轮metrics/diff及测试；其余历史局部 | 已核实许可证：历史根Apache-2.0；所取文件覆盖待验证 | 已核实依赖：历史声明；解析/漏洞待验证 | 已核实具体模块：四指标、diff真实语义 | 测试文件已读；运行待验证 | 局部设计可行；实施前许可/测试门 |
| AURA-MAS | 已核实源码：历史Stats/画像节点 | 已核实许可证：历史根MIT；素材/分目录待验证 | 声明局部历史，完整依赖待验证 | 已核实具体模块：历史统计/画像；不可等同全仓 | 历史本地融合记录未复验；上游待验证 | B避免重复，待模块审查 |
| RAG-Fusion | 已核实源码：历史main.py函数 | 已核实许可证：历史MIT原文/算法归属 | 已核实依赖：选取纯函数静态范围；完整上游待验证 | 已核实具体模块：历史RRF及本地适配 | 历史测试未复验：本地适配，非上游套件 | 不自动合并；阶段复验 |
| GenMentor | 已核实源码：历史path.ts | 已核实许可证：根CC0识别；文件/素材待验证 | app/package.json历史补读；解析安全待验证 | 已核实具体模块：路径调度契约 | 上游运行待验证 | 许可/适配未清，不正式放行 |
| Graphiti | 已核实源码：历史search_utils | 已核实许可证：根Apache及所读文件头；其余待验证 | 已核实依赖：历史pyproject声明；漏洞待验证 | 已核实具体模块：搜索辅助；失效写入待验证 | 运行待验证 | 阻断：完整运行时安全/适配未过 |
| RecBole | 已核实源码：历史ItemKNN | 已核实许可证：历史根MIT；全文件待验证 | 已核实依赖：requirements/setup声明；安装解析安全待验证 | 已核实具体模块：ComputeSimilarity/ItemKNN | 运行待验证 | 阻断：依赖兼容/授权数据/效果未过 |
| pyBKT | 已核实源码：本轮commit及Model.py | 已核实许可证：本轮根MIT；文件最终覆盖待验证 | 已核实依赖：本轮声明；完整解析/安全待验证 | 已核实具体模块：fit/predict/evaluate/crossvalidate | 未运行，待验证 | 待验证研究候选；正式评分空，禁止正式复用 |
| Playwright | 已核实源码：两个commit元数据；内部实现未全面审 | 已核实许可证：历史根Apache/本地包声明；全部依赖待验证 | 本轮包清单runtime_version=1.61.1；完整依赖待验证 | 工具包定位/版本核实，不把commit当包版本 | 历史测试未复验：本地浏览器；本轮未启动浏览器 | 使用既有工具，阶段前刷新版本；runtime_commit待验证 |

“已运行测试”只有当次实际执行有命令/退出码/日志时才能赋值，本轮八候选均未新增该状态。状态词为：已核实源码、已核实许可证、已核实依赖、已核实具体模块、已运行测试、历史测试未复验、待验证、阻断。不能把声明依赖理解为安全/完整依赖审计。固定commit的真实存在与完整审计是两个判断。

证据见[evidence/SOURCE_VERIFICATION.md](evidence/SOURCE_VERIFICATION.md)、固定文件/提交响应与本地运行包清单。旧报告403事实保留；本轮补证不制造新的性能或测试结果。

## 冻结阶段名称

P3规范状态与U契约一致：derived、user_confirmed、rejected、expired、invalidated、deleted；七项控制为查看、溯源、确认、拒绝、修改、删除、停用。数据模型（SQLAlchemy/Alembic）审查不代表AI推理模型调用授权。

- P1：离线RAG指标与eval-diff
- P2：知识检索与来源质量
- P3：长期学习记忆与用户控制
- P4：自适应教学与资源生成
- P5：知识追踪与推荐离线对照
- P6：能力注册、受控治理与三端总回归
