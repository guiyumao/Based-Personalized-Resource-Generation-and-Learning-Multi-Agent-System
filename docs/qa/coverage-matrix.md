# 智学功能覆盖矩阵

来源：当前导航、功能文档、实际 API 测试。QA 编号是本次测试编号，不是正式需求编号。

|编号|角色|功能|页面|源码|业务验证|
|---|---|---|---|---|---|
|QA-001|student|学习概览|/student/dashboard|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-002|student|学习路径|/student/learning-path|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-003|student|学习工作区|/student/workspace|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-004|student|课件中心|/student/courseware|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-005|student|我的课堂|/student/classroom|web-app/src/config/navigation.ts|core: join/task/plan; PARTIAL|
|QA-006|student|课堂广场|/student/classroom-plaza|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-007|student|我的课程表|/student/timetable|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-008|student|学习打卡|/student/checkin|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-009|student|练习测评|/student/exercise|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-010|student|错题本|/student/mistakes|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-011|student|收藏本|/student/favorites|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-012|student|笔记与闪卡|/student/study-tools|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-013|student|知识图谱|/student/knowledge-graph|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-014|student|学习报告|/student/report|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-015|student|学习分析|/student/analytics|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-016|student|学习画像|/student/profile|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-017|student|成绩单分析|/student/transcripts|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-018|student|智能问答|/student/qa|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-019|student|学习资源|/student/resources|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-020|teacher|教师总览|/teacher/overview|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-021|teacher|班级管理|/teacher/classes|web-app/src/config/navigation.ts|core: create/join/reload; PARTIAL|
|QA-022|teacher|课程知识库|/teacher/knowledge-base|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-023|teacher|学习范围|/teacher/scopes|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-024|teacher|学生洞察|/teacher/students|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-025|teacher|教学分析|/teacher/analytics|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-026|teacher|成绩单分析|/teacher/transcripts|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-027|teacher|作业管理|/teacher/homework|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-028|teacher|打卡与签到|/teacher/checkin|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-029|teacher|课程安排|/teacher/schedule|web-app/src/config/navigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-030|admin|消息发布|/admin/notifications|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-031|admin|数据看板|/admin|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-032|admin|用户管理|/admin/users|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-033|admin|学科管理|/admin/subjects|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-034|admin|学科规划与知识点|/admin/knowledge/construction|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-035|admin|知识库管理|/admin/knowledge|web-app/src/config/adminNavigation.ts|core: review/publish/search API; PARTIAL|
|QA-036|admin|审核与发布|/admin/knowledge/review|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-037|admin|自动维护配置|/admin/knowledge/maintenance|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-038|admin|学习资源管理|/admin/resources|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-039|admin|AI 用量与任务监控|/admin/tasks|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-040|admin|提示词与图文配置|/admin/prompts|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-041|admin|打卡与签到审计|/admin/checkin|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-042|admin|操作日志|/admin/logs|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|
|QA-043|admin|系统配置|/admin/settings|web-app/src/config/adminNavigation.ts|导航巡检 PASS；业务 UNVERIFIED|

非功能矩阵：越权/重复用户/非法角色已覆盖；过期身份、并发、网络失败、分页统计与性能阈值 UNVERIFIED。AI 语义关联评估 UNVERIFIED；默认无真实 AI 调用。
