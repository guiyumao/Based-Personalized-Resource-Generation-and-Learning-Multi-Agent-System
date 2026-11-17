# V9 开源融合矩阵

日期2026-10-31。来源为本对话已完成的首轮静态源码审计，本轮未重新下载、扫描或更新这些上游版本。表内固定commit是研究pin，不代表推荐安装版本；进入各阶段时只核对相关证据和实际目标HEAD差异。源码核实与测试验证分开。

## 来源登记

| 来源ID | 仓库 | 固定commit | 已知许可及证据边界 |
|---|---|---|---|
| DT | https://github.com/HKUDS/DeepTutor | 1ea7df155447f4caf0e3abc86b3ff5395479cd4a | Apache-2.0根文本与依赖声明已读；选取文件/第三方归属实施前再核对 |
| AU | https://github.com/cdz-hy/aura-mas | 5923cf6cd766a58b112f24f02371bb87da1fa904 | MIT根许可；部分素材/技能有各自许可，不整体移植 |
| RF | https://github.com/Raudaschl/rag-fusion | 1a2a820d1150fc1b9b95dee91f56fd73353ef730 | MIT原文已读；算法改编已有独立试点，非main已完成 |
| GM | https://github.com/GeminiLight/gen-mentor | 79fc182c5d8027297f5233f9a6e790081da616f2 | 根CC0-1.0，分文件/素材/依赖边界仍需核对 |
| GR | https://github.com/getzep/graphiti | 72b5c59c06607e09ea855be61b6ff5a3446fc951 | Apache-2.0；未全量依赖审计，不新增整个图记忆服务 |
| RC | https://github.com/RUCAIBox/RecBole | 7b02be5ec80a88310f2d04a27a82adfcbb5dc211 | MIT；Torch/Dataset适配与旧依赖范围需评估 |
| BK | https://github.com/CAHLR/pyBKT | dddb7be5702bd749f73a3dcbc9db2f5640f8345e | MIT原文已读；Model含pickle/下载入口，仅可信离线数据 |
| PW | https://github.com/microsoft/playwright | a6fb02f5aa494764a21a637f2db6ea1031461935 | Apache-2.0研究pin；运行复用本机已有工具，不升级到pin主分支 |

未正式纳入：VX18484646674/Springboot-Smart-Teaching-Recommendation-system（首轮公开树README+ZIP、许可未声明）；h4ksclaw/learnharness（首轮许可未确认）。保持待验证，不抄ZIP、不填假分。其他新增项目必须通过源码、许可、维护与适配审查。

## 能力、源码、目标与取舍

表中A=局部代码复用；B=借鉴/适配/重新实现；C=不直接引入。目标标“拟”代表规划。以下各模块均沿用上表对应完整commit。

| ID/能力 | 当前系统及证据入口 | 开源文件/函数/类 | 融合方式与目标位置 | 风险及替代方案 | 阶段/优先级 |
|---|---|---|---|---|---|
| M01 检索指标 | rag.py已有检索，缺统一离线口径 | DT `deeptutor/services/rag/eval/metrics.py::evaluate_hits/aggregate_query_metrics` | A，拟common/retrieval_eval，CLI本地JSON | 指标同名不等于同公式；保留去重/口径，增加严格校验 | P1/高 |
| M02 eval-diff | 既有日志不能替代固定集比较 | DT `deeptutor/services/rag/eval/diff.py::diff_reports`；`report.py::format_metric` | A，去耦report/runner，增加指纹/失败契约 | 默认runner会调用真实RAG；不整包导入；源指标缺失不能静默归零 | P1/高 |
| M03 RRF | main词法命中即返，独立试点未合并 | RF `main.py::reciprocal_rank_fusion` | A，比较试点common/rank_fusion.py与当前rag.py后局部适配 | 可见性/缓存/topk、两路开销；保留默认hybrid及回退策略 | P2/高 |
| M04 知识发布与生成引用 | knowledge_publication.py::visible_chunks/对账；resource_generation.py已有生成 | DT eval runner只作评估链参考；本地发布规则继续使用 | B，本地故障验收与来源质量契约 | Chroma/SQL无跨库天然事务；私人草稿、撤回和缓存不得泄漏 | P2/高 |
| M05 L1事件 | ChatMessage/AnswerRecord/活动记录 | DT `services/memory/store.py::MemoryStore.emit`、`paths.py` | B，引用既有事件，不复制JSONL库 | 重复投递、私人原文污染、跨课程范围 | P3/高 |
| M06 L2阶段总结 | AssistantMemory目前为用户确认事实 | DT `services/memory/store.py::update_l2/read_doc`；`recall.py::recent` | B，拟派生总结模型与现有Worker | 来源删除/纠错需失效；不让summary冒充user_confirmed | P3/高 |
| M07 L3长期特征 | 画像与课程记忆已有 | DT `services/memory/paths.py::l3_file`，`store.py::read_l3_concat` | B，派生推断与本人确认分离，学生可查来源 | 跨面全局特征不等于跨学生/班级可读；GR仅待核验备选 | P3/高 |
| M08 Mastery门控 | LearningPath/Task、path_adaptation已有 | DT `learning/policy.py::next_objective/is_assessed_mastered`；`capabilities/mastery/pipeline.py::MasteryLoopPipeline` | B，扩展现有任务与预览确认 | 不移植SQLite学习库；证据不足保持未知 | P4/高 |
| M09 掌握度算法 | common/learning_evidence.py已有评分/去重/区间 | DT `learning/mastery.py::compute_mastery` | C，作为实验对照，不替换原评分 | 上游是近期加权准确率+低样本cap，不是BKT；现有证据更丰富 | P4/P5/高 |
| M10 错题诊断 | 现有作答/错题/教学反馈 | DT `learning/grading.py::grade_answer/classify_error` | B流程参考，C不采用字符串规则作为通用正式评分 | 相似度/关键词不能处理所有题型；保留现有评分和待诊断状态 | P4/高 |
| M11 间隔复习 | 现有任务/闪卡/学习工具需先定位复用 | DT `learning/scheduler.py::SpacedRepetitionScheduler` | B，映射现有任务/工具，拟V9复习策略 | 提示依赖、重复刷题、时间窗、时区和旧计划兼容 | P4/高 |
| M12 路径反馈 | 现有preview/confirm接口 | GM `app/src/lib/agents/path.ts::schedulePath` | B借鉴create/refine/reschedule契约，FastAPI实现 | 不移植Next/React，不再建LearningPath | P4/中 |
| M13 智能资源与习题生成 | resource_generation.py、courseware和exercise已有 | DT MasteryLoopPipeline的目标与教学上下文；AU `Python-backend/app/agents/profile_maintainer.py::profile_maintainer_node` | B，现有模板/来源/反馈接门控和用户明确选择的记忆 | AU独立模型调用和用户片段日志不能原样引入；质量需模型授权另验 | P2/P4/高 |
| M14 BKT | 原证据评分/成绩单已存在 | BK `source-py/pyBKT/models/Model.py::fit/predict/evaluate/crossvalidate` | B，拟离线benchmark适配 | 不可信pickle、训练泄漏、样本不足；不自动回灌分数 | P5/中 |
| M15 推荐基线 | resource_manager.py用户/物品协同已有 | RC `recbole/model/general_recommender/itemknn.py::ComputeSimilarity/ItemKNN` | B离线比较，不安装全套在线训练 | Torch/稀疏矩阵/授权过滤与计算成本，不能重复推荐系统 | P5/中 |
| M16 图记忆备选 | 已有Neo4j/知识图谱 | GR `graphiti_core/search/search_utils.py::fulltext_query`（已读）；失效写入模块待补证 | B仅研究必要算法，不引完整服务 | 已读搜索过滤不证明生命周期/隔离完整；需要时补查再正式评分 | P3/P5/低 |
| M17 Capability与工具 | coordinator.py、/assistant/capabilities与task/Worker | DT `capabilities/registry.py::all_loop_capabilities`、`protocol.py::LoopExtension` | B内置注册、归属与撤销，复用既有执行 | loop扩展不等于持久任务引擎，禁止模型自授权 | P6/高 |
| M18 插件与Skill治理 | 已有配置/能力入口，本机Skill不同于业务插件 | DT `plugins/manifest.py::parse_manifest`、`loader.py::load_plugin_capability`、`lifecycle.py::PluginLifecycleManager` | B受控manifest/指令包版本与启停；C任意wheel执行 | venv非安全沙箱；上游业务Skill管理具体文件待验证，不虚构类 | P6/高 |
| M19 教师分析及可视化 | dashboard_statistics、教师聚合、RadarChart、OperationsDashboard已有 | AU `Java-backend/.../service/StatsService.java::getDashboardStats`；DT评估/学习数据契约 | B字段/交互参考，Vue现有组件展示来源/样本/区间 | 不复制Java统计服务；null非0，教师班级权非私人读取权 | P4/P5/P6/高 |
| M20 多角色回归 | tests/unit、integration、e2e及Vue测试已存在 | PW已安装Playwright API/BrowserContext | A工具使用，新增本项目真实Vue用例，不抄引擎 | Context隔离不代替DB权限；夹具页面不等于VueE2E | P2—P6/高 |

## 分类与评分边界

首轮静态模块评分仅作历史研究：DT eval 85.25、Mastery70.25、记忆71、AU58.75、BK71；不是当前性能验证或实施通行证。本轮不重跑评分，也不把其他候选前轮总分移入正式评分。>=75只进入重点方案，具体文件许可、安全、隔离门仍独立阻断。

所有目标代码位置在实施前局部对照当前仓库；上游路径没有对应新版本时沿固定pin核查，不编造源码。目标中已有能力优先复用，复杂模块不从V9目标中消失：若最终不适用，保留理由、源码证据、替代方案及验收影响。

维护/依赖/许可/测试完整审查仍按阶段补缺，不执行候选安装器、不进行真实模型调用。P1选纯模块不意味着DeepTutor全仓已安全审计。
