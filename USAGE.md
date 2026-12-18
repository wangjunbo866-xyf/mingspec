<a id="mingspec-usage"></a>
# Using mingspec

mingspec 提供四个 Skill 和可选 Python CLI。产品方法在公开 Skill 及其 references 中完整提供；使用方的业务规格从自己的项目导航读取。

## Choose a Skill

| 当前需要 | 操作入口 |
| --- | --- |
| 起草或修订需求、业务地图 | [Ming Spec](skills/ming-spec/SKILL.md) |
| 明确授权拆任务、核对依赖或交接 | [Ming Tickets](skills/ming-tickets/SKILL.md) |
| 根据已有验收与审查做部分或完整收尾 | [Ming Archive](skills/ming-archive/SKILL.md) |
| 任务前查找经验、初始化、维护经验与 AGENTS | [Ming Runbook](skills/ming-runbook/SKILL.md) |

公共边界与术语见[共享指引](skills/ming-spec/references/shared-boundaries.md)。仅改 SPEC 不写任务，规则见[修订范围](skills/ming-spec/references/patch-workflow.md#revision-scope)。实施与测试沿目标项目已有流程，不绑定执行工具。

## Start from the Evidence

- 分析需求、拆任务或接手实施前，[查找相关经验](skills/ming-runbook/SKILL.md#find-relevant-experience)。若还缺决定，先判断需要[讨论、原型、查证还是准备工作](skills/ming-spec/references/patch-workflow.md#resolve-open-questions)。
- 老项目可从一个可观察行为开始[首次补档](skills/ming-spec/references/business-map.md#first-specification)。使用其他仓库的规则时，注明[权威来源、固定修订和本地适用范围](skills/ming-spec/references/business-map.md#external-rule-sources)。
- 验证关键条件时，用[错误对照](skills/ming-spec/references/shared-boundaries.md#challenge-a-critical-check)核实断言。交付时对照原预测[复盘遗漏](skills/ming-spec/references/patch-workflow.md#revisit-the-impact)。

## Choose the Workflow

| 档位 | 何时使用 | 留下什么 |
| --- | --- | --- |
| 小修 | 单模块、低风险、可直接验证，不引入新能力或改变已有承诺 | 直接修正已有主规格，原任务或答复报告适用检查，事实或依据变化时原位更新；默认无 Patch、AC、任务或独立审查 |
| 标准变更 | 单模块新增或调整行为，无高风险 | Patch、AC、验证结果与一次独立审查；任务按需，五章可简写 |
| 完整流程 | 跨业务模块或高风险 | 完整影响与场景对账、任务依赖、适用验证、审查及规格/地图收尾 |

分档依据、升级条件及小修示例见 [Choose the Change Tier](skills/ming-spec/references/patch-workflow.md#choose-the-change-tier)。所有档位保留授权、资料保护和实际验证；小修完成后直接结束，未完成行为不能写成已交付。收尾独立阅读与最终差异审查默认由同一评审合为一次、一份记录，标准和完整档均适用。

## Choose a Template

| 材料 | 模板 | 使用说明 |
| --- | --- | --- |
| Patch 候选 | [Candidate](skills/ming-spec/assets/spec.md) | 新功能先写候选，五章表达一次目标 |
| 模块主规格 | [Main Specification](skills/ming-spec/assets/main-spec.md) | 已验收规则或有据既有行为补档，不能预建待实施承诺 |
| 已获准任务 | [Tasks](skills/ming-tickets/assets/tasks.md) | 填实际规则、AC、依赖并执行声明检查 |

首次分流见 [First Specification](skills/ming-spec/references/business-map.md#first-specification)，名称与旧文件处理见 [Name the Candidate](skills/ming-spec/references/patch-workflow.md#name-the-candidate)。

<a id="use-ming-archive"></a>
## Close a Change

只想知道能否收尾时，可说“逐条核对这个 Patch 与当前实现，列出可吸收项和缺口，保持文件不变”。有无任务文件都按[规则与实际交付](skills/ming-archive/references/closure.md#compare-rules-and-delivery)核对。

小修直接修正受影响条目并报告检查结果，不必调用 Archive。标准/完整档向 Ming Archive 提供同一 Patch、候选版本和已有验收/审查依据；尚未审查时准备完整拟吸收正文与最终差异，安排一次合并独立审查，已有同候选结果按覆盖范围复用。完整规则才可吸收，部分完成仍保留未交付候选，重复已一致可零差异。说明见 [Closure Guide](skills/ming-archive/references/closure.md)。

<a id="maintain-short-specifications"></a>
## Keep Specifications Readable

沿业务地图定位相关规则，修改前读全受影响条件和依赖。主规格和 Patch 候选创建或修订后检查篇幅，超 300 行明确提醒并给出拆分建议或保留理由，不强制拆分；说明见 [Small-Step Maintenance](skills/ming-spec/references/spec-home.md#small-step-maintenance)。

<a id="check-task-declarations"></a>
## Check Tasks

Ming Tickets 生成/更新任务、执行者回写状态、Ming Archive 查询/吸收含 tasks 的 Patch 时，按 [Run Task Checks](skills/ming-tickets/references/task-checks.md)执行。无 tasks 不补造，声明通过不等于实际完成。

<a id="installation-and-initialization"></a>
## Join an Existing Project

从 [README](README.md#project-installation)安装并确认宿主加载，再用 [onboarding](onboarding.md)调查和整理。已有规格沿[迁移步骤](skills/ming-spec/references/spec-home.md#migrate-an-existing-project)，材料退出按[清理条件](skills/ming-spec/references/spec-home.md#retire-migration-artifacts)。只读调查不先运行 init。

<a id="project-files-and-knowledge"></a>
## Find the Documents

目标业务主规格在 `mingspec/specs/<domain>/<module>/spec.md`，候选在同模块 `patches/<patch-id>/spec.md`，知识在 `mingspec/runbook/`。这与产品自身未公开的内部目录是不同位置。地图职责见 [Business Map](skills/ming-spec/references/business-map.md)，术语见 [Terms](skills/ming-spec/references/shared-boundaries.md#terms)。

## Installation Details

完整产品包含 `skills/`（含 references、assets、agents）、`templates/`、`scripts/`、README、USAGE、onboarding 及插件清单。保持目录关系，只将四个 Skill 子目录分别接入目标宿主的发现目录；不能只复制四份 SKILL.md。方法资源按符号链接解析后的真实产品位置读取，目标业务资料从目标项目入口读取。缺包内资源时报告缺口，不借其他安装或项目正文兜底。

安装或升级时完整保留 `scripts/` 下的索引模块和 `preview/` 子目录。离线预览将其中的 `layout.html`、`theme.css`、`app.js` 嵌入同一个输出文件，生成和查看均无需联网或安装前端工具。即使项目为空，也要保留 `mingspec_index_impact.py`。如果缺少本安装的依赖、解析到另一套安装或页面资源为空，`index preview` 返回 `1 INDEX_ERROR`。请核对调用的入口并补全这套安装，`PYTHONPATH` 中的其他副本不能代替缺失文件。

安装或迁移前检查同名文件、旧根链接与未知冲突，只移除已确认且获准处理的旧链接，保留项目资料及其他安装。授权内同步四入口与相关导航，验证互链、资源和宿主实际发现；文件存在不等于自动选择通过。

支持本项目插件格式的宿主可读取 [plugin.json](plugin.json)，本地目录项见 [marketplace](.agents/plugins/marketplace.json)。插件与直接 Skills 使用同一套方法，选择一种避免重复。宿主格式兼容与真实安装、升级、卸载需分别验证；边界见 [Current Limits](README.md#current-limits)。安装不授予全局配置、业务实施、提交或发布权限，不自动启动服务或安装依赖。

根 `mingspec/` 保存本产品内部开发资料，不是公开安装依赖；`templates/mingspec/` 是生成使用方空框架的必需资源，须随包保留。维护者修改方法时同步公开指引及对应内部验收，在无内部目录、无旧 Git 历史的搬迁副本运行文档与回归检查，按分档对账条件和场景，需要独立审查时并入同一次；不把内部 Patch 或原始思考过程打入公开包。

## Product Version

完整产品根 [plugin.json](plugin.json) 的 `version` 是唯一产品版本来源。四个 Skill、CLI 和插件共同使用它，升级时更新同一完整产品目录。既有 Skill 链接继续指向该目录；宿主加载更新内容后，使用的才是更新后的方法。模块 `current-vN` 是规格修订号，继续独立演进。

使用实际安装路径查询版本：

```sh
python3 "<product>/scripts/mingspec" --version
```

命令输出 `mingspec <version>`，成功退出 0。它解析脚本符号链接，读取真实产品根的清单，不读取当前业务项目的同名文件。查询只读，不需要 Git、网络、模板或内部开发规格。此命令识别磁盘上的产品，不证明宿主已重新加载 Skill。

清单缺失、不可读、JSON/编码错误或 version 不符合 SemVer 时，命令退出 1，在 stderr 报告清单路径与原因，stdout 不输出版本。命令不猜测版本，也不从另一安装兜底。`--version` 单独使用，与子命令混用或参数错误退出 2。`--help` 不要求清单可读。各子命令按需加载自己的资源。

产品版本采用 [SemVer 2.0.0](https://semver.org/spec/v2.0.0.html)。开发中的源码在同一字段使用带 `-dev` 的预发布标识。需要准确定位源码时，再记录 `git rev-parse HEAD` 与 `git status --short` 的结果；未提交改动不能仅由提交号代表。下载的发布包按其标签和校验和定位，无须 Git。

准备发布时，从清单读取版本，以 `v<version>` 命名标签，并在归档文件名中使用同一版本。发布前核对标签、包内清单和包名一致，开发状态的包不称已发布。保留旧标签、附件和发布记录的原时点含义；后续源码更新通过新版本交付。README 和 Skill 不另写“当前版本”数字。发布仍需明确授权。

## Optional Commands

需要 Python 3.9+ 标准库，CLI 不启动服务。以下 `<product>` 为真实产品目录，`<project>` 为明确目标；在路径含空格时保留引号。运行 `python3 "<product>/scripts/mingspec" --help` 查看接口。运行与平台范围见 [README](README.md#runtime-and-platforms)。

### Ming Index Prompts

在已有 mingspec 资料的项目里，使用能读取完整产品目录并执行本地命令的编程助手。下面三段任选一段，无需手动输入命令。

**首次启用并生成页面**

> 用 Ming Index 为当前项目启用项目级增量索引，已启用就复用原配置。生成或刷新项目根的 `ming-index.html`，给我打开链接和规则、任务数量。只写本地索引和预览页。

**只启用索引**

> 用 Ming Index 为当前项目启用增量索引，已有配置就沿用。查一次现行规则，告诉我缓存位置和检索结果，不生成页面。

**只生成或刷新页面**

> 用当前项目已启用的 Ming Index 生成或刷新 `ming-index.html`，返回打开链接。如果尚未启用，请告诉我并停止。

助手应使用同一套产品的 CLI。[首次启用](#search-project-documents)用 `index search --enable-cache`，已有配置时普通查询按需更新，沿用[原缓存目录](#cache-location-and-recovery)。[生成页面](#generate-an-offline-preview)用 `index preview`，成功后核对实际输出路径和统计。若缺少安装、资料入口或写入权限，报告缺口。上述请求不授权初始化、改业务资料或覆盖手改页面。

增量更新发生在查询或导出时。Markdown 修改后，再发一次“只生成或刷新页面”的请求即可。

### Search Project Documents

Ming Index 随产品的 `scripts/` 分发。用 `index search` 找位置，选定目标后可用 [`index context`](#read-task-context-and-trace-impact) 查依据和下游，也能[生成离线预览](#generate-an-offline-preview)。三条命令均需 Python 的 `sqlite3` 模块，缺少时即使严格只读查询也返回 `1 INDEX_ERROR`。`init`、`tasks`、`spec-size`、帮助和版本查询不依赖 SQLite。可以先对目标项目做一次严格只读查询。

```sh
python3 -B "<product>/scripts/mingspec" index search --root "<project>" --read-only "退款" --json
```

首次启用须获准，执行第一行一次。以后允许维护缓存时，可在其他工作目录运行第二、三行，传入同一项目根即可。明确只读、零写入、不保存或禁止写入时，两种查询都加 `--read-only`，详见[缓存与恢复](#cache-location-and-recovery)。

```sh
python3 -B "<product>/scripts/mingspec" index search --root "<project>" --enable-cache --scope tasks --id T1 --json
python3 -B "<product>/scripts/mingspec" index search --root "<project>" --scope tasks --id T4 --json
python3 -B "<product>/scripts/mingspec" index search --root "<project>" --scope runbook "解释器"
```

| `--scope` | 可查内容 | 进一步限定 |
| --- | --- | --- |
| `current`（默认） | 已登记的业务域、模块和主规格中有明确身份的现行规则 | `--domain ID`、`--module 完整ID`。用 `--id` 查规则别名时返回规范条目 |
| `patches` | 已登记模块的 Patch，含合法历史来源 | 域、模块、`--patch 项目相对目录` 或 `--id 目录名`。无清单的 `task_count` 为 `null` |
| `tasks` | 每份清单中的任务 | 域、模块及 `--patch` 均可用。同名任务全部保留，用 `--id T1` 精确排除 `T10` |
| `runbook` | 经验入口直接引用的知识文件，每个二级标题一条 | 仅关键词或列表，跳过项目导航 |

地图、主规格登记和经验入口只识别 Markdown 行内链接。把目标路径直接写在链接文字后的圆括号里。引用式链接把地址定义在别处，检索时会漏掉这些入口，甚至返回零项。

在根地图登记域、在域地图登记模块时，把稳定 ID、子目录首页链接和职责写在同一行。表格中 ID 单独占一列，只把 ID 当作链接文字会让三个业务范围都报来源错误。下例是域地图中的一行，后面还可保留交付状态等列。

```markdown
| 稳定模块 ID | 模块 | 职责 |
| --- | --- | --- |
| `orders.refund` | [售后](returns/README.md) | 退货处理 |
```

维护经验时，从 `mingspec/runbook/README.md` 或 `readme.md` 直接链接同目录或子目录的知识文件，用二级标题区分经验。只有一级标题的文件不会产生条目，没有任何标题的知识文件会报来源错误。

不传检索词时列出全部。一个关键词按 ID、标题和正文连续匹配，不区分大小写。`--id` 区分大小写，与关键词互斥。`patches` 和 `tasks` 都会检查范围内的全部清单，依赖图与引用目标另用 [tasks](#task-declarations) 检查。

给 AI 使用时加 `--json`。成功退出 0，读取 `items`、`total` 和 `review_paths`。按项目相对 `path`、从 1 开始的 `line` 及 `anchor` 核对原文。`current` 下的合并章节、未覆盖的旧条款或未归属锚点可能触发回读。即使已有命中，也要逐份补查列出的文件。零项不能单独证明规则不存在。

每次重新枚举并核对所选范围的 Markdown 字节，复用未变文件，按需更新关联。`fresh: true` 表示本次复核一致。续查同一范围可加 `--snapshot 上次的snapshot_id`。原文、项目、范围或解析版本变化导致快照不符时，或一次扫描读到同一文件的不同内容时，命令以 `3 SNAPSHOT_CHANGED` 退出。等原文稳定后，丢弃旧位置和旧快照重新查。升级解析版本后，各范围会在下次普通查询时从原文重建，无需重新启用或手工删库。

### Read Task Context and Trace Impact

接手任务先查它的交付条件。修改、删除或改名之前，按原 ID 查一次影响，改后再按新原文核实。以下四行查询分别从任务、验收条件（AC）、候选规则和现行规则进入。示例沿用 [订单日期筛选](README.md#quick-start)，路径和 ID 换成目标项目已有的值。

```sh
module=mingspec/specs/orders/order-query
patch="$module/patches/add-date-filter"
python3 -B "<product>/scripts/mingspec" index context --root "<project>" --patch "$patch" --task T1 --read-only --json
python3 -B "<product>/scripts/mingspec" index context --root "<project>" --patch "$patch" --ac AC-01 --impact --read-only --json
python3 -B "<product>/scripts/mingspec" index context --root "<project>" --patch "$patch" --rule rule-date-range --impact --read-only --json
python3 -B "<product>/scripts/mingspec" index context --root "<project>" --spec "$module/spec.md" --rule rule-list-orders --impact --read-only --json
```

每次选一种组合。ID 区分大小写、前导零和点号。同名任务按清单路径区分。`--patch` 和 `--spec` 必须相对 `--root`。给这两项传绝对地址、缺少或重复参数、混用 `search` 的 `--scope`、`--id` 等选项都会退出 2。

没有清单也能查 Patch 实际来源中的 AC 或规则。候选规则按显式规则锚点或 `rules` 引用的旧位置查找，只有问题或判据引用的锚点不能当作规则。现行规则须在登记的主规格中，可用同一规则的显式别名。普通标题锚点不自动等同于规则 ID。避免让显式 ID 与另一处标题地址重名。任务声明还要符合 `tasks` 的写法，建议用独占一行的 `<a id="rule-example"></a>`，将 `id` 或 `name` 放在第一个属性。

**先看范围和缺口。** 即使只查一个任务，命令也会先核对 `current` 和 `tasks` 两个范围的全部基础来源。另一模块清单缺字段、问题配对少一项、所选目标不存在或不唯一，均返回 `4 SOURCE_UNAVAILABLE`，没有部分结果。按报错路径核对所属 Patch。若本次展开的声明格式合法但指向不存在的前置或判据，命令退出 0，保留确定结果，在 `gaps` 列出缺口，`complete` 为 `false`。

**按原文核实。** `fresh` 只说明本次来源复核一致，`complete: true` 只说明没有识别出的定位缺口。沿 `target`、`guide` 和 `materials` 回读原件，再逐份核对 `review_paths`。每段节选至多 1,200 个 Unicode 码点，合计至多 6,000 个。按 `next.line` 和 `next.column` 从首个省略字符续读，行列从 1 开始，列按码点计。无锚点的 AC 按表头、行号和完整 ID 核对。

| 要核实的事 | 读取方法 |
| --- | --- |
| [任务能否接手](skills/ming-tickets/references/task-workflow.md#bind-references) | 按 `references` 核对规则、AC、问题及判据，按 `blockers` 查直属前置的实际交付。正文另核局部准备和等待条件。`completed` 不授予开工许可。 |
| [谁引用了规则或 AC](skills/ming-spec/references/patch-workflow.md#reconcile-a-revision) | `direct` 只列登记清单中匹配定义的 `rules` 或 `acs` 声明。加 `--impact` 从所选任务或这些直接任务沿 `blocked_by` 反查下游。按 `impact.edges` 的声明行核实 `impact.downstream`，另读下游正文和证据。有环或断链时查缺口。 |
| [旧结果能否沿用](skills/ming-archive/references/closure.md#evidence-and-scope) | 沿 `evidence` 回到任务中的链接和原件。`verified` 只证明定位成功。项目内非 Markdown 链接标为 `skipped_non_markdown`，没有打开目标。外链、越界或失效的 Markdown 链接记缺口。按 `closure` 分开核对所选 AC 或任务所引登记 AC 的历史去向、现行规则及版本。 |

`rules`、`acs`、`questions` 明确指向未登记的项目内 Markdown 时，只沿声明核对一跳。唯一定位后标 `registered: false`，保留位置和 SHA-256，不扩展地图或反查范围，不能把该文件直接当作查询目标。`blocked_by` 只连接登记清单。同一来源的同一区间只展示一次，各处引用和问题、判据角色仍可在 `references` 中核对。

证据只核对任务正文中的 Markdown 行内链接，含列表子项，跳过代码和注释，不递归、不联网、不执行。核对证据片段和现行规则时，显式锚点与标题自动地址都参与判重，HTML 属性顺序不影响判重。证据标题和 `Closure` 标题前可有 0–3 个空格。

**文件线索。** 只有 `--patch … --ac … --impact` 才列 `impact.files`。文件表沿用任务检查的顶格标题写法，读取实际规格中第二个可见的顶格二级标题下的可见管道表，含子节，遇下个顶格同级或上级标题结束。请将表格顶格书写，四空格缩进的表会被当作代码跳过。

- 建议使用原列序。首列为 `文件`、`文件及读取基线` 或 `文件 / 规则或章节`，且 `AC` 和 `AC / 核对依据` 合计恰好一列。原栏优先，坏行不换列。只有 `同步结果` 进入 `sync`。另支持下列[旧文件表列序](#legacy-file-table-layouts)。
- 单号标 `single`，顿号列表或升序闭区间标 `grouped`。每个编号和中间成员都须在本文件唯一可查。文件表支持 `01–03`、`AC-01～03、AC-05 至 07` 和 `AC-7 至 AC-10`。补零区间须同位宽，不会把 `03–5` 补成 `03–05`。
- 纯数字一般对应 `AC-` 加原数字。以 `AC-`、大写字母和数字开头时，可在同一格内沿用该系列，如 `AC-L1～L4、L9～L12`、`AC-C01～03、07`。若 `L2` 和 `AC-L2` 均有定义，或 `02` 可指 `AC-02` 和 `AC-C02`，请写全。原栏整格按旧语法已成立时优先保留原义，例如 `AC-C01、02` 仍取已定义的 `AC-02`。其他系列写全，如 `P01–P04`，勿用 `P01、04` 混写。
- 仅在 `AC / 核对依据` 栏，完整编号或编号组可带一次固定后缀“的核对依据”，如 `AC-03、AC-08 的核对依据`。另允许单个 `AC-` 加数字紧接 `（对照）`，如 `AC-01（对照）`。单独的 `—` 表示该行未登记 AC。`ac_cell` 保留原格。上述文件表扩展不适用于 `Closure` 收尾表。
- 无该章或章内无表时，`scope.file_table` 为 `absent`。全部可识别时为 `recognized`，可能没有匹配行。表头未知、行宽不符、半角逗号列举、其他说明或编号有歧义时为 `needs_review`，记缺口并保留其他可确定的行。
- 文件表的解释规则升级后，旧的 `--ac … --impact` 快照会失效。确认目标和来源后去掉 `--snapshot` 重新查询，未变化的结构记录仍可复用，无需重新启用缓存。离线页面需重新生成才能看到新增记录。
- 文件行只反映表中登记，命令不会据此打开所列文件。`impact.mentions` 只查同一 Patch 的任务正文提及，不启动追踪。仍须查实际调用方、测试和差异。仅改 SPEC 时，在答复报告受影响的任务和缺口，清单原样保留。

索引不可用、未启用或结果不全时，沿项目地图、规格、任务声明与正文回查原件。没有直接引用不能证明没有影响。查询不改业务文件、规格、任务或证据，仍须按原流程执行 [`tasks` 检查](#task-declarations)、实际验证和独立审查。

#### Legacy File Table Layouts

下表的 `·` 表示分列，`、` 表示同一格的候选标题。除两端空白外，按整组列序逐字匹配。`说明` 代表一个非空描述栏，不可用新旧首栏、编号栏、`状态`、`同步` 或 `同步结果` 作标题。编号栏后只允许表中列明的尾栏。

| 首栏 | 中间栏 | 编号栏 | 尾栏 |
| --- | --- | --- | --- |
| 文件 | 说明 | 验收、对应验收、判据、关联判据、规则或验收、保留项或验收 | 无 |
| 文件 | 操作及保持项 | 验收 | 状态 |
| 文件 | 修改范围与保持项 | 依据 | 同步 |
| 文件 | 基线 · 操作 · 范围 | 规则 / AC | 无 |
| 文件及依据、文件及定位、文件与基线、文件和范围、文件或已有入口 | 说明 | 验收 | 无 |
| 文件和原有职责 | 说明 | 对应检查 | 无 |
| 仓内位置 | 说明 | 覆盖、对应验收 | 无 |
| 仓库相对路径或模块、模块与文件范围、涉及位置、影响位置、位置及操作 | 说明 | 验收 | 无 |
| 位置 | 本次职责与边界、本次操作及职责、影响和边界 | 验收 | 无 |
| 位置 | 改动及保留项 | 检查 | 无 |
| 位置 | 变更与保持项 | AC | 状态 |
| 路径 | 动作与保留项 | 验收 | 状态 |
| 项目根相对路径 | 基线与操作 · 目标与保持项 | 场景 | 同步 |
| 项目根相对路径 | 操作与边界 | 核对 | 状态 |
| 老版代码 | 保留什么 · 待改或重写 | 对应验收 | 无 |

首栏可登记模块或操作范围，整格保留。“全部”、无独立编号栏、未定义编号与 AC 混排均需回读。即使已有确定命中，也要核对同章其他表和行的 `file_table` 提示。

### Generate an Offline Preview

项目已[启用索引](#search-project-documents)且产品装在 `tools/mingspec/` 时，在项目根运行下列命令。其他安装位置请替换入口路径。

```sh
python3 -B tools/mingspec/scripts/mingspec index preview --root .
```

双击项目根的 `ming-index.html`，用支持 JavaScript 的浏览器查看。按 `/` 搜索标题、编号或摘录，回车打开首项。全局搜索和 Patch 内筛选都优先显示大小写完全一致的编号，仍保留正文提及。没有 Patch 时可直接浏览现行规格。经验只列已登记的标题和位置。

- 点击任务、规则或验收条件查看位置和影响。依赖路径两端分别显示模块、Patch 和任务 ID，点击可打开各自的任务。路径右侧行号指向下游任务声明前置的位置。
- 问题和判据按原清单成组展示。收尾记录按原行列出关联 AC 和现行规则，版本有变化时请回读两处原文。旧验收表的状态仅是原文标注。
- “影响未知”表示目标无法唯一定位，请核对列出的来源行。已定位的条目仍可能存在缺口，已列出的关系可逐一核实。零条登记不能排除实际代码影响。

**修改 Markdown 后重跑同一条命令，再刷新浏览器。** 项目内安装时，在页面的“离线快照”中可复制命令。每次执行重新核对来源，复用本项目 SQLite 中未变的记录，重新计算影响并生成整页。普通查询不会刷新 HTML。无需常驻服务或重复启用。

自选文件名时可加 `--out`。以下示例将页面保存到项目中已存在的 `reports/`，同时返回含 `output`、`snapshot_id` 和 `counts` 的 JSON。输出路径始终相对 `--root`，预览的快照标识只用于比较两次生成的资料。

```sh
python3 -B "<product>/scripts/mingspec" index preview --root "<project>" --out reports/tasks.html --json
```

- 命令会写 HTML，不接受 `--read-only`、`--enable-cache` 或 `--cache-dir`。只读时使用检索或上下文查询。未启用时返回 `1 INDEX_NOT_ENABLED`。参数错误退出 2，来源在生成中变化退出 3，基础资料无效退出 4，依赖、缓存或输出故障退出 1。
- 只覆盖由该命令生成且未经改动的页面。请保留手改文件并另选 `--out`。输出须为项目内的 `.html` 普通文件，不能使用链接、上级目录、Git 元数据或专用缓存目录。生成期间若同一份 Markdown 作为经验、任务证据等被读到不同版本，命令返回 `3 SNAPSHOT_CHANGED` 并保留旧页，待资料稳定后重跑。若同时首次发布到同一路径，先写入的页面保留，另一方收到占用提示。
- 页面内含项目资料节选和相对路径，即使复制到项目外也能阅读。节选会省略部分地址、本机路径和凭据值，仍可能包含敏感信息。只在授权范围内使用，提交或分享前核对内容。命令不会修改业务资料或 `.gitignore`。

### Cache Location and Recovery

`index context` 复用 `index search` 已启用的配置与同一 SQLite 库，按需补建独立记录，保留格式 1 和原有四个检索范围。无需重新启用，支持格式 1 的旧版 `search` 仍可读原库。格式不兼容时普通查询返回 `1 INDEX_ERROR`，不要手改格式号。`context` 不接受 `--enable-cache` 或 `--cache-dir`。额外定义和证据逐次核对，不缓存额外正文。

续查 `context` 时，`--snapshot` 只用同一目标、请求 ID 和 `--impact` 选项的 `snapshot_id`。快照还包含本次额外定义和证据的指向、内容和缺失状态。更换输出格式或存储模式不影响快照。`search` 快照不能混用。遇 `3 SNAPSHOT_CHANGED` 先核对参数与来源，稳定后丢弃旧位置和快照再查。

项目启用后，多个 AI 可以同时执行普通查询，共用同一个缓存。命中时用短读事务校验并取出结果，释放 SQLite 锁后再复核原文。需要刷新时，WSL/Linux 上的查询会等其他刷新完成，重新比较该范围的快照，只写入仍需更新的内容。每次等待启用、重建或刷新最多 15 秒，SQLite 自身的锁等待上限仍为 2 秒。超时返回 `1 INDEX_ERROR`，可在占锁进程结束后重试，保留原库和事务文件。

建议同一项目中的 AI 共用一套已更新的 CLI。两套解析版本交替访问同一范围时，即使 Markdown 没有变化，也会反复重建该范围的缓存。

启用在项目根写入 `.ming-index.local.json`，仅记录项目真实根和缓存相对目录。默认库为 `.cache/ming-index/index.sqlite`，内含从项目原文提取的内容。首次可加 `--cache-dir 相对子目录`，须使用项目内专用空目录或本项目已有索引目录。禁止使用项目根、`..`、`.git/`、`mingspec/`、路径中的符号链接或共享硬链接。后续省略目录即可，显式改选会报错。两项本地数据均应留在本机，按项目约定排除它们。CLI 不修改 `.gitignore`，不写查询日志。

- 明确只读、零写入、不保存或禁止写入时，始终加 `--read-only`。仅本次从原文建立内存 SQLite，跳过配置与磁盘库。它和 `--enable-cache` 互斥，`--cache-dir` 仅随启用使用。
- 停用时在没有查询运行且确认归属后移除启用记录。仅移除库或缓存目录会在下次普通查询时重建。移动项目后先核实原记录和库的归属，再为新位置明确启用。
- 普通查询未启用时返回 `1 INDEX_NOT_ENABLED`。运行、配置、锁或库异常返回 `1 INDEX_ERROR`。不会沿用旧结果或自行降级。可明确选择严格只读，或直接沿项目入口查原文。
- 写入进程中断后，若反复提示事务文件持续存在或数据库损坏，先停止该项目的索引查询，核实进程已退出、配置和缓存目录归属明确。保留原件，将整个专用缓存目录移到本机安全位置，连同 `index.sqlite-journal` 一起隔离，切勿单删事务文件。启用记录有效时重新普通查询即可。首次启用尚未发布配置时，按原目录重新执行获准的 `--enable-cache`。用 `--read-only` 对照快照和命中。归属不明或目录混有其他资料时保持原样。
- 首次发布中断且配置存在多个链接时，先核实有无运行中的进程、配置内容、链接关系和同目录 `.ming-index.local.json.*.tmp` 的来源。仅在确认后由用户清理本次残留的临时名，或移除启用记录再明确启用。仅删库无法消除配置冲突，保留归属不明的原件。
- 参数错误退出 2，仅向标准错误说明用法。来源缺失、越界、声明错误或歧义退出 4，按 `SOURCE_UNAVAILABLE` 中的路径及原因核对原件。除参数错误外，失败时 `--json` 仅返回 `error`，文本诊断写入标准错误。

<a id="initialize-a-project"></a>
### Initialization Command

```sh
python3 "<product>/scripts/mingspec" init "<project>"
```

省略目标使用当前目录；仅补缺失 AGENTS.md 及目标 mingspec 下 readme.md、specs/readme.md、runbook/readme.md、vendor/readme.md 和必要父目录。模板为空结构，不含具体事实；不扫描源码、不解析/追加已有文件、不迁移或做行数判断。重复运行保持已有文件字节（含非 UTF-8、未闭合 Markdown、旧标记和硬链接关联文件）。成功或帮助退出 0，帮助不写。

写前读取全部模板并检查目标、祖先及预定目录/文件。符号链接或类型冲突退出 2 且不写；系统读写失败退出 1，可能残留，核对现场修复后重跑，不承诺事务、并发协调或回滚。退役 --review、--apply、--expected-review 参数退出 2 且不写。

<a id="task-check-command"></a>
### Task Declarations

```sh
python3 "<product>/scripts/mingspec" tasks --root "<project>" --patch "mingspec/specs/<domain>/<module>/patches/<patch-id>"
```

只读检查当前任务字段、引用及依赖声明，不核验历史状态、真实完成或证据真实性。格式、执行 cwd 与结果分支见 [Run Task Checks](skills/ming-tickets/references/task-checks.md)。0 为声明通过，3 为已知违规，4 为未检查/格式不支持，1/2 为运行/参数错误；非零或未运行保留真实诊断，阻塞依赖交接/吸收。

迁移旧任务时保留原 ID、依赖条件与历史结果。验收表首列为 `ID / 状态` 时，像 `AC-2 / 未运行` 这样的单元格只取 `AC-2` 定位，详见[表格和任务格式](skills/ming-tickets/references/task-checks.md#write-compatible-tasks)。交接时分清检查器核过的引用、人工对照和剩余缺口。沿用 proposal/design 时按[历史来源指引](skills/ming-tickets/references/task-checks.md#historical-specification-sources)处理。历史来源没有 Patch 状态时，NOTE 会说明该范围，任务检查通过不推定 absorbed 或 accepted。

<a id="main-specification-size"></a>
### Specification Size

```sh
python3 "<product>/scripts/mingspec" spec-size --root "<project>" --spec "mingspec/specs/<domain>/<module>/spec.md"
```

候选使用 `--spec "mingspec/specs/<domain>/<module>/patches/<patch-id>/spec.md"`。只读统计指定主规格或 Patch 候选的实际物理行数，不额外扫描其他规格或历史，也不判语义、验收或自动拆分。超 300 行明确提醒评估，统计成功仍退出 0；Agent 在创建/修订后的交付答复中提供具体拆分建议或保留理由，不能以 CLI 提醒替代评估。CLI 不监听文件保存，写后调用由 Skill 流程执行。拟合并正文须另外完整计数，口径见 [Small-Step Maintenance](skills/ming-spec/references/spec-home.md#small-step-maintenance)。

输入必须恰为主规格五段或候选七段相对路径（候选第五段为 `patches`），用 `/` 分隔，各段非空、非 `.`/`..`、不含反斜杠，不先归一化后接受。非规范参数退出 2，项目根无效退出 1；文件缺失/非普通/不可读/非 UTF-8、实际路径越界、解析层级错误或符号链接失败（含循环）退出 4 并说明未检查。项目根可解析真实路径；输入及实际目标都须是项目内同类规范规格，主规格与候选不能通过符号链接互相冒充。允许指向另一同类规范规格的符号链接，报告输入相对路径、统计真实目标，不额外读取其他文件。

## Portable Document Paths

共享文档与交接命令修改后，检查本次影响的文件。以下从目标项目根执行，`MINGSPEC_ROOT` 须先由项目安装配置或当前 Skill 的真实安装位置取得；使用方不照抄维护者的产品路径。

```sh
python3 "$MINGSPEC_ROOT/scripts/check_documents.py" . --check paths --files AGENTS.md docs/setup.md
```

将 `--files` 后的示例替换为实际项目相对 Markdown 文件；省略该选项扫描根内全部 Markdown。`--check documents` 是原默认模式（本地链接、锚点、英文标题）；`paths` 单独检查正文、行内与围栏代码中的个人路径及活动绝对链接，不检查相对链接目标可用性或标题；`all` 合并两项。缺失、越界、非 Markdown 输入及 paths/all 空扫描失败；0 为所选检查通过，1 为发现问题或读取失败，2 为参数错误。检查只读，不联网或执行示例命令。

路径模式识别 Linux/macOS/WSL 用户目录、root 家目录、Windows 盘符路径、UNC 及 file URI，包含 URL 编码和 JSON 中的反斜杠；非 file 的协议 URL（如 HTTP(S)、SSH）、相对路径、环境变量及中性安装占位符不因个人路径模式报错。它不是完整 shell 分析器，也不证明未命中的系统路径、动态拼接、外部资料或本机安装可跨机使用。

已核实的历史片段可在代码围栏外以独占一行的 `<!-- mingspec:historical-paths begin: 原因 -->` 和 `<!-- mingspec:historical-paths end -->` 包围；保持原文，报告保留的历史路径行数。缺少原因、嵌套、未闭合或孤立结束均失败。豁免不覆盖活动 Markdown 绝对链接，不应包住当前操作指引；历史标记真实性由语义审查确认。详细规则见 [Portable Shared Paths](skills/ming-spec/references/shared-boundaries.md#portable-shared-paths)。
