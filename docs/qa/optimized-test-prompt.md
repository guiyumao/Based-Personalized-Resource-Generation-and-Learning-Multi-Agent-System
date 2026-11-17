# Target
Refine：为当前 Vue3/Pinia、FastAPI/SQLAlchemy/Alembic 智学系统开发可复用本地 Zhixue QA MCP。目标为 Codex，未知模型快照；用户任务层承载本批事实，安全规则由 MCP 代码强制。
# Success Criteria
10 个带输入输出 Schema 的专用工具；批次可追踪；多角色真实 API 创建；可视化 Chrome 回归；失败证据与受控失败演练；显式确认清理；全局 Codex 配置保留已有项。未实测项标为未验证。
# External Context
loaded: docs/functionality.md、docs/testing/current-issues-summary-20261019.md、web-app/src/config/navigation.ts、tests/e2e/playwright_runtime.py、tests/e2e/specs/core.spec.mjs、DEV_STATE.md、scripts/run_no_cost_tests.py。
referenced: docs/openapi.yaml、common/models/learning.py、alembic/versions/、docs/aura-full-integration/03-feature-gap-matrix.md。
用户所说需求规格说明书尚未找到独立可识别文件；以功能文档、路由和现行 API 为依据，不编造正式需求编号。
# Optimized Prompt
1. 保留 Git 未提交改动，读取当前状态和需求证据。审计三个角色导航、路由、API、模型、迁移、历史缺陷；为每项功能记录来源、实现证据、测试映射与未验证状态，页面存在不能计为通过。
2. 用官方 TypeScript MCP SDK 开发 stdio 服务。提供 inspect_system、check_test_environment、create_test_users、seed_test_data、generate_test_cases、run_test_suite、verify_business_data、get_test_results、collect_failure_evidence、cleanup_test_data。每个调用校验批次 ID、状态与参数，输出结构化数据；不得接收任意命令、URL、SQL 或文件路径。
3. 批次限制在仓库 artifacts/zhixue-qa 中；使用独立 SQLite、知识目录和随机测试凭证，不加载生产 dotenv、不输出密码或 token。清理要求确认与批次身份匹配，拒绝符号链接、越界路径和运行中批次。失败如实保存。
4. 在隔离环境用真实 API 创建 2 管理员、3 教师、10 学生；唯一初始管理员允许测试引导入库。确定性生成多课程班级、成员、任务、知识及学习记录；基础历史种子与创建功能验证分开记录。关联完整性要有实际查询断言。
5. 复用已有 Playwright Test 与官方 Playwright MCP，不重新实现通用浏览器工具。保留 headed Chrome、独立角色 context、语义定位、失败截图、trace、HTML、控制台与接口证据；录像关闭。支持模块、优先级、角色筛选与 UI Mode。
6. 优先实现账号权限、师生链路、通知打卡计划、知识审核发布检索；再扩展画像、成绩单、问答、习题、课件、图谱、笔记闪卡、推荐及非功能矩阵。Mock AI 必须显式标注，不以无关题目作为学习证据；付费 DeepSeek 默认禁用且需额外授权预算。
7. 受控失败必须真实触发断言、产生报告；关闭故障再回归，保留两次历史。产品问题最多两轮最小修复；测试/环境错误单独归因；不得通过跳过、删断言、改报告制造成功。
8. 实际验证 SDK 协议工具发现、结构化结果、创建种子、可视化运行、数据关联、失败收集、回归、清理及重新启动 MCP 进程。配置接入 Codex，但 Codex 桌面整体重启验收需单独确认，不将子进程重启混同。
9. 保存源码、锁文件、运行说明、覆盖矩阵、真实结果与局限。禁止修改生产数据、暴露真实凭证、开发录屏剪辑或视频模块。无效输入、并发、过期身份、分页、网络与性能按真实能力逐项标记；不得虚构实现。
# Adapter Notes
工具参数定义以 SDK schema 为准，不要求内部思维链。跨模型沿用同一验收契约。
# Eval Set
已有配置不覆盖；批次 ../ 越界拒绝；未确认清理拒绝；运行中重复运行拒绝；受控失败不能记 pass；重启读取同一批次；AI 不相关证据不得通过（留出）。
# Optimization Log
A 最小改写保留原十节；B 按证据、工具契约、隔离、回归生命周期组织（采用）。人工逐项契约核对，未做独立模型 A/B 评分。关键改动：把隐含安全约束变为代码守卫，将完整覆盖目标与实际已验证状态分开。
# Residual Risks
全功能回归需要持续分批扩展；真实 AI 质量、跨设备部署与 Codex 桌面重启不得由本地 Mock/SDK 冒充。

