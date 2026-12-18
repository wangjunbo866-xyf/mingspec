# Run Task Checks

## When to Run

- Ming Tickets：生成或更新 tasks.md 后运行，再交接任务。
- 执行者：回写任务状态后运行，实际结果留原任务/证据；Ming Tickets 交接时提供本步骤和实际命令。
- Ming Archive：准备吸收或只读查询含 tasks.md 的 Patch 时，先运行检查；没有任务文件时记录不适用，继续原有验收与独立审查核对，保持文件集合。只读查询保持项目不变，结果只在答复报告。

## Resolve and Execute

1. 解析正在使用的 SKILL.md 的符号链接真实路径，从 skills/<skill>/ 上溯到完整产品根；读取明确目标的项目根和 Patch 位置。分别确定产品根与目标项目根，命令始终使用该 Skill 所属产品版本。
2. 以目标项目根为 cwd，优先使用项目已配置的 CLI 入口（如 `./.local/bin/mingspec`）；否则从项目安装配置或本次 Skill 发现结果取得 `MINGSPEC_ROOT`，确认它是完整产品目录，再执行以下命令。配置缺失时报告具体安装前提，不写入作者个人目录作为默认值：

```sh
python3 "${MINGSPEC_ROOT:?set MINGSPEC_ROOT from project installation}/scripts/mingspec" tasks --root . --patch "mingspec/specs/<domain>/<module>/patches/<patch-id>"
```

3. 读取退出码与完整诊断。将实际命令、cwd、退出码、结果/未检查部分优先记录在本次允许写入的 tasks 或已有证据文件；单独创建证据文件须满足 [Preserve Materials](../../ming-spec/references/shared-boundaries.md#preserve-materials) 的必要条件。只读时仅在答复报告。共享交接命令按 [Portable Shared Paths](../../ming-spec/references/shared-boundaries.md#portable-shared-paths)提供项目入口或运行时配置方法；原始绝对命令只留有时点的历史记录，不能用“接手者自行替换”代替可迁移用法。

| 结果 | 处置 |
| --- | --- |
| 0 | 当前声明检查通过；继续核对业务验收、任务完成证据、结果适用性与独立审查 |
| 3 | 已知违规；按诊断定位任务/引用，在已有授权内修正后重跑，禁止降低状态或伪造引用绕过 |
| 4 | 来源缺失、越界或格式不支持；保留旧任务，报告未检查部分；已知违规也须保留 |
| 1 / 2 | 运行失败 / 参数错误；保留真实错误，修正环境或调用参数后重跑 |
| 未运行 | Python 3.9+ 或该产品 CLI 不可用、执行受限；明确原因，保留未运行状态；安装须有对应授权 |

非零或未运行时暂停依赖该检查的交接/吸收，报告任务及缺口，独立且有据的工作可继续。保留已有语义核对，命令通过仅以实际调用结果为据。命令只核对当前声明；状态历史、真实完成和证据真实性另行核对，吸收沿原门槛。

## Write Compatible Tasks

新建任务用[任务模板](../assets/tasks.md)：文件开头声明 `format: mingspec-tasks-v1`，每项用 `## <Task-ID> <Title>`；二级标题只用于任务。五字段各一次：state 为 pending/in_progress/completed/needs_recheck/retired；其他四项为单行 JSON 数组，无项用 `[]`。rules、acs、questions 至少一项非空。交付、边界、验证和实际结果继续放正文；状态/依赖/引用只维护这一组字段。

任务 ID 支持 ASCII 字母开头的字母/数字/下划线/连字符，也支持纯数字、点分数字（如 `1`、`1.1`）；AC ID 仅支持前一种字母格式，例如 `AC-1`。blocked_by 只声明整项完成依赖，等待某项部分成果的条件留正文，保持原并行边界。

blocked_by 用同文件 ID 或 `relative/tasks.md#ID`；rules/acs 用 `relative/spec.md#ID`；questions 每项为 `["问题位置#锚点", "判据位置#锚点"]`，同段可指同一锚点。路径从承载文档定位，解析后须在目标项目根内。规则/问题锚点支持显式 HTML id/name 与 ATX 标题。AC ID 来自 `### Acceptance` 或旧五章 `## 3. Behavior and Acceptance` 内的简单单行 ID 表格；首列可有一个空的 HTML 锚点再接 ID，AC 定义限上述区域。采用者应从实际 SPEC 填入定位，删除模板占位符；定义缺失或格式不支持时交回 Ming Spec，业务条件保持原有效约定。

上述区域也支持首列表头为 `ID / 状态` 的单行表格。首格如 `AC-2 / 未运行`，只引用 `spec.md#AC-2`。空锚点仍可置于 ID 前。锚点与 AC ID 分开计数，同行同名只定义一条 AC。只允许一个分隔斜线和非空状态，检查器只定位 ID，不解释状态。同一 ID 跨两类表重复也有歧义。其他复杂表格保留原文，在交接中列出实际章节、行标识和未核内容，别用相邻锚点冒充 AC。

旧自由版式、复杂表格或不兼容 Patch 状态可能返回 4 或 3，按实际诊断处理。查询不改写。仅在获准转换时，先保全可取回原件，再逐项对照原编号、正文、条件、依赖、入链和历史结果。优先沿用可取回的原版本，避免在现行任务里再维护一份副本。缺来源或改写权限时说明具体缺口。转换限获准文件，禁止为消除错误将 completed 降成 pending。

转换前查还有谁读取旧格式。若有进度统计、归档等使用方，比较它们在转换前后识别的任务及状态。旧工具只认复选框时，零项不代表全部完成。无法兼容或未实测时，交接具体影响和仍需核对的入口，不并列维护两套状态。若用户要求同时兼容而两者冲突，保留原件，先说明冲突。

### Patch State

普通 Patch 同目录 `spec.md` 的 frontmatter 必须恰有一个 `status`，合法值为 `draft`、`ready`、`implemented`、`accepted`、`absorbed`、`retired`。缺失、重复或非法状态报告违规（3；混合诊断仍按实际结果处理）。这与 tasks 中的五种 `state` 分开，例如 `completed` 是任务状态，Patch 的 `status` 须从上述六值选择。

状态按实际候选及交付依据填写，实施、验收和吸收须分别核对证据；禁止为消除诊断降级或伪造状态。显式 `legacy_spec` 且无同目录 `spec.md` 时，历史来源可不声明 status，具体 NOTE 与失败分支按 [Historical Specification Sources](#historical-specification-sources)处理，普通 Patch 仍须 status。

### Frontmatter Syntax

tasks.md 及其规格来源的 frontmatter 使用以下受限单行格式：开头与结尾各用独占行 `---`；字段为 `key: value`，键以 ASCII 字母开头，后续仅字母、数字、下划线或连字符。值为单行标量，不含 `[`、`]`、`{`、`}`、单引号、双引号、`|` 或 `>`，引号和转义语法均不受支持。

值去掉首尾空白后完整匹配 format/status；其中冒号和 `#` 均按普通字符读取。缺少闭合围栏或出现不支持的头部行报告未检查（4），同时保留其他可判定违规。此限制只针对文件头部；任务正文的 blocked_by、rules、acs、questions 仍使用前述单行 JSON 数组。

| 头部行示例 | 实际含义与诊断 |
| --- | --- |
| `format: mingspec-tasks-v1` | tasks 的格式声明 |
| `status: ready` | 普通 Patch 的合法状态词；不证明实际就绪 |
| `status: "ready"` | 引号不受支持，报告格式缺口（4），还可能报告缺失合法状态（3） |
| `status: ready # confirmed` | 值为完整的 `ready # confirmed`，不是注释，报告非法 Patch 状态（3） |

说明或核对备注放正文，format/status 值仅填写规定词。迁移旧文件仍沿上文授权与原文保全边界，转换限获准文件。

### Historical Specification Sources

旧 Patch 沿用 proposal/design 且同目录没有 spec.md 时，在 tasks frontmatter 显式填写 `legacy_spec: proposal.md`（或实际历史 Markdown 相对路径）。检查器仅读取明确来源及任务引用，保持项目文件原样；现存 spec.md 与该声明冲突时返回 3。

历史来源未声明 status 时，输出 NOTE 明示“历史来源未声明 Patch 状态”，检查任务状态、依赖与引用。历史 Patch 状态仍为未知；已声明的非法/重复 status 仍失败。来源缺失、空白、不可读或越界返回 4；非 Markdown、绝对地址、任务自身或其别名作为来源返回 3。默认仍检查同目录 spec.md，旧文件仅在明确转换授权下使用此分支。
