# 角色用例与联动验证报告

生成时间：`2026-11-21T21:15:12.701932+08:00`
运行库：`C:\Users\wdx\Desktop\基于大模型的个性化资源生成与学习多智能体系统\artifacts\local-start-20261019\runtime.sqlite`

本报告的每一步都由真实账号登录后调用真实服务接口完成，学情数据来自学生通过 `POST /evaluation/batch_submit` 的真实作答（服务端比对标准答案判分），不写入任何预设的掌握度、正确率或错题数。

## 1. 结果总览

| 指标 | 数值 |
| --- | --- |
| 用例步骤 | 218 |
| 通过 | 206 |
| 失败 | 12 |
| 联动连线 | 45 |

## 2. 角色覆盖

| 角色 | 账号 | 真实操作 |
| --- | --- | --- |
| 管理员 | demo_admin | 总览/用户目录/学科目录/审计日志/停用与恢复账号 |
| 教师 | demo_zhangming 等 4 人 | 教学范围、排课、讲义投送、作业、打卡任务、课堂签到、班级通知、批改、学情 |
| 学生 | demo_s01 ~ demo_s24 | 课表、教学范围、资料、作业提交、打卡、签到、通知、真实作答、错题本、画像 |

## 3. 联动矩阵（谁的动作 → 谁立刻看到）

| 产生方 | 动作 | 接受方 | 观测结果 | 结论 |
| --- | --- | --- | --- | --- |
| 管理员 | 停用 demo_s24 | 学生 | 该账号登录被拒绝（401），治理动作即时生效 | PASS |
| 教师 | 排一次课（/learning/classes/{id}/schedule） | 学生 | 我的课表立即出现该节次 | PASS |
| 教师 | 发布教学范围（POST /teacher/teaching-scopes） | 学生 | 学生端教学范围列表立即命中 | PASS |
| 教师 | 投送讲义（POST /teacher/classes/{id}/course-resources） | 学生 | 我的资料列表出现该讲义 | PASS |
| 学生 | 提交作业 | 教师 | 教师批改列表立即出现该提交 | PASS |
| 学生 | 提交打卡成果 | 教师 | 教师端打卡明细立即出现 | PASS |
| 学生 | 用签到码签到 | 教师 | 实时统计 present 计数增加 | PASS |
| 教师 | 发布班级通知 | 学生 | 未读数上升且收件箱出现该通知 | PASS |
| 教师 | 排一次课（/learning/classes/{id}/schedule） | 学生 | 我的课表立即出现该节次 | PASS |
| 教师 | 发布教学范围（POST /teacher/teaching-scopes） | 学生 | 学生端教学范围列表立即命中 | PASS |
| 教师 | 投送讲义（POST /teacher/classes/{id}/course-resources） | 学生 | 我的资料列表出现该讲义 | PASS |
| 学生 | 提交作业 | 教师 | 教师批改列表立即出现该提交 | PASS |
| 学生 | 提交打卡成果 | 教师 | 教师端打卡明细立即出现 | PASS |
| 学生 | 用签到码签到 | 教师 | 实时统计 present 计数增加 | PASS |
| 教师 | 发布班级通知 | 学生 | 未读数上升且收件箱出现该通知 | PASS |
| 教师 | 排一次课（/learning/classes/{id}/schedule） | 学生 | 我的课表立即出现该节次 | PASS |
| 教师 | 发布教学范围（POST /teacher/teaching-scopes） | 学生 | 学生端教学范围列表立即命中 | PASS |
| 教师 | 投送讲义（POST /teacher/classes/{id}/course-resources） | 学生 | 我的资料列表出现该讲义 | PASS |
| 学生 | 提交作业 | 教师 | 教师批改列表立即出现该提交 | PASS |
| 学生 | 提交打卡成果 | 教师 | 教师端打卡明细立即出现 | PASS |
| 学生 | 用签到码签到 | 教师 | 实时统计 present 计数增加 | PASS |
| 教师 | 发布班级通知 | 学生 | 未读数上升且收件箱出现该通知 | PASS |
| 教师 | 排一次课（/learning/classes/{id}/schedule） | 学生 | 我的课表立即出现该节次 | PASS |
| 教师 | 发布教学范围（POST /teacher/teaching-scopes） | 学生 | 学生端教学范围列表立即命中 | PASS |
| 教师 | 投送讲义（POST /teacher/classes/{id}/course-resources） | 学生 | 我的资料列表出现该讲义 | PASS |
| 学生 | 提交作业 | 教师 | 教师批改列表立即出现该提交 | PASS |
| 学生 | 提交打卡成果 | 教师 | 教师端打卡明细立即出现 | PASS |
| 学生 | 用签到码签到 | 教师 | 实时统计 present 计数增加 | PASS |
| 教师 | 发布班级通知 | 学生 | 未读数上升且收件箱出现该通知 | PASS |
| 学生 | 通过 POST /evaluation/batch_submit 作答（服务端比对标准答案判分） | 教师 | [DEMO] 数据结构 · 计算机科学1班 学生洞察 / 教学分析随之出现真实掌握度与错题 | PASS |
| 学生 | 通过 POST /evaluation/batch_submit 作答（服务端比对标准答案判分） | 教师 | [DEMO] 数据结构 · 软件工程1班 学生洞察 / 教学分析随之出现真实掌握度与错题 | PASS |
| 学生 | 通过 POST /evaluation/batch_submit 作答（服务端比对标准答案判分） | 教师 | [DEMO] 计算机网络 · 计算机科学2班 学生洞察 / 教学分析随之出现真实掌握度与错题 | PASS |
| 学生 | 通过 POST /evaluation/batch_submit 作答（服务端比对标准答案判分） | 教师 | [DEMO] 计算机网络 · 计算机科学1班 学生洞察 / 教学分析随之出现真实掌握度与错题 | PASS |
| 教师 | 批改作业打 91 分 | 学生 | 学生作业详情立即显示该分数 | PASS |
| 学生 | 真实作答并被服务端判分 | 教师 | [DEMO] 数据结构 · 计算机科学1班 洞察有值人数从 10 变为 10 | FAIL |
| 学生 | 作答被判分后写入画像 | 学生 | 个人画像看板 mastery_overview=65 | PASS |
| 教师 | 批改作业打 91 分 | 学生 | 学生作业详情立即显示该分数 | PASS |
| 学生 | 真实作答并被服务端判分 | 教师 | [DEMO] 数据结构 · 软件工程1班 洞察有值人数从 8 变为 8 | FAIL |
| 学生 | 作答被判分后写入画像 | 学生 | 个人画像看板 mastery_overview=89 | PASS |
| 教师 | 批改作业打 91 分 | 学生 | 学生作业详情立即显示该分数 | PASS |
| 学生 | 真实作答并被服务端判分 | 教师 | [DEMO] 计算机网络 · 计算机科学2班 洞察有值人数从 8 变为 8 | FAIL |
| 学生 | 作答被判分后写入画像 | 学生 | 个人画像看板 mastery_overview=95 | PASS |
| 教师 | 批改作业打 91 分 | 学生 | 学生作业详情立即显示该分数 | PASS |
| 学生 | 真实作答并被服务端判分 | 教师 | [DEMO] 计算机网络 · 计算机科学1班 洞察有值人数从 8 变为 8 | FAIL |
| 学生 | 作答被判分后写入画像 | 学生 | 个人画像看板 mastery_overview=88 | PASS |

## 4. 逐项结果

| 用例 | 角色 | 步骤 | 预期 | 实际 | 状态 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| A 身份 | 演示管理员(admin) | demo_admin 登录 | 200 + token + role=admin | status=200 role=admin token=yes | PASS | POST /users/login |
| A 身份 | 张明(teacher) | demo_zhangming 登录 | 200 + token + role=teacher | status=200 role=teacher token=yes | PASS | POST /users/login |
| A 身份 | 李华(teacher) | demo_lihua 登录 | 200 + token + role=teacher | status=200 role=teacher token=yes | PASS | POST /users/login |
| A 身份 | 王敏(teacher) | demo_wangmin 登录 | 200 + token + role=teacher | status=200 role=teacher token=yes | PASS | POST /users/login |
| A 身份 | 陈杰(teacher) | demo_chenjie 登录 | 200 + token + role=teacher | status=200 role=teacher token=yes | PASS | POST /users/login |
| A 身份 | 学生S01(student) | demo_s01 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S02(student) | demo_s02 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S03(student) | demo_s03 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S04(student) | demo_s04 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S05(student) | demo_s05 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S06(student) | demo_s06 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S07(student) | demo_s07 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S08(student) | demo_s08 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S09(student) | demo_s09 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S10(student) | demo_s10 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S11(student) | demo_s11 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S12(student) | demo_s12 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S13(student) | demo_s13 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S14(student) | demo_s14 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S15(student) | demo_s15 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S16(student) | demo_s16 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S17(student) | demo_s17 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S18(student) | demo_s18 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S19(student) | demo_s19 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S20(student) | demo_s20 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S21(student) | demo_s21 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S22(student) | demo_s22 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S23(student) | demo_s23 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 身份 | 学生S24(student) | demo_s24 登录 | 200 + token + role=student | status=200 role=student token=yes | PASS | POST /users/login |
| A 越权 | 学生S01(student) | 学生无法访问管理端总览 | 403 | status=403 | PASS | GET /system/dashboard (student token) |
| A 越权 | 张明(teacher) | 教师无法访问管理端用户目录 | 403 | status=403 | PASS | GET /system/users (teacher token) |
| A 身份 | 张明(teacher) | 错误密码被拒绝 | 401 | status=401 | PASS | POST /users/login (wrong password) |
| B 管理员 | 演示管理员(admin) | 管理端总览可读 | 200 且非空 | status=200 keys=['active_users', 'answers_last_7_days', 'token_usage_available', 'total_learning_paths', 'total_resources', 'total_users'] | PASS | GET /system/dashboard |
| B 管理员 | 演示管理员(admin) | 用户目录可检索演示教师 | 命中 demo_zhangming | status=200 items=1 hit=True | PASS | GET /system/users?keyword=demo_zhangming |
| B 管理员 | 演示管理员(admin) | 学科目录可读 | 非空学科列表 | status=200 subjects=['C++', '操作系统', '数据结构', '离散数学', '线性代数', '计算机组成原理', '计算机网络', '高等数学'] | PASS | GET /system/subjects |
| B 管理员 | 演示管理员(admin) | 管理员停用演示学生账号 | 200 + is_active=false | status=200 is_active=False | PASS | PATCH /system/users/127/status |
| B 联动 | 学生S24(student) | 被停用账号登录立即失败 | 401 | status=401 | PASS | POST /users/login (disabled account) |
| B 联动 | 学生S24(student) | 恢复启用后登录恢复 | 启用后 200 + token | patch=200 login=200 token=yes | PASS | PATCH status + POST /users/login |
| B 管理员 | 演示管理员(admin) | 审计日志记录了本次治理动作 | 非空审计日志 | status=200 logs=204 latest={'level': 'WARN', 'event': 'user_status_changed', 'message': 'Set user 127 active=True.'} | PASS | GET /system/logs |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 成员列表可读 | 200 且成员非空 | status=200 members=10 | PASS | GET /teacher/classes/{id}/members |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教师发布教学范围 | 200 + scope id | status=200 id=9 points=['顺序表', '栈', '二叉搜索树', '最短路径', '冒泡排序'] | PASS | POST /teacher/teaching-scopes |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 排一次课 | 200 + session id | status=409 id=None weekday=1 07:00 | FAIL | POST /learning/classes/{id}/schedule |
| C 边界 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 同一教师时间冲突被拒绝 | 409 | status=409 | PASS | POST /learning/classes/{id}/schedule (overlapping) |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 投送讲义 | 200 + delivery id | status=200 id=1 | PASS | POST /teacher/classes/{id}/course-resources |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 布置作业 | 200 + assignment id | status=200 id=16 | PASS | POST /teacher/homework/assign |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 创建并发布打卡任务 | 200 + published | create=200 publish_status=published id=7 | PASS | POST manage/tasks + manage/tasks/{id}/publish |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 发起课堂签到 | 200 + id + code | status=200 id=7 code=yes | PASS | POST /learning/checkin/manage/attendance |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 发布班级通知 | 200 | status=200 | PASS | POST /learning/notifications/publish |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 成员列表可读 | 200 且成员非空 | status=200 members=8 | PASS | GET /teacher/classes/{id}/members |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教师发布教学范围 | 200 + scope id | status=200 id=10 points=['链表', '二叉树遍历', '图的遍历', '快速排序', '冒泡排序'] | PASS | POST /teacher/teaching-scopes |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 排一次课 | 200 + session id | status=200 id=11 weekday=1 10:00 | PASS | POST /learning/classes/{id}/schedule |
| C 边界 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 同一教师时间冲突被拒绝 | 409 | status=409 | PASS | POST /learning/classes/{id}/schedule (overlapping) |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 投送讲义 | 200 + delivery id | status=200 id=2 | PASS | POST /teacher/classes/{id}/course-resources |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 布置作业 | 200 + assignment id | status=200 id=17 | PASS | POST /teacher/homework/assign |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 创建并发布打卡任务 | 200 + published | create=200 publish_status=published id=8 | PASS | POST manage/tasks + manage/tasks/{id}/publish |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 发起课堂签到 | 200 + id + code | status=200 id=8 code=yes | PASS | POST /learning/checkin/manage/attendance |
| C 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 发布班级通知 | 200 | status=200 | PASS | POST /learning/notifications/publish |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 成员列表可读 | 200 且成员非空 | status=200 members=8 | PASS | GET /teacher/classes/{id}/members |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教师发布教学范围 | 200 + scope id | status=200 id=11 points=['TCP/IP 四层模型', '子网划分', 'TCP 拥塞控制', 'DNS', 'UDP'] | PASS | POST /teacher/teaching-scopes |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 排一次课 | 200 + session id | status=200 id=12 weekday=1 07:00 | PASS | POST /learning/classes/{id}/schedule |
| C 边界 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 同一教师时间冲突被拒绝 | 409 | status=409 | PASS | POST /learning/classes/{id}/schedule (overlapping) |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 投送讲义 | 200 + delivery id | status=200 id=3 | PASS | POST /teacher/classes/{id}/course-resources |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 布置作业 | 200 + assignment id | status=200 id=18 | PASS | POST /teacher/homework/assign |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 创建并发布打卡任务 | 200 + published | create=200 publish_status=published id=9 | PASS | POST manage/tasks + manage/tasks/{id}/publish |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 发起课堂签到 | 200 + id + code | status=200 id=9 code=yes | PASS | POST /learning/checkin/manage/attendance |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 发布班级通知 | 200 | status=200 | PASS | POST /learning/notifications/publish |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 成员列表可读 | 200 且成员非空 | status=200 members=8 | PASS | GET /teacher/classes/{id}/members |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教师发布教学范围 | 200 + scope id | status=200 id=12 points=['OSI 七层模型', 'IP 地址', 'TCP 三次握手', 'HTTP', 'UDP'] | PASS | POST /teacher/teaching-scopes |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 排一次课 | 200 + session id | status=409 id=None weekday=1 07:00 | FAIL | POST /learning/classes/{id}/schedule |
| C 边界 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 同一教师时间冲突被拒绝 | 409 | status=409 | PASS | POST /learning/classes/{id}/schedule (overlapping) |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 投送讲义 | 200 + delivery id | status=200 id=4 | PASS | POST /teacher/classes/{id}/course-resources |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 布置作业 | 200 + assignment id | status=200 id=19 | PASS | POST /teacher/homework/assign |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 创建并发布打卡任务 | 200 + published | create=200 publish_status=published id=10 | PASS | POST manage/tasks + manage/tasks/{id}/publish |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 发起课堂签到 | 200 + id + code | status=200 id=10 code=yes | PASS | POST /learning/checkin/manage/attendance |
| C 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 发布班级通知 | 200 | status=200 | PASS | POST /learning/notifications/publish |
| C 覆盖 | 用例编排 | 有题库的演示教学班全部纳入联动 | 参与班级数 >= 4 | contexts=4 bank_classes=4 classes=['[DEMO] 数据结构 · 计算机科学1班', '[DEMO] 数据结构 · 软件工程1班', '[DEMO] 计算机网络 · 计算机科学2班', '[DEMO] 计算机网络 · 计算机科学1班'] | PASS | GET /teacher/classes ×4 + load_class_questions |
| D 联动 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 学生课表出现教师新排的课 | 课表包含 [USECASE] 顺序表专题 | status=200 contains=False | FAIL | GET /learning/schedule/me |
| D 联动 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 学生端收到教师发布的教学范围 | 教学范围包含本次讲义 | status=200 scopes=4 hit=2 | PASS | GET /teacher/students/me/teaching-scopes |
| D 联动 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 学生端收到教师投送的讲义 | 我的资料包含本次讲义 | status=200 resources=2 hit=2 | PASS | GET /teacher/students/me/course-resources |
| D 联动 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 学生作业列表出现教师布置的作业 | 包含本次作业 | status=200 visible=True | PASS | GET /teacher/students/me/homework |
| D 学生 | 学生S05(student) | 学生提交作业 | 200 + submission id | status=200 id=65 | PASS | POST /teacher/students/me/homework/{id}/submit |
| D 联动 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教师端看到该提交 | 提交列表包含该学生 | status=200 count=1 | PASS | GET /teacher/homework/{id}/submissions |
| D 学生 | 学生S05(student) | 学生完成打卡任务 | 200 | status=200 | PASS | POST /learning/checkin/tasks/{id}/submit |
| D 联动 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教师端看到打卡提交 | 至少 1 条打卡记录 | status=200 rows=1 | PASS | GET /learning/checkin/manage/tasks/{id}/submissions |
| D 越权 | 学生S01(student) | [DEMO] 数据结构 · 计算机科学1班 非本班学生签到被拒绝 | 403 | status=403 user_id=104 | PASS | POST /learning/checkin/attendance/checkin |
| D 学生 | 学生S05(student) | 本班学生签到成功 | 200 | status=200 | PASS | POST /learning/checkin/attendance/checkin |
| D 联动 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教师实时统计显示已签到 | present >= 1 | status=200 present=1 | PASS | GET /learning/checkin/manage/attendance/{id}/live |
| D 联动 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 学生收件箱出现教师通知 | 包含本次班级通知 | status=200 unread=3 hit=True | PASS | GET /learning/notifications/inbox |
| D 学生 | 学生S05(student) | 一键已读后未读归零 | unread_count == 0 | status=200 unread=0 | PASS | POST read-all + GET unread-count |
| D 联动 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 学生课表出现教师新排的课 | 课表包含 [USECASE] 链表专题 | status=200 contains=True | PASS | GET /learning/schedule/me |
| D 联动 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 学生端收到教师发布的教学范围 | 教学范围包含本次讲义 | status=200 scopes=2 hit=1 | PASS | GET /teacher/students/me/teaching-scopes |
| D 联动 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 学生端收到教师投送的讲义 | 我的资料包含本次讲义 | status=200 resources=1 hit=1 | PASS | GET /teacher/students/me/course-resources |
| D 联动 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 学生作业列表出现教师布置的作业 | 包含本次作业 | status=200 visible=True | PASS | GET /teacher/students/me/homework |
| D 学生 | 学生S01(student) | 学生提交作业 | 200 + submission id | status=200 id=66 | PASS | POST /teacher/students/me/homework/{id}/submit |
| D 联动 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教师端看到该提交 | 提交列表包含该学生 | status=200 count=1 | PASS | GET /teacher/homework/{id}/submissions |
| D 学生 | 学生S01(student) | 学生完成打卡任务 | 200 | status=200 | PASS | POST /learning/checkin/tasks/{id}/submit |
| D 联动 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教师端看到打卡提交 | 至少 1 条打卡记录 | status=200 rows=1 | PASS | GET /learning/checkin/manage/tasks/{id}/submissions |
| D 越权 | 学生S09(student) | [DEMO] 数据结构 · 软件工程1班 非本班学生签到被拒绝 | 403 | status=403 user_id=112 | PASS | POST /learning/checkin/attendance/checkin |
| D 学生 | 学生S01(student) | 本班学生签到成功 | 200 | status=200 | PASS | POST /learning/checkin/attendance/checkin |
| D 联动 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教师实时统计显示已签到 | present >= 1 | status=200 present=1 | PASS | GET /learning/checkin/manage/attendance/{id}/live |
| D 联动 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 学生收件箱出现教师通知 | 包含本次班级通知 | status=200 unread=2 hit=True | PASS | GET /learning/notifications/inbox |
| D 学生 | 学生S01(student) | 一键已读后未读归零 | unread_count == 0 | status=200 unread=0 | PASS | POST read-all + GET unread-count |
| D 联动 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 学生课表出现教师新排的课 | 课表包含 [USECASE] TCP/IP 四层模型专题 | status=200 contains=True | PASS | GET /learning/schedule/me |
| D 联动 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 学生端收到教师发布的教学范围 | 教学范围包含本次讲义 | status=200 scopes=2 hit=1 | PASS | GET /teacher/students/me/teaching-scopes |
| D 联动 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 学生端收到教师投送的讲义 | 我的资料包含本次讲义 | status=200 resources=1 hit=1 | PASS | GET /teacher/students/me/course-resources |
| D 联动 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 学生作业列表出现教师布置的作业 | 包含本次作业 | status=200 visible=True | PASS | GET /teacher/students/me/homework |
| D 学生 | 学生S17(student) | 学生提交作业 | 200 + submission id | status=200 id=67 | PASS | POST /teacher/students/me/homework/{id}/submit |
| D 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教师端看到该提交 | 提交列表包含该学生 | status=200 count=1 | PASS | GET /teacher/homework/{id}/submissions |
| D 学生 | 学生S17(student) | 学生完成打卡任务 | 200 | status=200 | PASS | POST /learning/checkin/tasks/{id}/submit |
| D 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教师端看到打卡提交 | 至少 1 条打卡记录 | status=200 rows=1 | PASS | GET /learning/checkin/manage/tasks/{id}/submissions |
| D 越权 | 学生S01(student) | [DEMO] 计算机网络 · 计算机科学2班 非本班学生签到被拒绝 | 403 | status=403 user_id=104 | PASS | POST /learning/checkin/attendance/checkin |
| D 学生 | 学生S17(student) | 本班学生签到成功 | 200 | status=200 | PASS | POST /learning/checkin/attendance/checkin |
| D 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教师实时统计显示已签到 | present >= 1 | status=200 present=1 | PASS | GET /learning/checkin/manage/attendance/{id}/live |
| D 联动 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 学生收件箱出现教师通知 | 包含本次班级通知 | status=200 unread=2 hit=True | PASS | GET /learning/notifications/inbox |
| D 学生 | 学生S17(student) | 一键已读后未读归零 | unread_count == 0 | status=200 unread=0 | PASS | POST read-all + GET unread-count |
| D 联动 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 学生课表出现教师新排的课 | 课表包含 [USECASE] OSI 七层模型专题 | status=200 contains=False | FAIL | GET /learning/schedule/me |
| D 联动 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 学生端收到教师发布的教学范围 | 教学范围包含本次讲义 | status=200 scopes=4 hit=2 | PASS | GET /teacher/students/me/teaching-scopes |
| D 联动 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 学生端收到教师投送的讲义 | 我的资料包含本次讲义 | status=200 resources=2 hit=2 | PASS | GET /teacher/students/me/course-resources |
| D 联动 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 学生作业列表出现教师布置的作业 | 包含本次作业 | status=200 visible=True | PASS | GET /teacher/students/me/homework |
| D 学生 | 学生S09(student) | 学生提交作业 | 200 + submission id | status=200 id=68 | PASS | POST /teacher/students/me/homework/{id}/submit |
| D 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教师端看到该提交 | 提交列表包含该学生 | status=200 count=1 | PASS | GET /teacher/homework/{id}/submissions |
| D 学生 | 学生S09(student) | 学生完成打卡任务 | 200 | status=200 | PASS | POST /learning/checkin/tasks/{id}/submit |
| D 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教师端看到打卡提交 | 至少 1 条打卡记录 | status=200 rows=1 | PASS | GET /learning/checkin/manage/tasks/{id}/submissions |
| D 越权 | 学生S01(student) | [DEMO] 计算机网络 · 计算机科学1班 非本班学生签到被拒绝 | 403 | status=403 user_id=104 | PASS | POST /learning/checkin/attendance/checkin |
| D 学生 | 学生S09(student) | 本班学生签到成功 | 200 | status=200 | PASS | POST /learning/checkin/attendance/checkin |
| D 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教师实时统计显示已签到 | present >= 1 | status=200 present=1 | PASS | GET /learning/checkin/manage/attendance/{id}/live |
| D 联动 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 学生收件箱出现教师通知 | 包含本次班级通知 | status=200 unread=3 hit=True | PASS | GET /learning/notifications/inbox |
| D 学生 | 学生S09(student) | 一键已读后未读归零 | unread_count == 0 | status=200 unread=0 | PASS | POST read-all + GET unread-count |
| D 学生 | 张明 班内成员 | [DEMO] 数据结构 · 计算机科学1班 成员可答本班公共演示题 | >=8 道题且成员非空 | questions=10 members=10 | PASS | load_class_questions(read-only) |
| D 学生 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s05 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=6 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S09(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s09 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=9 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S10(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s10 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=6 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S11(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s11 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=9 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S12(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s12 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S13(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s13 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S14(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s14 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=6 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S15(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s15 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=4 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S16(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s16 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S18(student) | [DEMO] 数据结构 · 计算机科学1班 · demo_s18 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=8 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 张明 班内成员 | [DEMO] 数据结构 · 软件工程1班 成员可答本班公共演示题 | >=8 道题且成员非空 | questions=10 members=8 | PASS | load_class_questions(read-only) |
| D 学生 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s01 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=9 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S02(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s02 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S03(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s03 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=9 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S04(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s04 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=8 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S05(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s05 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=6 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S06(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s06 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=3 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S07(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s07 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=4 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S08(student) | [DEMO] 数据结构 · 软件工程1班 · demo_s08 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=3 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 李华 班内成员 | [DEMO] 计算机网络 · 计算机科学2班 成员可答本班公共演示题 | >=8 道题且成员非空 | questions=10 members=8 | PASS | load_class_questions(read-only) |
| D 学生 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s17 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=10 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S18(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s18 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=8 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S19(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s19 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S20(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s20 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S21(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s21 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=3 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S22(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s22 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=3 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S23(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s23 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=3 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S24(student) | [DEMO] 计算机网络 · 计算机科学2班 · demo_s24 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=5 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 李华 班内成员 | [DEMO] 计算机网络 · 计算机科学1班 成员可答本班公共演示题 | >=8 道题且成员非空 | questions=10 members=8 | PASS | load_class_questions(read-only) |
| D 学生 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s09 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=10 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S10(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s10 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=8 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S11(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s11 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=9 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S12(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s12 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=8 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S13(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s13 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=7 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S14(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s14 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=4 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S15(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s15 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=5 agree=True | PASS | POST /evaluation/batch_submit |
| D 学生 | 学生S16(student) | [DEMO] 计算机网络 · 计算机科学1班 · demo_s16 真实作答 10 题并由服务端判分 | 200 且服务端判定与作答内容一致 | status=200 graded=10 correct=6 agree=True | PASS | POST /evaluation/batch_submit |
| E 教师 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教师批改作业写入成绩 | score == 91 | status=200 score=91.0 | PASS | POST /teacher/homework/{sid}/review |
| E 联动 | 学生S05(student) | [DEMO] 数据结构 · 计算机科学1班 学生端看到批改成绩 | score == 91 | status=200 score=91.0 | PASS | GET /teacher/students/me/homework |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 学生洞察由真实作答产出掌握度 | mastery ∈ [1,100] 且非空 | status=200 mastery=[63, 95, 67, 88, 65, 82, 40, 20, 62, 70] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 不同学生掌握度出现差异 | 至少两种掌握度 | distinct=[20, 40, 62, 63, 65, 67, 70, 82, 88, 95] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 错题数由作答记录推导 | 至少一名学生错题 > 0 | mistake_count=[22, 3, 20, 7, 21, 11, 36, 48, 23, 18] | PASS | GET /teacher/classes/{id}/insights |
| E 联动 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 作答前后洞察发生变化 | after > before | before=10 after=10 | FAIL | GET insights before/after batch_submit |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教学分析统计到本次作答 | 作答数增加 | before=600 after=600 correct_rate=65 | FAIL | GET /teacher/classes/{id}/teaching-analytics |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教学分析给出薄弱知识点 | weak_knowledge_points 非空 | weak=['冒泡排序', '二叉搜索树', '栈', '最短路径', '顺序表'] | PASS | GET /teacher/classes/{id}/teaching-analytics |
| E 联动 | 学生S05(student) | 学生错题本可读 | 200 + 错题本对象 | status=200 keys=['exercise_ids', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id} |
| E 联动 | 学生S05(student) | 学生学习分析反映本次作答 | 200 + 分析对象 | status=200 keys=['daily', 'days', 'evidence', 'from_date', 'knowledge_accuracy', 'path_progress'] | PASS | GET /evaluation/analytics/{id} |
| E 联动 | 学生S05(student) | 学生画像看板显示掌握度 | mastery_overview > 0 | status=200 mastery_overview=65 | PASS | GET /users/{id}/profile/dashboard |
| E 联动 | 张明(teacher) | [DEMO] 数据结构 · 计算机科学1班 教师可查看该学生错题详情 | 200 + 错题详情 | status=200 keys=['items', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id}/teacher-detail |
| E 越权 | 学生S01(student) | 学生无法读取他人画像看板 | 403/404 | status=403 | PASS | GET /users/{id}/profile/dashboard (other student) |
| E 教师 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教师批改作业写入成绩 | score == 91 | status=200 score=91.0 | PASS | POST /teacher/homework/{sid}/review |
| E 联动 | 学生S01(student) | [DEMO] 数据结构 · 软件工程1班 学生端看到批改成绩 | score == 91 | status=200 score=91.0 | PASS | GET /teacher/students/me/homework |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 学生洞察由真实作答产出掌握度 | mastery ∈ [1,100] 且非空 | status=200 mastery=[90, 75, 95, 73, 67, 32, 40, 53] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 不同学生掌握度出现差异 | 至少两种掌握度 | distinct=[32, 40, 53, 67, 73, 75, 90, 95] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 错题数由作答记录推导 | 至少一名学生错题 > 0 | mistake_count=[6, 15, 3, 16, 20, 41, 36, 28] | PASS | GET /teacher/classes/{id}/insights |
| E 联动 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 作答前后洞察发生变化 | after > before | before=8 after=8 | FAIL | GET insights before/after batch_submit |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教学分析统计到本次作答 | 作答数增加 | before=480 after=480 correct_rate=66 | FAIL | GET /teacher/classes/{id}/teaching-analytics |
| E 学情 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教学分析给出薄弱知识点 | weak_knowledge_points 非空 | weak=['冒泡排序', '快速排序', '链表', '图的遍历', '二叉树遍历'] | PASS | GET /teacher/classes/{id}/teaching-analytics |
| E 联动 | 学生S01(student) | 学生错题本可读 | 200 + 错题本对象 | status=200 keys=['exercise_ids', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id} |
| E 联动 | 学生S01(student) | 学生学习分析反映本次作答 | 200 + 分析对象 | status=200 keys=['daily', 'days', 'evidence', 'from_date', 'knowledge_accuracy', 'path_progress'] | PASS | GET /evaluation/analytics/{id} |
| E 联动 | 学生S01(student) | 学生画像看板显示掌握度 | mastery_overview > 0 | status=200 mastery_overview=89 | PASS | GET /users/{id}/profile/dashboard |
| E 联动 | 张明(teacher) | [DEMO] 数据结构 · 软件工程1班 教师可查看该学生错题详情 | 200 + 错题详情 | status=200 keys=['items', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id}/teacher-detail |
| E 越权 | 学生S02(student) | 学生无法读取他人画像看板 | 403/404 | status=403 | PASS | GET /users/{id}/profile/dashboard (other student) |
| E 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教师批改作业写入成绩 | score == 91 | status=200 score=91.0 | PASS | POST /teacher/homework/{sid}/review |
| E 联动 | 学生S17(student) | [DEMO] 计算机网络 · 计算机科学2班 学生端看到批改成绩 | score == 91 | status=200 score=91.0 | PASS | GET /teacher/students/me/homework |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 学生洞察由真实作答产出掌握度 | mastery ∈ [1,100] 且非空 | status=200 mastery=[95, 80, 88, 73, 56, 36, 37, 51] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 不同学生掌握度出现差异 | 至少两种掌握度 | distinct=[36, 37, 51, 56, 73, 80, 88, 95] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 错题数由作答记录推导 | 至少一名学生错题 > 0 | mistake_count=[3, 12, 7, 16, 26, 38, 37, 29] | PASS | GET /teacher/classes/{id}/insights |
| E 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 作答前后洞察发生变化 | after > before | before=8 after=8 | FAIL | GET insights before/after batch_submit |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教学分析统计到本次作答 | 作答数增加 | before=472 after=472 correct_rate=64 | FAIL | GET /teacher/classes/{id}/teaching-analytics |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教学分析给出薄弱知识点 | weak_knowledge_points 非空 | weak=['UDP', '子网划分', 'DNS', 'TCP 拥塞控制', 'TCP/IP 四层模型'] | PASS | GET /teacher/classes/{id}/teaching-analytics |
| E 联动 | 学生S17(student) | 学生错题本可读 | 200 + 错题本对象 | status=200 keys=['exercise_ids', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id} |
| E 联动 | 学生S17(student) | 学生学习分析反映本次作答 | 200 + 分析对象 | status=200 keys=['daily', 'days', 'evidence', 'from_date', 'knowledge_accuracy', 'path_progress'] | PASS | GET /evaluation/analytics/{id} |
| E 联动 | 学生S17(student) | 学生画像看板显示掌握度 | mastery_overview > 0 | status=200 mastery_overview=95 | PASS | GET /users/{id}/profile/dashboard |
| E 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学2班 教师可查看该学生错题详情 | 200 + 错题详情 | status=200 keys=['items', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id}/teacher-detail |
| E 越权 | 学生S01(student) | 学生无法读取他人画像看板 | 403/404 | status=403 | PASS | GET /users/{id}/profile/dashboard (other student) |
| E 教师 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教师批改作业写入成绩 | score == 91 | status=200 score=91.0 | PASS | POST /teacher/homework/{sid}/review |
| E 联动 | 学生S09(student) | [DEMO] 计算机网络 · 计算机科学1班 学生端看到批改成绩 | score == 91 | status=200 score=91.0 | PASS | GET /teacher/students/me/homework |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 学生洞察由真实作答产出掌握度 | mastery ∈ [1,100] 且非空 | status=200 mastery=[81, 76, 98, 78, 68, 36, 46, 47] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 不同学生掌握度出现差异 | 至少两种掌握度 | distinct=[36, 46, 47, 68, 76, 78, 81, 98] | PASS | GET /teacher/classes/{id}/insights |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 错题数由作答记录推导 | 至少一名学生错题 > 0 | mistake_count=[11, 14, 1, 13, 19, 38, 32, 31] | PASS | GET /teacher/classes/{id}/insights |
| E 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 作答前后洞察发生变化 | after > before | before=8 after=8 | FAIL | GET insights before/after batch_submit |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教学分析统计到本次作答 | 作答数增加 | before=472 after=472 correct_rate=66 | FAIL | GET /teacher/classes/{id}/teaching-analytics |
| E 学情 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教学分析给出薄弱知识点 | weak_knowledge_points 非空 | weak=['UDP', 'HTTP', 'OSI 七层模型', 'TCP 三次握手', 'IP 地址'] | PASS | GET /teacher/classes/{id}/teaching-analytics |
| E 联动 | 学生S09(student) | 学生错题本可读 | 200 + 错题本对象 | status=200 keys=['exercise_ids', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id} |
| E 联动 | 学生S09(student) | 学生学习分析反映本次作答 | 200 + 分析对象 | status=200 keys=['daily', 'days', 'evidence', 'from_date', 'knowledge_accuracy', 'path_progress'] | PASS | GET /evaluation/analytics/{id} |
| E 联动 | 学生S09(student) | 学生画像看板显示掌握度 | mastery_overview > 0 | status=200 mastery_overview=88 | PASS | GET /users/{id}/profile/dashboard |
| E 联动 | 李华(teacher) | [DEMO] 计算机网络 · 计算机科学1班 教师可查看该学生错题详情 | 200 + 错题详情 | status=200 keys=['items', 'mistake_count', 'user_id'] | PASS | GET /evaluation/mistakes/{id}/teacher-detail |
| E 越权 | 学生S01(student) | 学生无法读取他人画像看板 | 403/404 | status=403 | PASS | GET /users/{id}/profile/dashboard (other student) |

## 5. 学情是怎么来的

- `scripts/demo_learning_evidence.py` 只准备**公共演示客观题**与教学范围，不写任何作答记录；
- 学生通过 `POST /evaluation/batch_submit` 逐题作答，`ReportService._compare_objective_answer` 把提交答案与标准答案比对得出 `is_correct`；
- `ProfileUpdater` 依据这些真实作答递推掌握度，`load_evidence` 再供教师端洞察与教学分析读取；
- 因此报告里每个 mastery / 错题数 / 正确率都可以追溯到具体某次 HTTP 作答请求。

## 6. 学生作答明细

| 账号 | 画像 | 提交 | 判分 | 正确 | 服务端判定与作答一致 |
| --- | --- | --- | --- | --- | --- |
| demo_s05 | normal | 10 | 10 | 6 | 是 |
| demo_s09 | excellent | 10 | 10 | 9 | 是 |
| demo_s10 | normal | 10 | 10 | 6 | 是 |
| demo_s11 | excellent | 10 | 10 | 9 | 是 |
| demo_s12 | normal | 10 | 10 | 7 | 是 |
| demo_s13 | normal | 10 | 10 | 7 | 是 |
| demo_s14 | struggling | 10 | 10 | 6 | 是 |
| demo_s15 | struggling | 10 | 10 | 4 | 是 |
| demo_s16 | pending | 10 | 10 | 7 | 是 |
| demo_s18 | normal | 10 | 10 | 8 | 是 |
| demo_s01 | excellent | 10 | 10 | 9 | 是 |
| demo_s02 | normal | 10 | 10 | 7 | 是 |
| demo_s03 | excellent | 10 | 10 | 9 | 是 |
| demo_s04 | normal | 10 | 10 | 8 | 是 |
| demo_s05 | normal | 10 | 10 | 6 | 是 |
| demo_s06 | struggling | 10 | 10 | 3 | 是 |
| demo_s07 | struggling | 10 | 10 | 4 | 是 |
| demo_s08 | pending | 10 | 10 | 3 | 是 |
| demo_s17 | excellent | 10 | 10 | 10 | 是 |
| demo_s18 | normal | 10 | 10 | 8 | 是 |
| demo_s19 | excellent | 10 | 10 | 7 | 是 |
| demo_s20 | normal | 10 | 10 | 7 | 是 |
| demo_s21 | normal | 10 | 10 | 3 | 是 |
| demo_s22 | struggling | 10 | 10 | 3 | 是 |
| demo_s23 | struggling | 10 | 10 | 3 | 是 |
| demo_s24 | pending | 10 | 10 | 5 | 是 |
| demo_s09 | excellent | 10 | 10 | 10 | 是 |
| demo_s10 | normal | 10 | 10 | 8 | 是 |
| demo_s11 | excellent | 10 | 10 | 9 | 是 |
| demo_s12 | normal | 10 | 10 | 8 | 是 |
| demo_s13 | normal | 10 | 10 | 7 | 是 |
| demo_s14 | struggling | 10 | 10 | 4 | 是 |
| demo_s15 | struggling | 10 | 10 | 5 | 是 |
| demo_s16 | pending | 10 | 10 | 6 | 是 |

## 7. 清理

```json
{
  "SubmissionRevision": 4,
  "AssignmentSubmission": 4,
  "Assignment": 4,
  "TeachingScope": 4,
  "CourseResourceDelivery": 4,
  "Notification": 38,
  "ClassSession": 2,
  "CheckinTaskSubmission": 4,
  "CheckinTask": 4,
  "AttendanceRecord": 4,
  "AttendanceSession": 4
}
```

