# Crypto Harness 品牌改造报告

[English](crypto-harness-rebrand-report.md) | 中文

## 范围与架构

Crypto Harness 是团队的密码分析智能体 harness。本报告收尾 [`PLAN.md`](../PLAN.md) 中规划的品牌改造与能力接入工作，并记录最终 Web 回归证据。范围涵盖 Harness Web 目标、可扩展的认证与 API 管理接缝、密码分析插件包、公开文档和兼容层。Desktop 打包仍由 Desktop 团队负责。

产品保留三个分别归属的模块：Harness 负责浏览器会话、模型选择、模型请求与临时 Host 凭据使用；API 管理平台负责注册、额度购买、网关 URL、API 密钥、过期和吊销；chat 集成位于本仓库之外，不读取 Harness Cookie 或已存模型密钥。保留的模型提供商、内部 npm scope、协议字段和其他实现标识继续保持兼容。

Web 目标以云端 Harness profile 运行，并由浏览器访问。[`@deepseek-ai/dsh-brand-config`](../packages/util/brand-config/README.zh.md) 是公开名称、命令、颜色、主目录兼容和品牌素材的共享来源。CLI、Web 外壳、Client 插件、文档、审计脚本、认证插件和密码分析包消费这些值或其生成产物。

## 已完成阶段

| 阶段 | 完成结果 |
|---|---|
| 0 | 带历史克隆上游仓库，建立基线，在 [`BRAND.md`](../BRAND.md) 记录品牌决策，并创建品牌改造工作分支。 |
| 1 | 集中品牌常量，派生并校验提供的标志素材，增加表面审计与基线，并记录经审查的清单。 |
| 2 | 增加 `crypto-harness` 可执行文件，保留带提示的旧兼容别名，集中新前缀优先的环境与主目录兼容，并替换 CLI 和模型工具文案。 |
| 3 | 应用 Web 标题、manifest、favicon、PWA 图标、侧栏标识与名称、欢迎纹样、主题色板、八种语言 Client 文案和显式默认产品隔离控制。 |
| 4 | 保持 Desktop 打包与签名不变，并交付可复用共享常量、素材和 [`Desktop 品牌对接`](desktop-brand-handoff.zh.md)。 |
| 5 | 更新根目录与包文档、网站导航与元数据、生成目录、双语配对和页面清单，同时保留上游许可与归属。 |
| 6 | 增加 `skill-cryptanalysis`、`tool-cryptanalysis-local` 与 `bundle-cryptanalysis`，包含占位内容、校验配置、审批、沙箱、有界进程执行、测试和集成指南。 |
| 7 | 增加 `crypto-auth`、`llm-crypto-platform` 与 `ui-crypto-auth`，提供 `local`、`mock`、`external` 模式、签名 Cookie、凭据生命周期、模型授权、登录 UI、账号摘要和集成文档。 |
| 8 | 修复全部四类已知最终校验失败，清理过时 typed-error 基线，修正仅由浏览器暴露的 mock 登录和 Remote 流缺陷，运行最终回归检查，并捕获明暗本地与 mock Web 证据。 |

## 关键包、命令与模式

| 领域 | 公开包或命令 | 作用 |
|---|---|---|
| 品牌 | `@deepseek-ai/dsh-brand-config`、`assets/brand/` | 共享显示名、CLI 名称、兼容字段、色板和派生栅格素材。 |
| CLI | `crypto-harness`；旧兼容别名 | 启动 profile、管理插件、检查配置，并报告帮助与启动诊断。该别名继续工作并打印一次弃用提示。 |
| Web | `apps/web/public/`、`ui-brand-official`、`ui-theme` | 提供元数据、图标、品牌槽位、欢迎纹样和明暗语义主题 token。 |
| 认证 | `@deepseek-ai/dsh-crypto-auth`、`@deepseek-ai/dsh-client-ui-crypto-auth` | 提供浏览器登录、带 `HttpOnly` 的已签名会话、适配器调用、公开状态、账号 UI、刷新和退出。 |
| 模型桥接 | `@deepseek-ai/dsh-llm-crypto-platform` | 通过已登录平台凭据授权模型调用，明确报告缺失、过期、拒绝或额度耗尽状态，且不回退。 |
| 密码分析 | `@deepseek-ai/dsh-skill-cryptanalysis`、`@deepseek-ai/dsh-tool-cryptanalysis-local`、`@deepseek-ai/dsh-bundle-cryptanalysis` | 加载可替换技能，并通过共享工具、审批、沙箱和子进程服务暴露配置的本地命令。 |
| 文档 | [`brand-surface-inventory.zh.md`](brand-surface-inventory.zh.md)、[`crypto-auth.zh.md`](subsystems/crypto-auth.zh.md)、[`cryptanalysis.zh.md`](subsystems/cryptanalysis.zh.md) | 分别拥有审计表面清单、认证约定和密码分析子系统参考。 |

CLI 保留 `local`、`mock` 和 `external` 三种认证模式。`local` 是默认 Web 组合，保留启动令牌准入；`mock` 使用确定性值运行生产 Cookie、CSRF、会话、凭据、连接、刷新和退出流程；`external` 要求已挂载适配器，并在缺失时明确失败。`CRYPTO_HOME` 优先于旧主目录变量，当前默认主目录为 `~/.crypto-harness`，并可只读回退到既有旧数据。

## 品牌素材与主题

当前规范标志源为 `assets/crypto-logo-white.jpg`；早期像素 PNG 输入仍保留在 `assets/` 中，但不再用于界面品牌。[`derive-brand-assets.py`](../scripts/derive-brand-assets.py) 校验 JPG 摘要，并在 `assets/brand/` 下生成标识、favicon、Apple touch icon、普通 PWA 图标与 maskable PWA 图标。侧栏与欢迎主视觉渲染环形标志，空白首页仅保留无字标图片的装饰网格。

| Token | 值 | 用途 |
|---|---|---|
| 深色背景 | `#181A1C` | 主要深色画布与字标背景 |
| 浅色背景 | `#F6F8FC` | 冷蓝灰系的中性浅色画布 |
| 主蓝色 | `#7EA0DD` | 主要强调色与登录操作 |
| 浅蓝范围 | `#91B2E8` 至 `#D3E1FD` | 渐变高光与品牌细节 |
| 标识灰色 | `#B9B9B9`、`#757575` | 浅色与深色标志处理 |

浏览器冒烟在渲染文档上观察到这些确切的 token 值、`#181A1C` 活动深色画布和 `#F6F8FC` 活动浅色画布。

## 验证证据

所有仓库命令均在 `/home/xuanzhi/code/crypto-harness` 下，使用提供的 Node 工具链与 pnpm 入口运行。时间来自本阶段最终记录的墙钟秒数。

| 命令 | 结果 | 时间 |
|---|---|---|
| `$PNPM run typecheck` | 通过：5 个校验 | 13.58 s |
| `$PNPM run build:artifacts` | 通过：8 个校验，包含 Web 构建 | 19.97 s |
| `$PNPM run build:check` | 通过：2 个聚合检查 | 7.90 s |
| `node --import tsx/esm scripts/run-oxlint.ts .` | 通过：全仓库 | 70.18 s |
| `$PNPM run verify-brand-surfaces` | 通过：0 个新增提及 | 1.79 s |
| `$PNPM run test:docs` | 通过：22 个校验 | 11.43 s |
| `$PNPM run verify-translation-pairing` | 通过：包含在 22 个校验中，并另外显式重跑 | 聚合中 11.09 s |
| `$PNPM run verify-md-links` | 通过：包含在 22 个校验中，并另外显式重跑 | 聚合中 10.11 s |
| `$PNPM run verify-md-wrap` | 通过：包含在 22 个校验中，并另外显式重跑 | 聚合中 9.81 s |
| `$PNPM run verify-doc-budgets` | 通过：包含在 22 个校验中，并另外显式重跑 | 聚合中 0.76 s |
| `$PNPM run verify-typed-errors` | 通过：没有未接受的内建错误；4,380 条已记录旧用法 | 2.80 s |
| `$PNPM run verify-package-paths` | 通过：检查 8,777 个文件 | 0.85 s |
| `$PNPM run verify-runtime-closure` | 通过：5 个预设、206 个工作区包 | 0.47 s |
| `$PNPM run verify-subsystem-pages` | 通过：58 个组，53 个已链接，5 个豁免 | 0.56 s |
| `$PNPM run verify-client-ui-i18n` | 通过：1,630 个 Client UI 文件 | 1.54 s |
| `$PNPM run verify-export-jsdoc` | 通过 | 4.86 s |
| `$PNPM run verify-no-unknown-casts` | 通过：没有新增断言 | 7.85 s |
| `$PNPM run verify-client-packages` | 通过：83 个 Client 包 | 10.71 s |
| `$PNPM run verify-package-dependencies` | 通过：121 个包 | 8.19 s |
| `$PNPM run verify-package-meta` | 通过 | 1.77 s |
| `$PNPM run verify-config-catalog` | 通过：3 个产物为最新 | 2.04 s |
| `$PNPM run verify-cordis-catalog` | 通过：143 个文件或区域为最新 | 10.49 s |
| `$PNPM run verify-cli-help` | 通过：9 个帮助页面 | 2.94 s |
| `$PNPM run verify-tool-catalog` | 通过 | 1.65 s |
| `$PNPM run verify-plugin-packages` | 通过 | 1.83 s |
| `$PNPM run verify-tsconfig-paths` | 通过 | 0.59 s |
| `git diff --check` | 通过 | 最终编辑后检查 |

定向 Vitest 运行覆盖已改行为，但不声明完整单元或快照套件通过：

| 套件 | 文件 | 测试 | 时间 |
|---|---:|---:|---:|
| Crypto 认证、Crypto Platform LLM、Crypto 账号 UI 和 Web 应用包测试 | 18 | 114 通过 | 3.81 s |
| 密码分析技能、命令适配器和组合包测试 | 3 | 18 通过 | 2.04 s |
| CLI 参数/插件/profile 启动、主目录路径、app-boot 错误和官方安装目标 | 8 | 260 通过 | 1.39 s |
| 品牌审计与 brand-config 测试 | 2 | 15 通过 | 1.01 s |
| 受影响的 Client locale、theme、brand、settings、model selection、conversation、entry、plugin-manager 与 recommendation 套件 | 129 | 2,370 通过 | 18.77 s |
| 离线 pnpm 验证 shim 下的已构建 CLI 端到端套件 | 1 | 41 通过，1 跳过 | 37.89 s |

定向 UI 运行起初发现一个 Phase 7 集成失败：账号徽章使用全圆角半径，却没有 `corner-shape: round`。徽章现已同时声明两项属性，重跑通过全部 2,370 个测试。typed-error 清理增加了包级 `AppBootError`、`HeadlessError`、`CliError`，以及用于预期失败的 `PluginManagerError` 新错误码；穷尽 switch 与聚合清理失败使用局部且有说明的普通错误例外。已清理全部 49 条过时 typed-error 基线条目，未新增条目。

已构建 CLI 套件要求 pnpm 可执行文件出现在 PATH 中。提供的工具链只通过 JavaScript 入口暴露 pnpm，因此原始测试命令以退出码 127 失败。临时 `/tmp` shim 使用该入口、提供的离线存储与 `--store-dir /tmp/crypto-harness-pnpm-store`，让真实已构建二进制完成套件；仓库文件不依赖该 shim。离线 lockfile-only 安装未能完成供应链元数据检查（`@hono/node-server` 返回 `ERR_PNPM_NO_OFFLINE_META`），但冻结安装确认同步后的 lockfile 为最新，仅因同一缺失元数据检查而拒绝。受影响的 importer 条目已与 manifest 同步，依赖、运行时闭包、包、Client 与 tsconfig 检查均通过。

完整 `test` 与 `test:snapshot` 套件未运行，也不声明通过。上述定向套件、已构建二进制套件、最终校验和真实浏览器冒烟构成本阶段回归证据。

## 实时 Web 冒烟

最终冒烟使用已构建产物、可写临时 `CRYPTO_HOME` 目录、`127.0.0.1` 监听器，并通过 Playwright 使用 `/usr/bin/google-chrome`。临时 `xdg-user-dir` shim 将首次 Documents 创建指向 `/tmp`，因此沙箱无需访问真实主目录。

本地模式使用 `node apps/cli/lib/bin.js web --no-open --host 127.0.0.1 --port 43129` 启动。浏览器确认文档标题与 manifest 名称为 `Crypto Harness`，短名为 `Crypto`，manifest 颜色为 `#181A1C` 和 `#F6F8FC`，两个主题选择 favicon 链接都存在，manifest 包含三个图标，渲染出 `512 × 512` 标识和欢迎纹样，且没有可见的禁用旧品牌文案。设置对话框成功打开，Appearance 控件切换到 Light，活动背景从 `#181A1C` 变为 `#F6F8FC`，品牌 token 保持不变，已认证 Remote WebSocket 保持打开，且无页面错误或连接重试。

Mock 模式使用 `node apps/cli/lib/bin.js --profile web --patch packages/bundle/web-app/crypto-mock.patch.yml --no-open --host 127.0.0.1 --port 43127 --public-url http://127.0.0.1:43127` 启动。Chrome 提交真实同源表单，遵循 CSRF Cookie 与 mock 回调，接收签名会话 Cookie，加载应用，并在账号视图期间保持已认证 Remote WebSocket 打开。账号对话框显示 `Signed in as Mock user`、`Local mock`、`Model access Ready`、mock 网关、凭据到期时间和 `Available · tokens`。mock API 密钥未出现在渲染文档、页面 HTML 或 Cookie 中。退出后返回登录页，状态端点报告 authenticated 为 `false`；WebSocket 在退出时关闭，而不是进入重连。

浏览器冒烟发现并修复了两个进程级测试未检测到的缺陷。登录文档现在在响应头和 meta 元素中都使用 `Referrer-Policy: same-origin`，使 Chrome 提交可验证的同源 `Origin` 而非 `null`；外部来源仍不会收到 referrer。Crypto 会话验证器现在创建支持转发人工交互的 owner Peer，与启动令牌浏览器 Peer 保持一致，从而允许 `$events` 流保持连接。

| `.codex-runs/phase-8/screenshots/` 下的截图 | 已验证结果 |
|---|---|
| `local-home-dark.png` | 深色外壳、侧栏像素标识与名称、欢迎纹样、默认工作区和输入区 |
| `local-settings-dark.png` | 深色设置对话框与 Appearance 控件 |
| `local-settings-light.png` | 切换持久偏好后的浅色设置对话框 |
| `local-home-light.png` | 关闭设置后的浅色外壳与欢迎纹样 |
| `mock-login-dark.png` | 使用 `#181A1C` 背景、`#7EA0DD` 操作的 Crypto 字标登录页与登录文案 |
| `mock-account-summary.png` | mock 账号对话框，在连接健康时显示身份、凭据就绪、网关、到期和额度 |
| `mock-after-logout.png` | 本地会话吊销后返回登录页 |

CLI 冒烟还确认 `node apps/cli/lib/bin.js --help` 输出 `crypto-harness` 用法与当前示例，而 `node apps/cli/lib/legacy-bin.js --help` 打印一次弃用提示和相同的主动命令帮助。

## 品牌审计

最终成功路径审计扫描 3,678 个表面文件，跳过 74 个允许列表候选。它发现 93 个非允许列表残留提及，全部已在基线中审查：0 个新增、0 个过时。CLI 源码、Web 元数据、Client UI、模型工具描述和包元数据均为 0 个非允许列表命中。93 个用户文档与包元数据提及的分布为：2 个旧完整产品名、8 个上游提供商提及、26 个大写协议或辅助程序标签、45 个旧命令示例、8 个旧路径展示，以及 4 个旧环境变量展示。

经审查的理由保留在 [`brand-surface-inventory.zh.md`](brand-surface-inventory.zh.md)：兼容别名与回退文档；Desktop 持有的元数据、指南和辅助程序名；技术 manifest 键；Python 运行时仍准确记录的历史命令和环境变量约定；以及保留的上游提供商或归属引用。Phase 8 未新增任何允许列表条目或基线条目。所有正常 Web、Client、CLI 源码和模型工具表面均保持干净。

## 遗留交接

1. **真实认证与 API 管理集成。** 适配器所有者必须根据 [`crypto-auth 外部集成清单`](subsystems/crypto-auth.zh.md#external-integration-checklist) 提供并实现 Provider 插件：注册与登录协议、回调与会话验证、退出或吊销、网关 URL 与 API 密钥响应字段、刷新与额度语义、模型传输协议与目录、可信来源与 TLS 处理，以及多用户会话选择。本仓库不虚构生产端点；在挂载该适配器前，`external` 模式会明确失败。
2. **密码分析容器部署。** 12 个 PQAgent 技能已经随包提供，`bundle-cryptanalysis/pqagent.patch.yml` 提供按需启用的 doctor 和 PDF 读取工具。生产部署仍需要包含所需分析工具链、Poppler 和 Tesseract 语言数据的镜像，已存在的工作区卷，经批准的网络策略，以及满足本检出版本范围（`^24.22.3 || >=26.13.1`）的 Node 运行时；参考镜像当前使用 Node 22.22.2。运维方必须选择随包技能或镜像中的 `assetRoot`，然后用 `pqagent doctor` 验证就绪状态。
3. **Desktop 归属。** Desktop 团队必须应用共享常量与素材，并完成 [`Desktop 品牌对接`](desktop-brand-handoff.zh.md) 中列出的打包、签名、更新器、安装器、窗口、托盘、菜单和 Desktop 专用元数据工作。本次品牌改造未修改 `apps/desktop`。
4. **Python SDK 与深层身份改名。** Python 运行时仍暴露历史控制台命令和主目录环境变量约定，内部包、环境和仓库标识继续保留兼容名称。可选 Phase F 改名继续暂缓，直到另行批准的 codemod、lockfile 重建、兼容迁移和完整测试周期完成。
5. **多实例与硬性按用户隔离。** [`crypto-tenant`](subsystems/crypto-tenant.zh.md) 的进程内归属和 Remote 访问策略可在同一 Host 上区分浏览器用户，但 agent 与凭据仍共享一个 OS 用户。硬性隔离要求每个用户独立容器或 Host，并使用独立 OS 用户与凭据存储。水平扩展前，部署方还必须提供从登录开始到回调结束的粘性路由或共享适配器事务存储、共享凭据存储与签名密钥生命周期、TLS 代理后一致的 Secure Cookie 与可信来源配置，以及协调的吊销和轮换。[`crypto-tenant`](subsystems/crypto-tenant.zh.md#known-limitations)、[`crypto-auth`](subsystems/crypto-auth.zh.md#known-limitations) 和 [`公开部署`](user/guide/public-deployments.zh.md) 页面拥有这些约束。

## 完成边界

未在 `LICENSE`、`THIRD_PARTY_NOTICES.md`、`.agents/notes/archived/**` 或 `apps/desktop/**` 下作任何修改；最终受保护路径检查与 `git diff --check` 均干净。Web 目标范围内的品牌改造已经完成，剩余工作为上述五类外部或另行归属的交接。
