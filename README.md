# CSC4801 Recruiting and Candidate Matching

本地工作仓库，建立于 2026-11-15。当前处于需求与实施准备阶段，应用尚未实现。

基于课程官方 [starter](https://github.com/sra-research/CSC4801_TeamA)，基线提交为 `2f897f9a236879cc778a204d3584e99dc671648d`。该来源不代表本组仓库或官方评分。官方远程名为 `course-template`，本组远程尚未配置。

## Project Overview

实现本地可运行的招聘与候选人匹配平台。范围与验收以 [官方需求](docs/course-contract/REQUIREMENTS.md) 为准。

## Team Members

待核实正式分组和成员信息；不虚构成员或贡献。

## Architecture Summary

初步计划：Python Django、服务端网页模板、PostgreSQL。具体设计在实现前补入 SPEC.md；此处不代表已经实现。

## Quick Start

[INSTALL.md](INSTALL.md) 目前仍为官方占位模板，尚无可用启动流程。

## Demo Accounts

尚未生成；实施时只使用虚构本地演示账号。

## Running Unit Tests

尚无有效验收命令。`tests/unit/` 为官方 `pass` 示例，不能作为行为验证或通过依据。

## Requirement–Test Mapping

下表完整列出官方需求 ID。实现后逐项补充真实文件路径、具名单元测试或相应非功能证据，并更新状态。当前未运行或验证应用。

| Requirement ID | 官方条目 | Implementation file(s) | Unit test(s) / verification evidence | 状态 |
|---|---|---|---|---|
| FP-ARCH-1 | Full-stack boundary | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-AUTH-1 | Accounts | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-AUTH-2 | Credential storage | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-AUTH-3 | Server-side authorization | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-CAN-1 | Candidate profile and resume | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-CAN-2 | Recommendations | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-CAN-3 | Applications | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-EMP-1 | Company profile | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-EMP-2 | Job postings | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-EMP-3 | Applicant management | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-MATCH-1 | Score definition | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-MATCH-2 | Optional AI enhancement | N/A：首版不实现 | N/A：首版不实现 | N/A：首版不实现；若加入需补实现和测试 |
| FP-SCHED-1 | Availability | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SCHED-2 | Booking eligibility | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SCHED-3 | Atomic concurrency | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SEC-1 | Object access | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SEC-2 | SQL injection | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SEC-3 | Cross-site scripting | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SEC-4 | Secrets and test isolation | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-PROC-1 | Living specification | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-DOC-1 | Installation | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-DOC-2 | Repository README | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-DOC-3 | Deterministic demo data | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-TEST-1 | Automated verification | 待实现 | 待提供 | 未实现 / 未验证 |
| FP-SUB-1 | Submission protocol | 待实现 | 待提供 | 未实现 / 未验证 |

## Document Index

- [高分策略与实施计划](docs/高分策略与实施计划.md)：评分推演、实施顺序、验收、互审与展示计划。
- [官方合同](docs/course-contract/README.md)：需求、互审及 Docker 原文。
- [SPEC.md](SPEC.md)：当前占位，后续记录实际架构和行为。
- [INSTALL.md](INSTALL.md)：当前占位，后续提供可重现命令。

## Known Limitations

产品尚未实现，模板测试未替换，Dockerfile 未验证。尚未创建或连接本组 GitHub 仓库，未提交作业、发布系统或向其他组发送报告。首版不实现可选 AI。
