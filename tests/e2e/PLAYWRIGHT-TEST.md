# 可视化隔离测试

仓库根目录运行 `powershell -NoProfile -File tests/e2e/run-playwright.ps1`。
依赖 Node、Python 项目依赖、本机 Chrome；`npm ci --prefix tests/e2e --registry=https://registry.npmjs.org` 恢复锁定的测试依赖。

入口 `playwright_runtime.py` 挂载真实服务路由，复用 `run_no_cost_tests.py` 隔离环境，使用独立 SQLite、知识目录和随机 JWT 密钥，不加载生产 dotenv。端口 15187、18206 必须空闲；冲突时不会终止已有进程。
单个 Chrome 项目、一个 worker、无自动重试。可视化模式，关闭录像。输出位于每次新建的 `artifacts/playwright-test-*`，包括 HTML 报告、失败截图/trace、console diagnostics 和 command.log 服务日志；trace 可含测试凭证，仅用于本地排查。

四个测试覆盖：管理员建用户、重复用户/非法角色/越权；打卡持久化、通知读取；知识审核发布及学生词法检索；班级创建、学生加入、跨角色同步、课程范围、作业任务及刷新持久化。
通知推送/已读闭环、学生自主学习计划编辑、完整异常输入矩阵、真实跨设备与分布式服务部署验收仍需扩展，不能由这四项替代。

退出时关闭测试服务与 Vite；浏览器由测试 runner 关闭。清理数据时先确认测试已退出，再删除本次明确的 `artifacts/playwright-test-时间戳` 目录，所有新增用户、班级、知识和向量数据均在该目录中。不要删除共享运行库或修改生产账户。
