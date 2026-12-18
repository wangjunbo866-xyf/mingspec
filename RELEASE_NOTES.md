# mingspec 0.2.0

本版将 Ming Index 纳入完整产品包，四个 Skill、CLI 与插件共用 [plugin.json](plugin.json) 中的版本。旧版记录保留在下方。

## Highlights

- 按关键词或 ID 检索现行规则、Patch、任务和经验，取得原文位置。可先只读查询，再按项目启用本地 SQLite 增量索引。
- 从任务追查前置、规则和验收依据，或从规则和验收条件追查下游任务。兼容多种历史文件表，遇到无法确定的关联时保留待核行。
- 将单个项目导出为离线 HTML，浏览业务域、任务依赖、验收条件及影响记录。可直接使用[启用与预览提示词](USAGE.md#ming-index-prompts)。

## Upgrade

按[安装说明](USAGE.md#installation-details)整体升级，保留隐藏目录中的插件清单、全部 Python 模块和 `scripts/preview/`。CLI 需要 Python 3.9+，Ming Index 还需要标准库 `sqlite3`。用 `python3 -B scripts/mingspec --version` 核对安装。

已有项目沿用原索引配置。旧 AC 影响查询若提示 `SNAPSHOT_CHANGED`，请核对源文件后去掉旧快照重查，重新生成离线页。缓存与页面包含项目内容，请按项目权限保管。影响分析依据文档声明，实际代码调用与验收仍需核实。

## Compatibility

本次验证范围为 Linux 和 Chromium 离线预览。原生 Windows、macOS 和桌面插件安装流程未验证。归档校验方法见[包完整性](#package-integrity)。

---

# mingspec 0.2.0-beta.1

2026-11-12，预发布版。适合试用与反馈，尚未作为稳定版发布。

## Main Branch Update

2026-11-13，main 分支同步本次规范化的公开产品文件，沿用现有公开提交历史。此更新不重发 v0.2.0-beta.1，也不替换原标签或 Release 附件。

- 公开 Skill 与 references 自足，保持初始化模板；内部规格、内部 AGENTS/CONTEXT 和开发历史不随公开仓库同步。
- 工作流分为小修、标准变更、跨模块或高风险的完整流程；收尾独立阅读与最终差异检查默认合并为一次。
- 同步当前任务检查兼容处理、文档路径检查及回归；退出已无用途的旧 onboard 导航。
- 在此公开副本的 WSL/Linux、Python 3.12.3 环境运行 49 项回归，全部通过；26 篇 Markdown 的本地链接、锚点与英文标题检查通过，3 个外链未联网验证。更新 SHA256SUMS 以匹配当前 main 文件。

本次没有重新验证宿主发现、桌面安装、跨平台或真实业务交付。下方版本介绍和 Validation 保留原 beta 发布时的范围；原 Release 附件仍使用各自随包校验值。

## Included

- Ming Spec、Ming Tickets、Ming Archive 和 Ming Runbook 四个 Skill，包含相邻参考、模板与宿主选择元数据。
- Python CLI：`init` 创建缺失空框架，`tasks` 只读检查任务声明，`spec-size` 提醒主规格篇幅。
- 完整模板、公开使用说明、插件清单和回归测试；采用 [Apache License 2.0](LICENSE)。

CLI 入口为 `scripts/mingspec`；沿用旧 `bin/mingspec` 路径的调用需要更新。包标识为 `0.2.0-beta.1`，插件清单保持三段版本 `0.2.0`；各 Skill 方法版本以正文为准。这些编号分别标识包、插件和方法，清单数字不表示稳定发布。

## Validation

以下记录对应 2026-11-12 原 v0.2.0-beta.1 发布包，不是当前 main 的重跑结果。在 WSL/Linux、Python 3.12.3 下，对该包完成以下验证：

- 随包提供的 36 项回归全部通过，覆盖初始化、任务检查、篇幅提醒、插件资源和文档检查器。
- 23 篇公开 Markdown 文档的本地链接、锚点与英文标题检查通过。
- 在含中文和空格路径的临时项目中，验证初始化保留已有文件、重复执行，以及三个 CLI 入口的实际文件效果；公开任务示例原样运行通过，任务和篇幅检查保持只读。
- 四个 Skill 完成显式加载的隔离受控试用：Runbook 保留原文及关键约束；Spec 只写候选、不自动创建任务；Tickets 生成任务并实际检查；Archive 在缺少交付依据时拒绝吸收，只读查询前后文件一致。
- 公开说明完成独立规格与规范审查；审查发现的一处超出 CLI 实际能力的说明已修正并复核。

这些结果适用于本包及上述输入。四 Skill 试用未包含业务实施、验收后的主规格吸收或复杂迁移；不是宿主自动发现、安装或自然语言选择的端到端验证。

## Known Limits

- 已有测试不能证明目标项目的真实业务已实现或通过验收。
- Skill 依赖宿主加载与遵循指引；本包不提供后台监听、执行调度或跨会话守护。
- Windows 原生、macOS、最低 Python 3.9 尚未验证；当前验证环境为 WSL/Linux、Python 3.12.3。
- 真实桌面插件安装、升级、卸载、自然语言自动选择以及跨宿主兼容尚未验证。符号链接和元数据检查不能替代这些验证。
- 这是源码与 Skill 资源包，不是独立可执行安装器。ZIP 解压工具可能不保留可执行权限；可使用 `python3 -B scripts/mingspec`。

## Package Integrity

完整解压后保留隐藏的 `.agents/`、`templates/mingspec/` 和所有共享资源。产品运行不需要维护者的内部规格或 Git 历史。

包内 `SHA256SUMS` 列出除自身外的所有文件；在产品根运行 `sha256sum -c SHA256SUMS` 检查。ZIP 与 tar.gz 的校验值另附在压缩包旁。校验值用于比较内容，不是签名或来源认证。
