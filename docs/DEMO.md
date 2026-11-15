# Pairwise 演示与代码导读

本文件用于练习，不证明成员已掌握代码或取得官方得分。先按 INSTALL.md 启动应用，再运行 `python manage.py seed_demo --reset`；容器内为 `docker exec <container> python manage.py seed_demo --reset`。该命令删除配置数据库全部数据，仅用于可丢弃本地演示数据库。需要固定未来日期时加 `--base-date YYYY-MM-DD`；默认七天后09:00上海时间。

虚构本地账号：候选人 alice/bob/robin，雇主 north/south；统一密码 `Pairwise-demo-2026!`。不是个人账号或生产凭证。

## 演示顺序

1. Alice 登录，Dashboard 查看 Data Engineer 得100；Open Application 空要求得100。打开职位描述及Profile，说明技能参与匹配，原始简历不参与且仅本人可读。
2. Applications 打开 Data Engineer，状态Interviewing，可选未来面试时段。暂不预约。
3. 退出后用Bob登录，同一职位得50；Robin得0。这与空要求岗位一起覆盖四个官方算例。
4. North登录打开Data Engineer，查看按分数排序的申请人、技能、状态；无原始简历。把Bob改为Pending，说明不能预约，再改回Interviewing。
5. Interview availability创建未来且恰好30分钟时段，解释Asia/Shanghai UTC+8。无需外部日历。
6. Alice登录，预约第一个时段。Alice与North都可看到预约；Bob可选列表不再显示已占用时段。
7. North将Alice改为Accepted，预约仍保留，时段仍占用且不能删除。
8. 删除已有申请的Data Engineer得到409且数据保留。另建无申请/时段的临时岗位，可删除成功。

重演前显式reset；不要在别人正使用的演示数据库中重置。只针对实际待交的同一版本展示。

## 权限与并发证据

在自己的本地实例中，Alice打开Bob `/profile/<id>/` 应403；North也不能读取候选人原始简历。South访问North岗位编辑或申请人入口应403。合规角色访问不存在对象为404，未登录受保护HTML转登录。

真实并发用PostgreSQL同步测试，两个独立连接在屏障后竞争同slot，检查仅一个Booking，失败方409 `Slot already booked`。两个页面顺序点击只证明占用规则，不能证明并发。以最终README和验证记录中的实际命令及结果为准；没有PG运行记录不得宣称实测通过。

## 代码导读

| 文件 | 必须能解释的问题 |
|---|---|
| recruit/models.py 和migration | Application为何复合唯一？Booking为何双OneToOne？PROTECT保护什么？ |
| recruit/matching.py | 如何去重/去空白/小写化？空要求为何100？向下取整如何实现？ |
| recruit/services.py | 谁能做什么？行锁/事务/唯一约束分别防什么？拒绝时是否有部分写入？ |
| recruit/views.py | HTML/API如何共用规则？为何serializer不含简历/密码？ |
| recruit/forms.py 和templates | CSRF、自动转义、datetime-local上海时间如何工作？ |
| config/settings.py | SQLite和PG差别？签名密钥存哪里，为什么不能提交？ |
| seed_demo.py | 哪些是虚构数据？reset删除什么？如何重现匹配和竞争时段？ |

## 每位成员的小修改练习

每人选一个练习，先说影响范围，再执行相关和完整测试。练习不必进入正式提交；冻结后不合入新功能。

- 修改界面说明，检查窄屏和输入转义，不改变业务规则。
- 增加三项要求命中一项得33的匹配测试，解释向下取整。
- 增加其他雇主修改申请状态被拒绝且数据库不变的权限测试。
- 增加虚构seed岗位，确认四个必备例和同slot两候选人仍完整。

如实说明AI协助和每个人实际学习/验证工作，不虚构成员贡献。自动测试、成员理解与教师评分分别记录。
