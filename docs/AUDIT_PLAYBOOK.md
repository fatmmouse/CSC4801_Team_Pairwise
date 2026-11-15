# 互审与修复执行手册

正式互审尚未开始，本文件是可执行准备，不包含已发现他组漏洞或已获得积分的主张。原始规则以 [PEER_REVIEW.md](course-contract/PEER_REVIEW.md) 为准。

## 开始前

核实目标分配、正式窗口和报告/修复截止；匿名确认本组仓库可读；导入 `.github/labels.yml`，检查 Issue Form 启用。不得用网页模板行数推断实际队伍数或分配。

取目标最新 main，记录 `git rev-parse HEAD`，按其 INSTALL 在自己的本地 Docker 环境构建、启动、seed、测试。每次准备报告或复测前更新目标 main；不得修改对方源码来让构建成功。构建失败就记录环境问题的原始命令和结果。

## 检查优先级

| 顺序 | 检查 | 形成发现的证据 |
|---|---|---|
| 1 | 环境与交付是否真实可重建 | clean checkout、SHA、Docker版本、原始命令和错误 |
| 2 | 候选人/雇主/owner 的交叉权限与原始简历隐私 | 两个虚构本地账号，修改对象ID，预期/实际状态及响应 |
| 3 | 重复申请、岗位删除依赖、状态修改与预约保留 | 最小操作序列、失败前后记录或计数 |
| 4 | 五项预约条件和数据库原子性 | 两个合格候选人同步竞争；串行请求不证明并发 |
| 5 | 分数规范化、floor、空要求、双方同分排序 | 官方算例及能区分正确/错误排序的小fixture |
| 6 | SQLi、XSS、秘密处理与测试隔离 | 可达路径和无害本地复现；扫描器提示本身不算发现 |

每项候选问题都对照一个明确 MUST、精确 SPEC 或实际用户承诺。判断根因、可达性、重复和证据质量需要阅读与推理，不能靠关键词或扫描等级自动决定。

## 本地报告草稿必填字段

```text
Title: [type] 单一根因的可观察结果
Target repository:
Observed latest-main 40-character SHA:
Observed time / audit window:
OS / Docker versions:
Requirement ID or exact SPEC section:
Setup/reset/seed commands:
Smallest input, request or synchronized test:
Expected result:
Actual result and redacted evidence:
Root cause and reachable code path:
Existing open/closed issues checked; why independent:
Safety scope: own local checkout/container and provided fictional fixtures
```

报告前查 open 和 closed issues；同一根因多个症状只报一次。用官方 Issue Form，标签为 `audit:report`、`status:needs-triage` 及恰好一种 type。报告者不能自行标 confirmed/fixed。按用户授权向指定目标发送，不自动发送本地草稿。

## 收到报告后的修复流程

1. 在报告 SHA 复现，核实当前 main 是否仍存在，给出一次简明证据回复。
2. 确认范围/安全/独立性；重复链接原 issue，争议交 TA/教师裁定。
3. 给真实问题补失败回归测试；修复后跑相关测试和完整套件。
4. 正常审查的 PR 链接 issue，写清根因、修复和验证，合入 main。
5. 留下固定修复 commit URL、回归证据和按时完成记录；窗口与最终状态以教师判定为准。

不故意留漏洞，不串通或拆分刷分，不虚构修复效果。冻结后只合入 bug fixes 和文档更正。不得检查对方线上部署、第三方账号或扫描本地 checkout 外的资源。
