---
name: ming-spec
description: 按小修、标准或完整流程维护 SPEC、核对 Patch 一致性、分析影响和验收条件。处理需求归属、跨仓规格引用、既有行为补档和规格迁移。
---

# Ming Spec

常规查询、小修、起草候选与修订 Patch **直接按本页执行，无需先读 `references/`**。已启用 Ming Index 且允许维护缓存时，普通检索按需刷新该项目的缓存。明确只读、零写入、不保存或项目禁止写入时用 `--read-only`。仅命中下述分支时按需展开对应章节。修改目标业务规则前，须完整读取受影响规则的条件、例外、场景及共享约束。

## Identify the Request

定位现行规则时，可从目标项目根运行 `python3 -B "$MINGSPEC_ROOT/scripts/mingspec" index search --root . --scope current --json "关键词"`，其中 `MINGSPEC_ROOT` 取本 Skill 所在的完整产品根，无法定位时直接沿地图读原文。查原 ID 时用 `--id ID` 替换关键词。按用户范围和地图已知身份加 `--domain 域ID` 或 `--module 完整模块ID`。普通查询无需重复启用。不得自行启用或更换目录。

按 `path`、`line` 和 `anchor` 沿地图核对原文。即使有命中，也要逐份回读 `review_paths`，按原关键词或 ID 查旧条款、条件和例外。普通章节锚点不能证明存在同名规则。位置移动、身份不符或带 `--snapshot` 续查报 `SNAPSHOT_CHANGED` 时丢弃旧位置，重新定位。

**查变更影响时**，若允许核对全部登记主规格、Patch、清单及所引材料，可在改动前按原 ID 用 [`index context`](../../USAGE.md#read-task-context-and-trace-impact)。从项目根运行 `python3 -B "$MINGSPEC_ROOT/scripts/mingspec" index context --root . --patch DIR --ac ID --impact --json`，只读时加 `--read-only`。查候选规则改用 `--patch DIR --rule ID`，查现行规则用 `--spec FILE --rule ID`，路径相对项目根。

按 `direct` 查任务声明，沿 `impact.edges` 回读下游的前置与正文。逐项核实 `gaps` 和 `review_paths`，节选截断从 `next` 行列续读。无索引时从各清单的 `rules`、`acs` 反查，再按清单路径和任务 ID 查 `blocked_by`。正文提及、文件表和旧收尾记录只供复核。另查实际调用方、配置和测试，不能据空结果排除影响。

普通查询遇到未启用项目、命令缺失、版本不支持或检索失败时，沿既有入口直接查原文，说明缺口。未核实前不能据零命中断言规则不存在。确无匹配时按原流程继续，必读原件缺失只暂停依赖它的判断。

维护使用 Ming Index 的地图时，沿用已有稳定 ID。在同一登记项写明 ID、子目录首页链接和职责。表格按[登记示例](../../USAGE.md#search-project-documents)将 ID 和链接分列。修改后用 `--read-only` 核对三个业务范围。

**分析兼容性或默认行为时**，从触发差异的判断出发，沿调用链找使用方，再检索相同条件、配置键或转换逻辑。逐处给出路径与作用。若有同步步骤，核实权威源、已入库副本和构建时生成的目标，不能只报脚本名。

对照显式选择、缺省与旧数据的分支。给出一个复现输入和一个应保持不变的相邻输入。分清已证影响、同类待验和另定范围项。当前默认值只说明现状，未经确认的规则放宽或收紧不能写入本次验收预期。

1. **定位与基线**：沿目标 `AGENTS.md`、`README.md` 和 `mingspec/specs/README.md`（根→域→模块）定位主责模块、主规格及当前 Patch，核对实际 `HEAD`、未提交/未跟踪工作树和有效授权；禁止仅用 `HEAD` 代替未提交工作文件、为补基线建立初始提交，或借安装包/案例补造目标事实。分析具体需求时，按模块、动作或症状先查目标必读项和相关经验，按当前规则与版本判断适用性。可复用本轮结果，无匹配继续，有冲突或缺失时按[经验查找](../ming-runbook/SKILL.md#find-relevant-experience)处理。
2. **查询与资料保全**。普通检索只允许维护已获准的本地索引。严格只读及其他只读操作保持零写入，无需修改的资料保持原样，仅在答复说明结论与缺口。写入时保留未提交/未跟踪、并行资料、历史 Patch 与第三方来源；写前解析目标及祖先真实路径，越出授权工作区的写入立即停止。原始检查与审查结果留原任务、候选、已有证据或答复。主规格只保留当前结论、覆盖范围及可取回的依据，**默认不另建独立 `evidence.md` 或额外维护目录**（确需新增长期文件须说明已有位置无法承载的理由并有授权）。共享文档用仓内相对链接，交接命令用项目入口或运行时变量（禁止个人绝对路径）。遇并行修改兼容判断、硬链接/解码异常、历史路径豁免标记或跨候选复审争议时，展开 [Shared Boundaries](references/shared-boundaries.md)。验收或评审实际结果时，按[验收核对](references/shared-boundaries.md#check-acceptance)比较规则、断言与实际覆盖。
3. **唯一归属与首次分流**：已交付主规格置于 `mingspec/specs/<domain>/<module>/spec.md`（首建为 `current-v1`，按模块独立演进）；候选置于同模块 `patches/<patch-id>/spec.md`；过程知识置于 `mingspec/runbook/`。根（域列表）、域（模块列表）、模块（主规格、在途 Patch、历史来源、覆盖状态）沿用单一既定 `README.md`/`readme.md`。每条规则保留唯一权威模块（按可独立描述与验收的能力划分）；**跨模块目标在主责模块维护一份 Patch**并引用受影响规则、逐层核对地图，仅更新事实或引用发生变化的索引条目，不把其他模块权威定义塞入已有巨型 Patch 或复制正文（仅可分别交付验收时才拆为带真实依赖的多份 Patch）。**首次分流**：新功能（含新模块首个功能）须先写 `patches/<patch-id>/spec.md`，并在地图明示尚无主规格，禁止预建空或 draft 主规格；确认从未建档的既有能力可直接补录有据主规格基线（区分已确认契约、静态观察与运行证据，未知列为缺口，同时提出的新行为另建 Patch）。
4. **选择变更档位**（写入前先在答复、Patch 或既有记录用一句话说明档位与依据；文件数和行数不决定档位，存疑至少选标准档，实施中出现跨模块或高风险则升级完整档并复用已做修改与证据）：

| 档位 | 适用条件与必需产物 |
| --- | --- |
| 小修 | 已有主规格；单模块、局部低风险、可直接验证且不新增能力或改变业务承诺/AC（如错字、链接、澄清不变语义、恢复已确认规则）→ 原位修正文和必要依据，执行增量检查后结束，免建 Patch、AC、tasks 与独立审查 |
| 标准变更 | 单模块新增能力或调整行为且无高风险 → 主责 `patches/<patch-id>/spec.md` + 稳定 AC + 增量检查 + 交付时一次合并独立审查（五章可简写；仅明确请求或真实协作依赖时建 `tasks.md`） |
| 完整流程 | 跨业务模块，或涉及破坏兼容、权限/敏感数据、不可逆迁移、核心可用性等高风险 → 主责 Patch/AC、逐模块文件影响与旧场景对账、真实任务依赖、适用前置/局部/集成验收、一次合并独立审查及 Archive 收尾（不造空产物） |

5. **按需分支**（仅命中时读取）：

| 触发情况 | 展开参考 |
| --- | --- |
| 目标/主规格异常缺失、冲突或混入另一变更 | [Confirm the Target](references/patch-workflow.md#confirm-the-target) |
| 需求重归属、首次补档边界、能力迁移/废弃或旧目录迁移 | [Business Map](references/business-map.md#assign-the-requirement)、[First Specification](references/business-map.md#first-specification)、[Migrate an Existing Project](references/spec-home.md#migrate-an-existing-project) |
| 跨仓共享或消费规则 | [External Rule Sources](references/business-map.md#external-rule-sources) |
| 待决问题会影响下一步 | [Resolve Open Questions](references/patch-workflow.md#resolve-open-questions) |
| 从零搭建或重构独立可读主规格 | [Main Specifications](references/spec-home.md#independently-readable-main-specifications)、[main-spec.md](assets/main-spec.md) |

## Make a Small Fix

1. 读全受影响规则的条件、例外与场景，在原答复或既有记录简述文件影响与保持项；若发现新能力、承诺变化、跨模块或高风险，立即按分档升级。
2. 在授权内直接修正主规格，保留 `<a id="...">` 稳定地址、条件与例外（仅修错字、链接、导航、来源沿用原表达；实质修改规范条款按 EARS 编写），在原任务或答复报告实际检查。纠正已确认事实或依据时，在相应条目或 Sources 同步有效来源。
3. 恢复既有行为时，用原规则核对故障输入与相关保持项，结果留在原任务或答复。执行 [Complete the Specification Work](#complete-the-specification-work) 的增量检查并报告结果，直接结束（免走 Archive）。

## Draft or Revise the Specification

1. **五章候选 vs 六章主规格**：候选 `patches/<patch-id>/spec.md` 使用前置 YAML（`status: draft`、`revision: R1` 起）及五章结构（`1. Goal and Scope`、`2. Current State and Impact`、`3. Behavior and Acceptance`、`4. Design and Test Decisions`、`5. Open Questions and Decision Sources`；仅从空白起草时可参考 [spec.md](assets/spec.md)）。主规格使用六章结构（`Scope`、`Terms and Model`、`Dependencies and Shared Rules`、`Behavior`、`Interfaces and Compatibility`、`Sources`）。正文须区分已确认契约、静态观察、实际运行与拟改变行为。
2. **文件影响与目标基线（第二章）**：逐文件列出相对路径、读取基线（主规格版本与工作树依据）、操作（新增/修改/删除/复用）、修改范围（旧行为 → 目标行为及保持项）与关联规则/AC ID；保留初判，后来发现的目标注明发现时点和原因。起草时未实施项填 `待实施`，未吸收新规则标为计划目标且不伪造主规格可达链接，`SPEC-only` 授权保持未授权文件原样。涉及内部契约与公开载体双向对账细节时，按需读取 [File Impact and Synchronization](references/patch-workflow.md#file-impact-and-synchronization)。
3. **稳定锚点与中文 EARS（第三章）**：
   - 每条可独立验证的行为规则前缀显式 `<a id="rule-xxx"></a>`（小写 ASCII 字母/数字与连字符，与文件内显式及标题锚点查重；优先复用既有 ID，标题调整时保留旧 ID）。
   - 新增或实质修订的规范条款与 AC 预期使用中文 EARS（`应` = 必需，`不得` = 禁止；保留 `可/允许` 许可强度；背景、理由、历史引文与观察保留各自表达，同文件未改规则保持原貌）：
     - 始终：`〈系统主体〉应〈可观察响应或约束〉。` | 触发：`当〈事件〉时，〈主体〉应〈响应〉。`
     - 持续：`在〈状态持续成立〉期间，〈主体〉应〈响应〉。` | 异常：`如果〈异常条件〉，那么〈主体〉应〈响应〉。`
     - 可选能力：`对于具备〈可选能力〉的产品，〈主体〉应〈响应〉。`
   - 每条 AC 保留稳定 ID。按规则写输入、动作和可独立判定的完整 EARS 预期，写清适用的返回值、错误、状态变化及必须保持的内容。覆盖正常、异常、边界与兼容分支。边界取容易混淆的相邻输入，修复缺陷用原故障输入。
   - “验证方式”写可定位的已有或待新增用例和关键断言，或人工步骤与通过判据。用一种可能的错误检查断言能否发现它。共用命令可集中放第四章。项目要求 CI 时，写明触发条件、作业如何选中用例及失败如何影响结果。未知项或未接入项列为具体缺口。
4. **旧场景对账（仅涉及修改/拆分/合并/退役旧规则时）**：在同一 Patch 逐项记录每个旧场景去向（`保留/修改/退役/映射`）与 AC；复杂拆分或旧规则渐进转换边界按需读取 [Describe the Change](references/spec-anchors.md#describe-the-change) 与 [Legacy Rule Migration](references/spec-anchors.md#legacy-rule-migration)。

## Revise an Existing Patch

1. 读取同一 Patch 的 `spec.md`、已有 `tasks.md` 与证据，严格按允许范围写入：**若仅授权改 SPEC（`SPEC-only`），只写入 `spec.md`**（读取 `tasks.md` 并在答复报告受影响任务 ID 与缺口，**保持 `tasks.md` 与待重核字段完全不变**，禁止补造缺失文件）；仅当授权同步整个 Patch 的规格与任务（或完整交付覆盖）时，交 [Ming Tickets](../ming-tickets/SKILL.md#hand-off-and-reconcile-results) 修订受影响任务。
2. 双向对账规则/AC、设计、任务引用与地图链接；若新请求属于独立新目标，保留原 Patch 并说明分流依据（获授权才新建 Patch）。规则变化导致既有任务/验证证据失效时，按需读取 [Reconcile a Revision](references/patch-workflow.md#reconcile-a-revision)。

## Name the Patch Specification

新候选沿起草步骤置于主责模块 `patches/<patch-id>/spec.md`。涉及纯修复回执/历史文件命名、部分交付或获准改名时，按需读取 [Name the Candidate](references/patch-workflow.md#name-the-candidate) 与 [Migrate an Existing Project](references/spec-home.md#migrate-an-existing-project)。

## Hand Off to Project Workflows

仅当用户明确要求任务编排，或完整交付授权按分档确需任务时，按 [Task Scope](../ming-tickets/references/task-workflow.md#task-scope) 交 [Ming Tickets](../ming-tickets/SKILL.md)；遇到准备依赖或未知技术假设时，按 [Prerequisite Verification](../ming-tickets/references/task-workflow.md#prerequisite-verification) 处理并回写同一 Patch。

## Consolidate Delivered Behavior

标准/完整档完成验收与审查、准备吸收回主规格时，携同一 Patch、候选版本、目标及验收/审查依据交 [Ming Archive](../ming-archive/SKILL.md) 收尾；小修直接在本 Skill 完成。

## Complete the Specification Work

1. **语义与差异对账**：确认每条已改规范条款与 AC 具备明确主体、条件、可观察结果、未削弱的许可/禁止强度与完整规则/AC 映射，并将实际差异逐文件核对影响清单。交付时若有漏项或范围变化，按[影响复盘](references/patch-workflow.md#revisit-the-impact)核对初判和原因（复杂 EARS 重写核对可按需读取 [EARS Completion Check](references/spec-anchors.md#ears-completion-check)）。
2. **单行增量校验与篇幅评估**：从目标项目根解析 `MINGSPEC_ROOT`（取项目安装配置，或经 `readlink -f` 解析 `ming-spec/SKILL.md` 向上三层的产品目录），仅对本次改动文件执行：
   ```sh
   python3 -B "$MINGSPEC_ROOT/scripts/check_documents.py" . --check all --files <changed-md...> && python3 -B "$MINGSPEC_ROOT/scripts/mingspec" spec-size --root . --spec <spec-path>
   ```
   - 校验模式：`--check all --files <changed-md...>` 一次校验相对链接、`#锚点`、英文标题与可移植路径；**若目标业务仓使用中文 Markdown 标题**，改为 `--check paths` 检查可移植路径与活动绝对链接，并单独核对改动文件的相对链接与 `#锚点`。
   - 篇幅统计（`spec-size`）：对每份新建或修订的五段主规格（`mingspec/specs/<domain>/<module>/spec.md`）与七段候选（`.../patches/<patch-id>/spec.md`）运行；改动候选时同步统计同模块已有主规格（尚无主规格时说明事实且不建占位文件），若后续又改动文本须重新计数。**任一统计超过 300 物理行时，在交付答复明确写出路径、实际行数与 300 行阈值，评估职责是否混杂并给出具体拆分建议或内聚保留理由**（命令仍退出 0；禁止挤行或删减条件规避提醒）。
3. **条件审查与交付答复**：验收删除/纯改名时读 [Verify Removed or Renamed Behavior](references/spec-anchors.md#verify-removed-or-renamed-behavior)；标准/完整档首建或修订主规格时执行 [Independent Reading Check](references/spec-home.md#independent-reading-check)（同一独立评审先盲读拟交付主规格及公共引用并记录，再核对来源与完整最终差异，合为一份记录）。仅起草/修订候选完成作者核对即可，默认将独立审查留待拟交付最终差异齐备时（用户明确要求即刻审 SPEC 时仅记实际审查范围）。答复报告修改文件、检查命令与结果、未验证范围及来源；不得将规格修改说成代码实现、业务验收或归档完成。
