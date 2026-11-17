# V9 最终修订与优化报告

项目：智能教学推荐系统 V9；版本：V9-PROMPT-3；冻结日期：2026-11-01（Asia/Shanghai）。本轮仅文档修订，业务验收初始均为未执行。

## 1. 目标、基线与实际工具

本轮按附件修复V2技术/证据问题，而非重做V9或开始P1。根目录为当前智学工作区，main，HEAD `c89f480b85cc6c1f5c708ef53db02e464e15c6b8`。已有改动和V2原7文件保留，新内容仅写 `docs/v9-prompts-20261031/revision-v3/`；冻结不代表Git提交或系统发布。

实际工具是本地 `C:/Users/wdx/.codex/skills/prompt-optimizer/SKILL.md`，已通过functions.exec/tools.exec_command读取并按其Capture Contract、Context Inventory、候选重构、案例审查、选择收敛和验证流程执行。必要参考：core-patterns、model-family-notes、meta-optimization-loop。它是Skill指令工作流，不是远程优化API；没有独立优化器返回值、调用ID或模型A/B分数。

Target为Codex工程Prompt，模型snapshot未指定；平台规则优先，用户决定阶段授权，上游资料仅证据。输入附件逐字保存在[evidence/INPUT_SNAPSHOT.md](evidence/INPUT_SNAPSHOT.md)，V2、历史工件及源码输入登记见[轨迹](evidence/SKILL_OPTIMIZATION_TRACE.md)和[核验记录](evidence/SOURCE_VERIFICATION.md)。数据/AI/权限/费用边界不由提示词覆盖。

## 2. 修订前缺陷与采用方案

| 问题 | V3修订 | 理由 |
|---|---|---|
| pyBKT早期403与V2“已核实”无持久链 | 补存真实固定ref/commit响应，拆源码/根许可/声明依赖/安全/运行状态；正式分数空、研究保留 | 定位不等于完整审计，不能抹掉先后证据 |
| Playwright两个pin混淆 | eac为research_commit，a6为补充历史研究；runtime_version=1.61.1，runtime_commit待验证 | 研究提交与包安装版本没有推定映射 |
| 指标仅列名称、边界不全 | 冻结M契约四指标公式、分母、重复、无gold、失败、macro/micro及手算样例 | 避免Precision或空样本语义漂移 |
| 上游diff缺指标填0、只校验k | 全版本/集合可比、config允许变化、失败保留且不正式聚合 | 不能把不同实验或缺数据当提升 |
| P2/P4共享文件容易越界 | P2 provider只来源/引用/知识元数据；P4 consumer负责教学/难度/反馈 | 不重复检索/发布，不暗扩授权 |
| 微小数值改善即通过 | delta_min/epsilon/N_min/配对Bootstrap/延迟协议预冻结、六类结论 | 工程通过和效果达标分开 |
| P3缺拒绝/停用/撤销及迟到保护 | 七控制、六状态、source/revision/consent/lease重验，数据模型与AI授权分开 | 用户可控制且删除不复活 |
| P6一个大包掩盖未交付 | P6.1注册、P6.2治理、P6.3三端总回归独立验收 | 前两包通过不代表最终V9交付 |

候选A为V2末尾附勘误；独立复制仍带旧规则，未选。候选B为新目录同步五文档并将M/S/U/W契约内嵌对应阶段，选B。理由、同组E1—E8与保留H1/H2静态案例见[决策记录](evidence/REVISION_DECISIONS.md)。这是人工静态审阅与文档机械检查，没有执行不同模型/代理benchmark。

## 3. pyBKT证据结论

早期原始候选报告的REST403、无完整档案、未评分成立；后续对话的Model.py/根LICENSE定位也有真实工具痕迹，但不能推定完整审核。本轮GitHub MCP成功确认 `dddb7be5702bd749f73a3dcbc9db2f5640f8345e` 存在，并读取Model.py、LICENSE、pyproject.toml、setup.py。

fit/predict/evaluate/crossvalidate真实存在；根MIT已读。声明依赖numpy/pandas/requests、可选sklearn、setuptools/numpy构建及C++/OpenMP到纯Python回落已核。pickle.load/dump和urlopen路径需防不可信模型及下载。完整树的REST仍403，文件许可覆盖/第三方边界、依赖解析/漏洞、Windows构建及实际运行未完成。

因此：**pyBKT保留为待验证研究候选，不填正式分数，不进入已批准代码复用清单**。历史71分不进入V3正式评分。P5仍保留知识追踪目标，可先做本地基线/数据契约，证据充分后才批准候选适配。未删除候选或BKT目标。

## 4. Playwright版本结论

- research_commit：`eac236da288cdc3d0891278a61e1a876348950a0`（原候选审计pin，V3统一）。
- supplemental_research_commit：`a6fb02f5aa494764a21a637f2db6ea1031461935`（后续研究采样，MCP确认存在）。
- runtime_version：本轮读取本地playwright和@playwright/test包清单均`1.61.1`，不是从研究commit推断。
- runtime_commit：待验证，未证明npm包与任一pin的对应，也未建立两个提交的升级/祖先关系。

两个commit均真实，不分别代表“研究版本和运行版本”。本轮没有启动浏览器或升级依赖；历史浏览器证据仍标历史测试未复验。实际包路径和哈希见RUNTIME_PACKAGES.json。

## 5. 指标与效果规范

本轮实际读取固定DT commit的metrics.py、test_eval_metrics.py、diff.py、test_eval_diff.py，响应原文和blob SHA已保存，测试仅读取未执行。Precision分母确为min(n,K)，不是固定K；Recall去重gold、MRR有cutoff、hit为查询级0/1、聚合是macro。V3保留该Precision口径，增加doc_id重复槽位处理、严格K类型、无相关/null、空聚合/null、micro与失败保留，使用显式metric_version=v9-passage-dedup-1。

数学公式/输入/分母/边界/聚合/非法输入和A—D手算样例完整写于验收门M节及P1独立Prompt。直接比较要求dataset_fingerprint、annotation_version、qrels_version、corpus/index_snapshot、metric_version、K与完整查询集合等一致；config_fingerprint允许不同。缺失指标不能填0，失败不能删除。本地差异是有意适配，不冒称与上游完全同义。

P2采用S契约：主/次指标、最小实际意义提升、非劣效、样本量、配对Bootstrap、延迟环境/并发/预热/重复/超时/向量耗时在正式前冻结；1.2倍p95仅拟定护栏。缺业务阈值或样本不足不判达标。六个effect_verdict限定且与未执行状态分开。

## 6. 业务边界、完整目标与阶段

顶层仍P1—P6，名称/职责在主Prompt、阶段Prompt、矩阵、验收门一致。P2只检索/发布/缓存/来源质量，P4负责掌握门控、目标、内容难度、课件习题、错因、复习、路径和师生反馈，消费P2契约。共享文件跨界修改先给设计差异，不能靠“都叫资源生成”重复实施。

P3保留L1/L2/L3与AssistantMemory，新增查看/溯源/确认/拒绝/修改/删除/停用，状态derived/user_confirmed/rejected/expired/invalidated/deleted。明确版本确认、源失效、撤销确认、停用双开关与Worker防复活。教师和管理员私人读取权限不扩大；数据模型审查不授权AI推理模型。

P6.1能力/工具/角色/Worker审计；P6.2受控manifest/生命周期/版本/权限/Skill治理；P6.3学生路径画像与记忆来源、教师学情/推荐、管理员知识任务状态、掌握趋势、真实Vue和系统总回归。四种Skill/插件概念分开；不默认运行第三方Python、venv非沙箱。三包分别报告，P6.3未完成不得V9最终交付。

全部原目标继续保留：Mastery、L1/L2/L3、多智能体、智能资源、自适应教学、掌握追踪、错题、间隔复习、BKT、推荐对照、三端、知识库自动维护、可视化、自动测试、插件和Skill治理。复杂模块待验证/不适用时保留技术理由和替代，不从目标中消失。

## 7. 输出、验证与冻结

五正式输出：主提示词、六阶段独立Prompt、融合矩阵、验收门和本报告。证据包括输入、Skill轨迹、决策、固定源码/提交/运行包、原始工件索引、静态检查、V2保护与最终清单。

静态验证检查：UTF-8/链接/围栏、六阶段15字段、M/S/U/W内嵌一致、版本与名称、BK采用状态、PW字段、职责与状态/预算、P6三个包、原目标保留、V2和历史证据哈希、Git tracked diff及写入范围。结果见[evidence/STATIC_CHECKS.md](evidence/STATIC_CHECKS.md)及[evidence/FINAL_MANIFEST.json](evidence/FINAL_MANIFEST.json)；它们不构成业务测试通过。

冻结的含义是五文件内容以最终SHA256清单为准。原V2不覆盖，配套历史证据不改；后续修订应创建新revision并登记变更，不把“冻结”解释成锁Git、设置全局只读权限或发布上线。

## 8. 剩余问题与停止

BK文件许可/完整依赖/测试、PW runtime_commit与完整依赖、其他候选分文件授权/安全/效果仍待验证。统计阈值和样本量未获业务认可；P2效果尚未执行，不能填写达标结果。文档规则/手算复核不证明实际代理、算法或业务实现正确。

本轮未修改FastAPI/Vue/SQLAlchemy/配置/接口，不读.env/密钥/私人数据库，不执行Alembic、DeepSeek/付费API、安装、浏览器业务测试、RRF合并、提交推送PR，不启动P1—P6。完成文档及证据后停止，等待用户明确授权P1。

## 冻结阶段名称

- P1：离线RAG指标与eval-diff
- P2：知识检索与来源质量
- P3：长期学习记忆与用户控制
- P4：自适应教学与资源生成
- P5：知识追踪与推荐离线对照
- P6：能力注册、受控治理与三端总回归
