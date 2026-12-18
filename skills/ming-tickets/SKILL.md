---
name: ming-tickets
description: 在明确任务编排请求或完整交付授权下，将规格和前置验证问题拆为 Patch 任务，维护引用、依赖、执行衔接及结果。
---

# Ming Tickets

先执行[公共边界](../ming-spec/references/shared-boundaries.md)，再按下列步骤处理任务。完整相关规则按步骤展开。

## Identify the Work

1. 按[任务调用](references/task-workflow.md#task-scope)确定本次操作，说明目标 tasks.md 和预期产物。
2. 沿目标导航读取同一主责 Patch 的 SPEC、已有 tasks、证据及实际工作区基线；按[经验查找](../ming-runbook/SKILL.md#find-relevant-experience)核对本次约束。位置按 [Canonical Home](../ming-spec/references/spec-home.md#canonical-home)核对。
3. 从规格修订接续时，先按[修订范围](../ming-spec/references/patch-workflow.md#revision-scope)确定任务写入范围。

接手已有任务时，可按[公共授权](../ming-spec/references/shared-boundaries.md#authorization)从项目根用 [`index context --root . --patch DIR --task ID --json`](../../USAGE.md#read-task-context-and-trace-impact) 定位，`DIR` 取项目相对路径，只读时加 `--read-only`。按 `references` 和 `blockers` 回读规格及前置成果，另查任务正文能先做什么、还要等什么。无索引或有缺口时直接沿清单核对原件。状态和查询结果不能代替接手条件、执行授权或[声明检查](references/task-checks.md)。

## Bind the Specification

1. 读取 SPEC 的完整相关规则、场景、AC、范围和设计决定。
2. 按[任务引用](references/task-workflow.md#bind-references)填写原任务并绑定真实来源。
3. 新任务使用[任务模板](assets/tasks.md)；格式、旧文件兼容及调用方式读取 [Run Task Checks](references/task-checks.md)。
4. 核对每项来源的唯一性和含义；将无法绑定的具体问题交回 [Ming Spec](../ming-spec/SKILL.md)。

完成时，每项任务可找到规格依据，未就绪项有明确原因。

## Decompose and Check Dependencies

1. 按[拆分与局部验证](references/task-workflow.md#decompose-and-verify-locally)组织可独立验收的纵向交付。
2. 有待决问题时先按[解法分流](../ming-spec/references/patch-workflow.md#resolve-open-questions)。按[前置验证](references/task-workflow.md#prerequisite-verification)区分可验证的工作与待人决定的事项。只获准编排时，写清解除条件后停在交接。获准执行验证后，按判据验证并在授权范围内回写同一 SPEC。
3. 大范围机械修改时，读取 [Wide Refactoring](references/wide-refactoring.md)选择原子修改或分批迁移。
4. 从后项所需输入判断哪些工作能先做。只等部分成果、决定或条件时，在正文注明提供方和解除条件。仅须整项完成时才写 `blocked_by`。迁移时逐项对照原依赖，保留未触发分支。

## Hand Off and Reconcile Results

1. **写交接前先查谁在等本项**，单项改写也要查。按[任务衔接](references/task-workflow.md#hand-off-and-record)在项目各模块的任务声明和正文反查本项 ID，读回接收方的条件。
2. **只补接班需要的差异**。沿用原文，通常一小段写清可先做什么、等谁交什么、怎么验。共用步骤引用原条款。有直接下游时，末句合写接收任务 ID 和各自所用证据，跨 Patch 带位置。写入时放在本项正文，只读时在答复中交接。
3. **压缩后读回每个放行和恢复条件**。谁核对哪份记录，得到什么结果才可继续哪一步？分工不明就标待核。按处置合并同类情形，保留全部触发条件、停止范围和授权限制。再逐一核对下游所需证据。
4. 生成、修订或回写状态后运行 [Run Task Checks](references/task-checks.md)，读完诊断再交接。按[完成记录](references/task-workflow.md#hand-off-and-record)保留方法、命令、结果与未决项。改稿回执只报位置、检查证据、未同步项与阻塞，免复述正文。
5. 规格、输入或实现基线变化时，按[任务重核](references/task-workflow.md#reconcile-results)复核相关任务与下游。业务或设计新决定交回同一 SPEC，验收后的规格吸收接续 [Ming Archive](../ming-archive/SKILL.md)。

完成时，接手者能定位规则、范围和当前可做事项；实际交付状态由原任务的验证与审查依据支持。
