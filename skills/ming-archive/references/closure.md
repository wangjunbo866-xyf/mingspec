# Closure Guide

授权、验证及结果报告执行[共享边界](../../ming-spec/references/shared-boundaries.md)。收尾只维护规格、地图和必要知识；实现/验证缺口交执行者，规格决定交 Ming Spec，任务引用、依赖及状态问题交 Ming Tickets。

## Evidence and Scope

先按[分档](../../ming-spec/references/patch-workflow.md#choose-the-change-tier)处理；小修原位修正受影响内容和必要来源，在原任务或答复报告检查后结束。标准/完整档从用户请求或已有完整交付授权定位同一 Patch、候选版本、主规格、tasks、验收/独立审查证据和并行变化。查询保持零写入，只报告可吸收项及缺口；仅改候选时保持该写入范围。首次补档、候选修订和旧布局迁移接续 Ming Spec 对应流程。

含 tasks.md 的 Patch 在准备吸收或查询时先按 [Run Task Checks](../../ming-tickets/references/task-checks.md)检查；无 tasks 记不适用并保持文件集合。旧格式、失败或未运行按该指引处理，退出 0 后继续核对实际验收证据。

按[验收核对](../../ming-spec/references/shared-boundaries.md#check-acceptance)逐条检查本次候选、依赖、实际结果及已有审查的覆盖范围。无 tasks 时直接从规则和验收记录核对。以完整已交付规则为吸收单位，保留全部条件、例外、边界和场景；全部适用场景有据才吸收整条规则。区分部分吸收和整个 Patch 收尾，列出可独立吸收项与仍留候选项。

依据缺失、过时、失败或并行重叠冲突时，报告受影响条款、证据及阻塞范围，按职责交回，独立且依据充分项可按授权继续。补实现、生成任务或调整 AC 须有相应授权，并行决定保持原样；独立评审由未参与修改者承担。

## Consolidate by Rule

1. 按上节确认范围、授权和证据。独立审查未完成时，以下步骤只准备完整拟吸收候选并保持待验；通过[最终审查](#finish-the-delivery)后才确认吸收。首次交付可建立主规格，已有则增量更新；旧布局先迁移。正文按 [Main Specification](../../ming-spec/references/spec-home.md#independently-readable-main-specifications)，篇幅按 [Small-Step Maintenance](../../ming-spec/references/spec-home.md#small-step-maintenance)。
2. 写前重读最新主规格、目标清单和相关并行 Patch，对比实际基线，未解冲突只暂停相关写入。
3. 按锚点写回完整规则，保留稳定 ID、未变条件和来源；删除项留必要退役入口/替代关系，旧 ID 保持原身份。删除或纯改名验收走 [Verify Removed or Renamed Behavior](../../ming-spec/references/spec-anchors.md#verify-removed-or-renamed-behavior)。
4. 逐目标核对正文、地址唯一与可达、基线变化、未变约束、实际吸收版本及来源；规则末尾或 Sources 可定位来源 Patch，Patch 反记实际地址/版本，地图对齐。锚点用于定位，规则语义由执行者逐项核对。
5. 材料已一致且无需修改时保持零写入及历史来源；其余写入完成后按 Small-Step Maintenance 复核本次主规格及候选的最终行数，再交 Finish the Delivery。

## Content Disposition

在原 Patch 第五章或既有收尾记录交代每项有效条款与独立结论的去向，无需逐句登记背景：已吸收的实际地址/版本、仍在 Patch 的候选位置、历史依据，或不采纳的决定与理由。核对当前规格、候选和证据引用一致，全部拟交付项核对完成后才标整个 Patch absorbed。

主规格及其明确公共引用表达完整当前规则。其他有效内容须在既有位置可取回并保留引用，原始证据留原任务，收尾复用原位置和阶段。保留未完成项、覆盖缺口和历史，删除/移动 Patch 仍须对应授权。

连续多轮维护时，每轮结束都与轮初副本比较，逐项阅读入口、各层地图和主规格的完整差异。应更新的条目夹入批次经过或编辑回执，当轮即判失败，后轮删去也不能抵消。入口、模块首页及主规格只表达当前需要的事实、条件和必要依据。删除或归并旧段前核对唯一决定的出处与适用范围，沿最终引用回查原部署范围和原任务中的复测命令、环境及结果；同一链接仍能打开不足以证明原记录仍在。

## Finish the Delivery

有真实可复用经验或已确认过程决定时，交 [Ming Runbook](../../ming-runbook/SKILL.md#maintain-knowledge)按知识写法维护；无新结论沿用已有记录。

对主规格、Patch、地图及必要知识的全部拟交付写入执行公共验证与[合并独立检查](../../ming-spec/references/spec-home.md#independent-reading-check)；候选先审后写时核对字节，复用与补审沿该规则。实际吸收、内容去向、检查/复核状态、未验证项及使用负担留原 Patch。调用结果仅说明实际覆盖，长期收益和自动接续待实际验证；归档目录及其他交付操作分别按公共授权和实际状态报告。
