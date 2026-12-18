---
name: ming-archive
description: 查询指定 Patch 能否收尾，或获准后部分吸收、完整收尾。核对实现、验收和独立审查，将已交付规则写回主规格并同步导航。
---

# Ming Archive

先执行[公共边界](../ming-spec/references/shared-boundaries.md)，再按下列步骤处理同一 Patch。

## Locate the Handoff

先核对[变更档位](../ming-spec/references/patch-workflow.md#choose-the-change-tier)。符合小修时直接接续 [Make a Small Fix](../ming-spec/SKILL.md#make-a-small-fix)并结束；以下用于标准/完整档。

按[收尾交接](references/closure.md#evidence-and-scope)定位目标、候选版本、主规格、tasks、验收/审查依据及相关并行变化。位置和模块版本按 [Canonical Home](../ming-spec/references/spec-home.md#canonical-home)核对；候选修订、既有行为补档和迁移接续 [Ming Spec](../ming-spec/SKILL.md)对应分支。

## Choose the Scope

按[收尾范围](references/closure.md#evidence-and-scope)核对主规格已吸收的条款和项目约定的验收单位，再判断剩余规则能否独立吸收。保留每条规则的完整条件及其适用场景。

## Check the Evidence

1. 含 tasks.md 时先执行 [Run Task Checks](../ming-tickets/references/task-checks.md)；无任务时记录不适用。
   - 按[公共授权](../ming-spec/references/shared-boundaries.md#authorization)可从项目根用 [`index context --root . --patch DIR --ac ID --json`](../../USAGE.md#read-task-context-and-trace-impact) 定位证据，`DIR` 取项目相对路径。查已有任务改用 `--task ID`。只读查询加 `--read-only`。
   - 沿 `evidence`、`closure` 核对原件和现行版本，索引不可用或有缺口时直接回查原记录。
2. [从规则核对实际交付](references/closure.md#compare-rules-and-delivery)，反查差异与最初影响判断。按[收尾交接](references/closure.md#evidence-and-scope)判定可吸收范围；待审材料按 [Consolidate by Rule](references/closure.md#consolidate-by-rule)准备，通过审查后才确认吸收。
3. 将实现/验证缺口交执行者，业务决定交 Ming Spec，任务引用/依赖/结果问题交 [Ming Tickets](../ming-tickets/SKILL.md)。
4. 查询先答能否整体收尾。尚待评审时，明确现有成果能否交给谁评审、依据或缺口。再按主规格位置和版本分清**已吸收、本次新增可吸收、仍留候选**，没有新增可收项就明说。涉及部署时，按环境对照最新变更记录与候选，写明实际在用的版本及叠加项。把当时验过的组合、临时切换和待做的回退分开，现状缺证处标未知。逐项给证据和补证人，区分可送审与审查已通过。只读查询到此结束。

## Consolidate and Reconcile

1. 读取[主规格阅读结构](../ming-spec/references/spec-home.md#independently-readable-main-specifications)，按[主规格模板](../ming-spec/assets/main-spec.md)维护本次正文。
2. 按 [Small-Step Maintenance](../ming-spec/references/spec-home.md#small-step-maintenance)统计拟写入完整正文，写后复核本次主规格及候选的最终行数。
3. 执行 [Consolidate and Check](../ming-spec/references/spec-anchors.md#consolidate-and-check)逐规则写回；涉及删除或纯改名时执行[旧行为验证](../ming-spec/references/spec-anchors.md#verify-removed-or-renamed-behavior)。
4. 执行 [Close the Change](../ming-spec/references/business-map.md#close-the-change)核对各层已展示的字段，只更新发生变化的版本、候选状态、覆盖范围和引用。分别核实部署、验收与规格吸收的依据。
5. 有可复用知识或已确认过程决定时接续 [Ming Runbook](../ming-runbook/SKILL.md)。

## Review the Final Difference

1. 执行 [EARS Completion Check](../ming-spec/references/spec-anchors.md#ears-completion-check)与目标适用检查。
2. 按 [Finish the Delivery](references/closure.md#finish-the-delivery)核对全部写入并完成合并独立检查；复用或补审按其覆盖条件处理。
3. 将实际吸收地址/版本、检查与独立复核结果、未验证项留原 Patch 第五章或既有记录；按实际范围报告完成状态。
