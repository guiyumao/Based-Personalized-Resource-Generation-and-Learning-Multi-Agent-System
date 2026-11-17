# 固定源码与版本证据核验

项目：智能教学推荐系统 V9；版本：V9-PROMPT-3；日期：2026-11-01（Asia/Shanghai）。本轮仅定向只读核验，未运行上游/业务测试或依赖安装。

## 证据位置和时间线

原始候选工件真实位置为 `C:/Users/wdx/.codex/worktrees/github-project-scout/docs/github-project-scout/`，不是当前main中的V9目录。本轮已读取候选报告、search-mcp.json（15组查询）、ratings.json、scores.json、全部五个candidates/*.json及module-evidence.json，并登记路径/哈希于HISTORICAL_ARTIFACT_INDEX.json。原始ratings/scores只有RF/GR/GM/RC/PW，不含pyBKT。

该早期报告明确记录pyBKT补充inspect的403与无完整档案、未评分。后续V9对话有按固定ref读取Model.py/LICENSE的工具结果，但V2提示词目录只保存总结，没有完整候选快照。因此“早期403”与“后续定位到源码”不构成逻辑矛盾；也不能把后续片段定位推成全部审核完成。本轮补存实际响应，不改写早期文件。

## 本轮调用与失败

GitHub MCP的fetch_file本轮可用：以repository_full_name、ref=固定commit、path参数读取源码；fetch_commit以repo_full_name、commit_sha查询提交。实际响应在FIXED_SOURCE_RESPONSES.json及COMMIT_RESPONSES.json，包含返回blob SHA/URL/内容。

无认证GitHub REST对BK commit/tree与两个PW commit均遇到403 rate limit exceeded；原始失败记录保存为BK_COMMIT.json、BK_TREE.json、PW_OLD.json、PW_NEW.json。随后改用现有MCP成功核验commit/文件，不伪称REST成功；未尝试绕过认证、安装工具或重试相同失败请求。BK完整树仍未获得，不推断没有分目录许可。

## pyBKT：保留研究，正式采用待验证

- 仓库：CAHLR/pyBKT，commit `dddb7be5702bd749f73a3dcbc9db2f5640f8345e` 经fetch_commit成功核验，提交说明为Declare python_requires >=3.10相关合并。
- `source-py/pyBKT/models/Model.py` blob `e43883de050a84b132f955480d22974a0eff9478`。fit第66行、predict第115行、evaluate第163行、crossvalidate第195行真实存在；save/load/fetch_dataset等入口也存在。
- 根LICENSE blob `b4306f275478362326a0a54ebfeb2972e415c7c0` 为MIT及CAHL版权。Model.py头部为作者说明，没有独立SPDX/许可文本；完整树403，未排除分目录/第三方限制。因此只标“根许可证已核实，具体文件最终许可覆盖待验证”，不能说全部文件许可通过。
- pyproject.toml声明setuptools/numpy构建；setup.py声明python>=3.10、numpy/pandas/requests和可选scikit-learn，尝试C++/OpenMP扩展后回落source-py。只核对了声明，未解析安装依赖、未运行安全扫描或验证Windows编译。
- Model.py第350行pickle.dump，第360行pickle.load，第373行urllib2.urlopen。反序列化/下载可触发不可信输入或网络风险；禁止接不可信pickle和未授权下载。数据/训练划分、数值/性能和模型适用性未运行验证。
- 结论：已核实源码定位/具体接口和根许可；完整文件许可、传递依赖/安全、训练测试仍待验证。**保留P5研究候选，正式评分为空，不进入已批准代码复用清单**。V2中的71分只作为未冻结历史静态判断，不继承为正式分数。

## Playwright：两个研究提交与运行版本分离

| 字段 | 核验值与用途 |
|---|---|
| research_commit | `eac236da288cdc3d0891278a61e1a876348950a0`；原候选审计pin，V3统一保留为研究基准 |
| supplemental_research_commit | `a6fb02f5aa494764a21a637f2db6ea1031461935`；后续V9研究采样pin，真实存在，非安装依据 |
| runtime_version | 本地package.json读取playwright与@playwright/test均为`1.61.1` |
| runtime_commit | 待验证；没有把npm版本对应到上述任一commit的证据 |

fetch_commit分别返回eac的custom matchers文档提交、a6的chromium字体处理提交；它们是两个不同研究对象，并不分别代表“研究版本/运行版本”。未核对祖先关系，不宣称升级路线。完整包清单路径、解析后的真实路径和字节哈希见RUNTIME_PACKAGES.json；tests/e2e下playwright路径解析到workspace包，不能当两次独立安装证据。没有启动浏览器，没有升级/下载依赖。未来实施前须再次读取实际运行版本。

## DeepTutor：指标与测试源码已核对，未执行

commit `1ea7df155447f4caf0e3abc86b3ff5395479cd4a`；metrics.py blob `21579c1c04f2cae42ad6ba03058ece3dbc4b6da2`；test_eval_metrics.py blob `b22f34c106f15957437afe1ea1bd329b46862141`；diff.py blob `1e6b07cc7f3da18fadea59d90f662bd2ab785885`；test_eval_diff.py blob `e7fd538cd7a375a8cda8951e8b1414bc6e4dce2f`。

真实语义：hits每一排名对应一组金标片段索引；Recall合并gold去重；Precision分母为实际返回数量min(n,K)，重复覆盖同gold的不同排名仍可相关；MRR截K内首命中倒数；hit单查询0/1。_require_k使用int转换，非正数拒绝；无gold返回0，空聚合返回0；聚合是macro，键mrr不是显式MRR@K。测试明确验证short-list分母、重复gold、截断、macro和空列表，不能根据函数名替换为另一Precision口径。

diff._normalize将缺失指标设0，diff_reports只强制相同k、按ID对齐增删case，失败case不作delta。V3明确加强输入、版本、失败与不适用处理；差异写入metric_version=v9-passage-dedup-1。nDCG/MAP本轮不作正式P1指标，不宣称已废除后续扩展。原始测试只读取，没有执行。

## 统一状态词与范围

“已核实源码/许可证/依赖/具体模块”必须带范围；依赖声明不等于安装解析或漏洞审计；“已运行测试”必须有实际命令/退出码/日志。本轮无候选符合新增“已运行测试”。既有RF局部适配和PW浏览器记录为历史测试未复验，不是上游全套通过。

八候选逐项状态在V3矩阵；源码pin不自动填满其他状态，待验证/阻断不被分数覆盖。所有本轮业务验收仍未执行。
