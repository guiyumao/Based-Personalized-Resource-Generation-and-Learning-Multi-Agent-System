# Zhixue QA MCP

本地 stdio MCP，Node 官方 SDK v1 维护分支，依赖锁文件固定。服务器根据自身位置定位仓库，不依赖 Codex 的 cwd；不可脱离本项目数据模型独立运行。

安装：本目录执行 npm ci --registry=https://registry.npmjs.org；复用项目 Python、Chrome 和 tests/e2e 的 Playwright Test。
启动：node server.mjs。验证：node verify.mjs（会创建隔离批次、真实打开 Chrome、故意失败、回归并显式清理该验收批次）。安全测试：npm test。

Codex 全局配置已登记 zhixue-qa。移动仓库后用 codex mcp remove zhixue-qa 再 codex mcp add 指向新的绝对 server.mjs 路径，不替换其他 MCP。当前服务使用 Node 24.21.0 和 Anaconda Python 的绝对路径；另一台 Windows 需更新。

调用顺序：
1. inspect_system / check_test_environment；
2. create_test_users({batch_id:"qa-your-run"})；
3. seed_test_data / verify_business_data；
4. generate_test_cases / run_test_suite({batch_id,module:"all",priority:"all",role:"all"})；
5. get_test_results 轮询直至 PASSED/FAILED/INTERRUPTED；
6. collect_failure_evidence 返回本地文件清单；
7. 用户明确确认后调用 cleanup_test_data({batch_id,confirm:true,confirm_batch_id:batch_id})。

每个 run 从离线种子库创建新的 attempt，不污染种子；结果按 attempt 保存，旧失败不会被后来的成功覆盖。module 可选 all/users/classroom/learning/knowledge/control，priority 可选 all/P0/P1，role 可选 all/student/teacher/admin。全部筛选条件取交集，没有匹配用例时 Playwright 返回失败，不伪装成功。ui_mode=true 打开 Playwright UI；默认 headed Chrome，录像关闭。

数据：只有初始管理员是引导入库，其余14人通过真实 users API创建。班级、课程、成员、作业、教学范围、计划和打卡走正式 API；练习和成绩/活动为 SYNTHETIC_HISTORY 种子，不算 UI 创建验收。用户名/关系确定，密码和 JWT 随批次随机且不返回工具输出。

所有批次仅位于 artifacts/zhixue-qa/，不允许任意命令、URL、SQL或目标路径。批次锁防止跨 MCP 进程并发变更。异常退出会保留锁，返回 INTERRUPTED；此时先检查该批次进程是否已退出，再由人工处理锁，不能对运行批次强制清理。端口 15187/18206 被占用时启动失败并保留日志，不杀其他项目进程。

MCP进程重启恢复查询已验证；Codex桌面关闭重开需要用户操作，尚未验证，配置持久化不等于该项通过。

工具完整 JSON Schema：docs/qa/tool-schemas.json。范围及局限：docs/qa/coverage-matrix.md。原始 trace/HAR 风格网络记录可能含随机测试身份，勿公开；工具只返回文件名，生产凭证不进入隔离环境。

自动修复策略：最多两轮最小修复由 Codex 代理执行并记录；服务器不接受任意代码执行或自动改写产品源码。未实现完整全站 AI 语义质量评估，真实 DeepSeek 默认禁用，需另行授权预算。
