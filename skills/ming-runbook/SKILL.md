---
name: ming-runbook
description: 对话出现初始化意图、可复用踩坑结论、已确认选型或约定时维护过程知识；编辑 AGENTS 时维护入口与行数。
---

# Ming Runbook

先执行[公共边界](../ming-spec/references/shared-boundaries.md)，再按真实意图选择操作。主动选择限于宿主已加载后的当前会话；其他宿主及安装状态按实际验证说明。

## Detect the Work

- 真实初始化或接入意图：执行 [onboarding](../../onboarding.md)。首次接入时查项目是否已有[属性测试约定的决定](../../onboarding.md#property-test-choice)。尚未决定且未询问过时，主动问一次。
- 可复用踩坑结论或已确认过程决定：主任务验证明确后进入 Maintain Knowledge。
- AGENTS 实际编辑：编辑前后执行 Guard the Entry。

仅有关键词、他人案例、未决定讨论或无新知识的例行结果时仅答复，文件保持原样。只读或不保存时仅答复结果与缺口，禁止运行会写文件的 init。

## Locate and Read

沿目标入口找到已有知识、正文及本次来源。旧规格布局接续[迁移步骤](../ming-spec/references/spec-home.md#migrate-an-existing-project)；仅补知识时只维护对应文件。业务归属和能力生命周期交 Ming Spec，验收后规格/地图收尾交 Ming Archive。已有准确入口原位维护，保持唯一索引和规则正文，免运行通用 init。

## Maintain Knowledge

1. 项目工程约定按 [Guard the Entry](#guard-the-entry) 确定正文位置。其他过程知识在目标 `mingspec/runbook/` 按[知识分类与写法](references/knowledge-types.md)维护同主题，按实际内容创建大写 Markdown。业务规则/验收回 SPEC，单次日志留原任务。
2. 首次维护确保 `mingspec/runbook/PITFALLS.md` 可达，在 AGENTS 保留“改代码前必读 PITFALLS”的链接。优先复用已有正文，无经验可仅含英文标题；知识索引只链接实际文件，覆盖情况以正文为据。

## Guard the Entry

AGENTS 编辑前后按物理行计数，用户更严格上限优先。达到 100 行时提醒接近 115 行并在授权内迁出详情；达到 115 行及以上先收敛再报告完成。只读时仅报告行数与需处理内容。

按[四块职责](../../onboarding.md#four-sections)对照这次实际变化，只改现有条目中已变化的字段。例：原行仅展示部署时，更新部署范围和部署依据，吸收状态仍由模块首页承载。逐句检查有差异的行及页首，移除夹入的操作经过，保留唯一决定、条件与可取回的依据。即使全文低于提醒行数，也要执行这项核对。

项目已确认采用的工程约定，如果一句话能写全适用条件、要求和例外，且没有其他权威正文，直接写入 AGENTS.md 的 Key Conventions。已有正文或需要展开细则时，在入口按适用动作链接完整正文。需要展开的新约定优先写入已有的适当文档。USAGE 按适用动作链接具体规则。本产品公开方法的正文在随包 Skill/references 中。

核对每条约定的来源、完整性和已有链接。保留 Repository Map、Quick Commands、Key Conventions、Current Status 四块、应用/命令/描述三列命令表及必要项目事实。既有准确结构按 onboarding 的原位维护例外处理。

## Finish the Turn

核对来源、实际写入、未读与冲突、本地链接/锚点、语言和行数，按公共边界做适用验证与独立审查。结果留原任务，分别报告骨架状态、实际所学及未验证项。
