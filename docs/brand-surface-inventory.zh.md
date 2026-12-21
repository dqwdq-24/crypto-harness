---
description: "经审计的 Crypto Harness 用户可见品牌表面、经审查的残留提及、替换策略、资源落点与审计允许列表依据。"
---

# Crypto Harness 品牌表面清单

[English](brand-surface-inventory.md) | 中文

## 概述

本文档梳理承载产品身份的用户可见文件，并记录当前代码树中剩余的旧品牌提及。它覆盖 CLI 输出、Web 元数据、Client UI 文案、面向模型的插件管理器描述、用户文档与包元数据。[`scripts/brand-surfaces.baseline.json`](../scripts/brand-surfaces.baseline.json) 中的已审查基线记录了 3,662 个已扫描表面文件里的 93 处非允许列表提及，另有 74 个候选文件被允许。CLI、Web、Client UI、模型工具描述、用户文档、已修改的核心提示词源码与包元数据均使用 Crypto Harness 身份；剩余提及来自兼容路径、Desktop 持有的元数据或保留的提供商集成。

## 目录

- [审计范围与分类](#audit-scope-and-categories)
- [旧品牌规则与豁免](#legacy-rules-and-exemptions)
- [经审查的残留提及](#reviewed-residual-mentions)
- [替换策略](#replacement-strategy)
- [品牌资源与 token 落点](#brand-assets-and-token-landing-points)
- [运行审计](#operating-the-audit)

-----

<a id="audit-scope-and-categories"></a>
## 审计范围与分类

扫描器通过 Git 发现已跟踪及未忽略的文件，将每个文件归入一个类别，并在读取内容前应用显式路径允许项。源文件只解析字符串字面量、模板文本与 JSX 文本，因此导入、声明和注释不计作渲染文案。JSON 文件检查字符串值；包 manifest 只检查描述、显示名、标题、关键词和可执行命令名。Markdown、HTML、SVG、YAML 与其余文本文件按可见文本扫描，并遮蔽 CSS 与 HTML 注释。

| 分类 | 扫描路径 | 覆盖内容 | 替换负责阶段 | 当前基线 |
|---|---|---|---|---|
| `cli-source` | `apps/cli/src/**` | 帮助文本、用法示例、诊断、日志与 profile 模板文本 | Phase 2 | 12 个文件中 0 个，共 0 处提及 |
| `web-app` | `apps/web/index.html`、`apps/web/public/**`、`apps/web/src/**` | HTML 标题与 meta 标签、Web manifest、公共图标、Web 入口文案 | Phase 3 | 8 个文件中 0 个，共 0 处提及 |
| `client-ui` | `packages/client/*/src/**`、`packages/client/*/locale/**`、`packages/client/*/locales/**` | 本地化 UI 字典、React 文案、可见 CSS 内容 | Phase 3 | 2,290 个文件中 0 个，共 0 处提及 |
| `model-tool-descriptions` | `packages/boot/plugin-manager/src/tools.ts` | 面向模型的工具描述与下一步指引 | Phase 2 | 1 个文件中 0 个，共 0 处提及 |
| `user-docs` | 根目录 `README*.md`、包 README 配对、`docs/user/**`、生成的 CLI/tool 目录、排除测试与生成物的 website 源码 | 产品名、命令示例、配置路径、提供商指南 | Phase 5 | 908 个文件中 32 个，共 111 处提及 |
| `package-metadata` | `apps/*/package.json`、`packages/*/*/package.json` 的可见字段 | 包描述、显示名、关键词与可执行命令名 | Phases 2 与 3 | 432 个文件中 2 个，共 2 处提及 |

`@deepseek-ai/*` 下的内部 npm 名称、仓库与依赖元数据、Cordis 配置键、`engines.dsh` 与 `dsh.bundle` 等协议字段，以及内部 `DSH_*` 环境标识符不属于替换范围。它们是实现标识符，而不是产品文案。

-----

<a id="legacy-rules-and-exemptions"></a>
## 旧品牌规则与豁免

[`scripts/verify-brand-surfaces.ts`](../scripts/verify-brand-surfaces.ts) 报告六类旧品牌规则。匹配前会先遮蔽技术上下文，因此内部包标识符、提供商变量、提供商端点与上游归属不会成为发现项。

| 规则 | 报告内容 | 窄豁免 |
|---|---|---|
| `deepseek-harness` | 可见文案中的 `DeepSeek Harness` | 精确的 `built on DeepSeek Harness` 归属声明与上游仓库链接 |
| `deepseek` | 人类可读的 `DeepSeek` 产品文案或账号文案 | `@deepseek-ai/*` 包标识符、`DEEPSEEK_*` 提供商变量、`deepseek.com` 提供商端点与允许列表中的提供商包 |
| `legacy-dsh-label` | 作为产品名显示的独立大写 `DSH` | 内部 `DSH_*` 环境标识符以及包或协议标识符 |
| `legacy-cli-command` | 作为命令使用的独立小写 `dsh` | 包名、带点配置字段、带连字符标识符与 `dsh-resource://` 地址 |
| `legacy-cli-path` | 显示的 `~/.dsh`、`$HOME/.dsh` 或 `.dsh-created-plugins` 路径 | 无；兼容与 Desktop 清理文档会把旧路径记录为经审查的基线残留 |
| `legacy-env-display` | 显示的 `$DSH_*` 或 `%DSH_*%` shell 变量 | 无；技术配置中的原始 `DSH_*` 标识符仍会被遮蔽，Python 运行时文档把其当前旧主目录变量记录为残留 |

路径允许项按文件限定，并在 `BRAND_SURFACE_ALLOWLIST` 中说明依据。`LICENSE` 与 `THIRD_PARTY_NOTICES.md` 保留上游版权与归属。`.agents/notes/archived/**` 是冻结历史。测试目录、fixture、测试数据、快照、编译输出与生成的网站输出不属于产品文案。两个清单文件将旧品牌词作为审计数据列出。精确路径允许项覆盖保留的 DeepSeek 模型、API、账号、搜索、语音与对话导入提供商文档和包 manifest；上游 powered-by-DSH 署名徽章包；上游 reminder 协议格式；上游许可证归属；可选择网页搜索提供商标签；以及不参与渲染的上游素材出处。这些文件中的产品文案使用 Crypto Harness，只有提供商名称保留。

审计不会自动向基线添加条目。基线是经审查的清单，只能在变更移除旧提及后通过 `--prune` 缩小；审查者会拒绝用来隐藏当前产品文案的新允许项。

-----

<a id="reviewed-residual-mentions"></a>
## 经审查的残留提及

93 处基线条目是经审查的残留，而不是未替换的产品品牌。CLI 源码、Web 元数据、Client UI、模型工具描述、生成的 CLI 帮助、已修改的核心提示词源码与工具目录均没有非允许列表提及。

| 残留分组 | 关键文件 | 保留原因 |
|---|---|---|
| CLI 兼容别名与回退 | `README.md`、`README.zh.md`、`apps/cli/package.json` | `dsh` 仍为受支持的兼容可执行文件，README 说明旧 `~/.dsh` 回退。 |
| Desktop 持有的元数据与文档 | `apps/desktop/package.json`、`docs/user/guide/desktop-uninstall-cleanup.*`、`docs/user/guide/computer-use-mcp.*` | Desktop 打包与元数据由 Desktop 团队负责；指南与菜单标签匹配当前 Desktop 构建。见 [桌面端品牌对接](desktop-brand-handoff.zh.md)。 |
| Computer Use 辅助程序名 | `docs/user/guide/computer-use.*`、`packages/computer-use/cua-macos/README.md`、`packages/computer-use/cua-mcp/README.md`、`packages/computer-use/app-cast/README.md` | 带签名的辅助程序应用与 macOS 权限条目在代码中仍名为 `DSH Computer Use`。 |
| 技术 manifest 键 | `docs/user/develop/basic/publish.*`、`docs/user/guide/plugin-market.*`、`packages/util/package-manifest/README.md`、`packages/bundle/base/README.md` | JSON 与 YAML 示例记录 `dsh` manifest 键；它是协议标识符，不属于产品文案。 |
| Python SDK 运行时 | `docs/user/guide/python-sdk.*` | Python 运行时 wheel 仍安装 `dsh` 并要求 `DSH_HOME`；指南对该运行时仍然准确。 |
| 保留的上游提供商与归属引用 | `BRAND_SURFACE_ALLOWLIST` 列出的提供商 README 与 manifest | DeepSeek 表示可选的上游提供商、账号、搜索、语音或署名素材；产品文案使用 Crypto Harness。 |

-----

<a id="replacement-strategy"></a>
## 替换策略

消费方从 [`@deepseek-ai/dsh-brand-config`](../packages/util/brand-config/README.zh.md) 导入 `BRAND`，并使用 `displayName`、`shortName`、`shortCode`、`cliName`、`envPrefix`、`homeDirName`、`workspacePluginDirName`、`positioning`、`palette` 与 `assets` 作为替换文案的唯一来源。`legacy*` 字段用于兼容读取与迁移提示。

Phase 2 使用 `BRAND.cliName`、`BRAND.displayName` 与 `BRAND.envPrefix` 替换 CLI 帮助、诊断、可执行文件元数据与面向模型的插件管理器文案。它保留 `dsh` 作为兼容命令，并在集中化兼容层后读取 `DSH_*`。

Phase 3 替换 Web 标题、manifest 字段、图标、Client locale 文案与主题 token。它读取 `BRAND` 与 `assets/brand`，不再重复颜色、名称或路径。工作区插件目录使用 `BRAND.workspacePluginDirName`，同时迁移代码继续可读现有 `.dsh-created-plugins` 数据。

Phase 5 更新用户文档、包 README 与 website 源码。产品名和命令变为 Crypto Harness 与 `crypto-harness`；命令说明只在用户需要迁移指引时保留兼容别名。MIT 归属与获准的 `built on DeepSeek Harness` 声明保持不变。

Phase 7 使用提供方无关的认证流程替换 DeepSeek 账号引导与登录表面。DeepSeek 模型和搜索提供商仍可选择，其技术包、环境变量、端点与归属引用继续获准。

每个阶段在编辑后运行 `pnpm run verify-brand-surfaces`，并用 `--prune` 移除已解决的基线条目。当前基线保留上述 93 处经审查的残留；它们存在时 `pnpm run verify-brand-surfaces --strict` 会报告它们，后续代码、Desktop 与 Python 运行时改动可以移除它们。

-----

<a id="brand-assets-and-token-landing-points"></a>
## 品牌资源与 token 落点

规范标志源为 `assets/crypto-logo-white.jpg`；早期像素 PNG 仍保留在 `assets/` 中未改动，但不再用于界面品牌。`scripts/derive-brand-assets.py` 校验 JPG 的 SHA-256 摘要、裁剪居中的环形标志并保留少量边距，再使用平滑 LANCZOS 缩放和白色标志背景把派生文件写入 `assets/brand`。

| 派生资源 | 尺寸 | 职责 |
|---|---|---|
| `assets/brand/mark.png` | 512 × 512 | 由 `crypto-logo-white.jpg` 裁剪的标志，用于品牌展示位与后续 Desktop 复用 |
| `assets/brand/favicon-32.png`、`assets/brand/favicon-48.png` | 32 × 32、48 × 48 | 由裁剪标志派生的浏览器 favicon |
| `assets/brand/icon-192.png`、`assets/brand/icon-512.png`、`assets/brand/apple-touch-icon.png` | 192 × 192、512 × 512、180 × 180 | 由裁剪标志派生的方形应用图标 |
| `assets/brand/icon-maskable-512.png` | 512 × 512 | 把裁剪标志置于深色标志背景安全区中央的 maskable 图标 |

运行期调色板位于 `BRAND.palette`：`darkBackground`（#181A1C）、`primaryBlue`（#7EA0DD）、`lightBlueStart`（#91B2E8）、`lightBlueEnd`（#D3E1FD）、`logoGrayLight`（#B9B9B9）与 `logoGrayDark`（#757575）。Phase 3 将这些值映射到 `packages/client/ui-theme`、`packages/client/ui-brand-official`、`apps/web/index.html` 与 `apps/web/public/manifest.webmanifest`；Desktop 按[桌面端品牌对接](desktop-brand-handoff.zh.md)复用同一包与资源路径。

生成器从栅格图 `crypto-logo-white.jpg` 派生全部资源；Web 代码把 48px favicon 包装进 SVG 容器以保持链接一致。使用 `python3 scripts/derive-brand-assets.py` 重新生成，并用 `python3 scripts/derive-brand-assets.py --check` 校验。

-----

<a id="operating-the-audit"></a>
## 运行审计

`pnpm run verify-brand-surfaces` 是基于基线的检查，也运行在共享 hygiene 与静态 CI 聚合中。它打印扫描文件总数、按类别与规则的计数，以及已记录、新增和陈旧的基线计数。出现没有基线条目的新增非允许列表提及时，它以非零状态退出。

`pnpm run verify-brand-surfaces --report` 打印每处当前非允许列表提及的文件、行号、规则与摘录。`pnpm run verify-brand-surfaces --strict` 在任何非允许列表提及仍存在时都以非零状态退出，无论基线是否记录。`pnpm run verify-brand-surfaces --prune` 只在检查未发现新增提及后重写基线并移除陈旧条目。

扫描与允许列表测试使用 `pnpm exec vitest run scripts/verify-brand-surfaces.spec.ts packages/util/brand-config/tests/brand-config.spec.ts` 运行。
