# Crypto Harness 套壳改造规划

> 源仓库：`/home/xuanzhi/code/deepseek-harness`（清理后约 266MB，基线为克隆时的 master）
> 目标仓库：`/home/xuanzhi/code/crypto-harness`（当前为空目录）
> 执行方式：Claude 编写并维护本计划，按阶段调用 `codex exec` 在目标仓库执行，每阶段完成后由 Claude 检查 diff、运行验收命令并决定是否进入下一阶段。

## 0. 目标与范围

把 DeepSeek Harness 改造成我们自己的 **Crypto Harness**。这里的 Crypto 指团队在**密码分析（cryptanalysis）领域**的成果与品牌，不指加密货币，也不是密码学课程工具；产品定位为承载密码分析领域能力的 agent harness。

**做：**

1. 所有用户可见表面的品牌替换：产品名、CLI 名（`crypto-harness`）、Web 标题/图标/侧栏品牌/首页装饰、界面文案、文档/README/网站中面向用户的产品名与命令名；以及界面/错误提示/工具描述中泄漏的 `DSH`/`dsh`/`DeepSeek` 字样。
2. 建立集中的品牌常量与品牌审计脚本，防止旧品牌回渗。
3. Web UI 主题（配色/品牌标识）可配置、可替换；像素字资产只用于品牌展示位（欢迎页/登录页/侧栏字标），正文保持现有字体体系。
4. **密码分析能力接入**：把团队已有的密码分析 skill 与工具以 Cordis 插件包形式接入（默认 profile/preset 挂载），可独立增删。
5. **登录与 API 管理平台接入**：系统分 harness、api 管理、chat 三大模块；用户在 api 管理平台注册并购买额度，登录 harness 后自动读取 API 凭据。本期做可插拔认证接缝、配置契约、Mock Provider 与对接文档；真实接口由用户后续对接。模型 Provider 借鉴 DeepSeek 现有架构（provider 配置 + 凭据存储 + 请求鉴权优先序）。
6. 目标平台为 **Web**（云服务器部署、浏览器访问）；Desktop 由其他同学负责，本期不做 Desktop 打包/签名/更新改造，仅保证共享品牌常量与资产可被桌面端复用。
7. 不破坏原有核心功能与构建/测试体系。

**不做（第一阶段）：**

- 不删除或改写 MIT 版权声明、`LICENSE`、`THIRD_PARTY_NOTICES.md` 中的上游归属信息（合规要求；可补充 "built on DeepSeek Harness" 说明）。
- 不推翻内部包 scope `@deepseek-ai/*`、环境变量 `DSH_*`、用户目录 `~/.dsh` 等内部标识（全仓 12,050 个文件含 `deepseek` 字样，机械全量改名风险高；这些属于“深层身份”，放在可选阶段 F，先做兼容别名）。**但必须清理所有会展示给用户的部分**（见阶段 2/3 的泄漏清单）。已确认当前存在泄漏：`ui-model-selection`/`ui-conversation`/`ui-entry-customization`/`ui-plugin-manager` 的 `DSH` 文案、`ui-creation-recommendations` 的 `.dsh-created-plugins/` 路径、`ui-settings-models` 的 `$DSH_HOME/.env`、CLI 错误里的 `DeepSeek Harness Desktop`/`dsh plugin ...` 用法、plugin-manager 模型可见工具描述里的 `DSH`、设置页 DeepSeek 搜索指南链接。
- Desktop 打包/签名/自动更新/安装器品牌（由其他同学负责；共享 Web UI 文案的改动会自然进入桌面端，需提前同步）。
- 不把旧品牌资产（鲸鱼/DeepSeek logo）用于新品牌；DeepSeek 模型 Provider 与搜索服务保留为可配置供应商（默认模型/网关在阶段 7 按平台架构调整）。
- 不做加密货币相关功能（Crypto 仅指密码分析领域）。

### 待确认参数（有默认值；未回复则按默认执行）

| 参数 | 默认值 | 说明 |
|---|---|---|
| 英文显示名 | `Crypto Harness` | UI 标题、manifest、安装器、文档标题 |
| 短名 | `Crypto` / `CH` | 侧栏、图标 alt、PWA short_name |
| 中文显示名 | 暂不提供中文名称，统一 `Crypto Harness` | 中文 locale 中产品名也用 `Crypto Harness` |
| 领域定位 | 密码分析（cryptanalysis）agent harness | 文案中不出现加密货币/crypto trading 含义 |
| CLI 主命令 | `crypto-harness` | bin 名与帮助文本；`dsh` 保留为兼容别名（打印弃用提示） |
| 环境变量前缀 | `CRYPTO_` | 仅用户可见配置的新前缀；旧 `DSH_*` 继续读取并兼容 |
| 用户目录 | `~/.crypto-harness` | 新默认目录；检测到 `~/.dsh` 时读取旧数据（迁移开关） |
| 品牌色 | 取自像素资产：深色底 `#181A1C`，主色蓝 `#7EA0DD`，亮蓝渐变 `#91B2E8`→`#D3E1FD`，Logo 灰阶 `#B9B9B9`/`#757575`；亮色主题用同色系中性底 | 写入主题 token，换成你们 VI 时只改一处 |
| Logo 与字体 | `assets/crypto-logo.png`（1024×1024，透明底，灰阶像素标记）作为图形 mark/图标；`assets/crypto-harness.png`（1024×512，像素字体 "CRYPTO HARNESS" 蓝白字 + `#181A1C` 底）作为完整 wordmark 展示图 | 从像素 PNG 派生 Web favicon、PWA 图标、侧栏 mark；像素字体**暂不扩大使用**，仅品牌展示位（欢迎页/登录页/侧栏字标） |
| 旧版参考 | `assets/crypto-logo.jpg`（3158×3158 高清银色版，仅作设计参考，不直接用于 UI） | 保留在 assets 中备查 |
| 目标平台 | Web（云服务器部署，浏览器访问） | Desktop 由其他同学负责；Web 优先响应式、单用户/多用户云部署安全 |
| 系统架构 | harness（本仓库）+ API 管理平台 + chat | 用户在 API 管理平台注册、购买额度并获取 API 凭据；登录 harness 后自动读取 API（模型网关 baseUrl/key/额度） |
| 模型 Provider | 借鉴 DeepSeek 现有架构（`llm-deepseek` 的多 Provider 配置 + `credentials` 存储 + `deepseek-auth` 请求鉴权排序） | 默认供应商/网关地址配置化，由登录平台返回的 API 凭据驱动；不硬编码 tunable |
| 认证方式 | seam + 可配置适配器接口 + Mock Provider（`local`/`mock`/`external` 模式） | 外部认证接口由用户后续对接，方案不确定：本阶段不硬编码具体 IdP，只定义配置契约、集成文档与真实适配器插槽；登录后凭据读取接口一并预留 |
| 是否改 npm scope | 暂不改，后续可选 | 默认保持 `@deepseek-ai/*` 内部 scope，仅改对外展示 |

## 1. 仓库初始化（Phase 0）

在 `/home/xuanzhi/code/crypto-harness`：

1. 从源仓库本地克隆并合并到已含 `PLAN.md` 与 `assets/` 的目录（保留 git 历史、可追踪上游）：
   - 先克隆到临时目录 `git clone --no-hardlinks /home/xuanzhi/code/deepseek-harness <tmp>`；
   - 将临时仓库工作树与 `.git` 移入 `/home/xuanzhi/code/crypto-harness`（不覆盖已有 `PLAN.md`、`assets/`）；
   - `git remote rename origin upstream`，按需新建自有远端 `origin`。
2. 新建工作分支：`git checkout -b feat/crypto-harness-rebrand`。
3. 安装依赖并建立基线：`pnpm install`，记录基线结果（`pnpm run typecheck`、`pnpm run build:artifacts`、相关包测试）。源仓库已有 `node_modules` 时不要直接拷贝符号链接，用 pnpm store 重装。
4. 写入 `BRAND.md`（品牌参数与决策记录，单页，引用 `assets/crypto-logo.png`、`assets/crypto-harness.png` 与像素配色 `#181A1C` / `#7EA0DD` / `#D3E1FD`）。
5. 在 `.codex-runs/`（gitignore）保存每阶段 codex 日志与验收输出。

验收：仓库可 `pnpm install`；基线构建/类型检查通过（或记录既有失败作为已知基线，不掩盖）。

## 2. 品牌中心化与审计守卫（Phase 1）

盘点并建立单一事实来源，避免散落硬编码：

1. 新增 `packages/shared/brand-config`（或 `packages/util/brand-config`）导出 `BRAND`：
   - `displayName`, `shortName`, `cliName`, `envPrefix`, `homeDirName`, `company`, `colors`, `urls`。
   - 纯常量 + 类型，Host/Client 均可引用（遵守 `packages/client` 纯 bundle 约束，不引入 node 模块）。
2. 写 `scripts/verify-brand-surfaces.ts`（接入顶层校验）：
   - 扫描“用户可见表面”文件（Web/Desktop/CLI 帮助与提示、locale JSON/TS、README、website 文档、manifest、HTML title、打包元数据）中的禁止词：`DeepSeek Harness`、`DeepSeek`（允许白名单：LICENSE/THIRD_PARTY_NOTICES/上游归属说明/模型 Provider 名/历史归档文档/测试夹具中作为上游事实的引用）、`dsh` 命令示例（允许内部 env/包名）。
   - 支持 `--baseline` 文件记录豁免项并逐步归零。
3. 梳理并生成表面清单 `docs/brand-surface-inventory.md`（文件 → 类别 → 替换策略）。
4. 生成图标/字体/主题 token 落点清单。

验收：`tsx scripts/verify-brand-surfaces.ts` 可运行并输出当前残留基线；`BRAND` 被至少一个真实表面引用（先接 Web 标题验证管线）。

## 3. CLI 与后端可见面（Phase 2）

关键文件：

- `apps/cli/package.json`：`name`、`bin`（新增 `crypto-harness`，保留 `dsh` 兼容转发）、`description`。
- `apps/cli/src/args.ts`、`bin.ts`、`installed-bin.ts`、`plugin.ts`：帮助文本、用法示例、错误提示中的 `dsh` → `crypto-harness`；`dsh` 调用打印一次迁移提示到 stderr；清理 `DeepSeek Harness Desktop` 等报错文案。
- 启动日志、诊断信息、版本输出、默认 User-Agent、默认 profile 展示名。
- 模型可见的工具描述（如 `packages/boot/plugin-manager/src/tools.ts` 中的 DSH 版本要求文案）同步改为 Crypto Harness 中性表述，但不改 `engines.dsh` 协议字段。
- 目录/环境变量兼容层：
  - `CRYPTO_HOME` 优先，回退 `DSH_HOME`，再默认 `~/.crypto-harness`（若 `~/.dsh` 存在且新目录不存在则读取旧目录并提示）。
  - 其他 `DSH_*` 继续生效；新增 `CRYPTO_*` 映射入口集中在一处（避免散落 `??`）。
- 文档中面向用户的命令示例改为 `crypto`（内部脚本/CI 可继续用 `dsh` 路径，Phase 5 统一处理）。

验收：`pnpm run build:artifacts`；`node apps/cli/lib/bin.js --help` 无旧品牌文案；`dsh` 兼容入口可用；CLI 相关单测通过。

## 4. Web UI 品牌、主题与文案（Phase 3）

关键落点：

- `apps/web/index.html`：`<title>`、`apple-mobile-web-app-title`。
- `apps/web/public/manifest.webmanifest`：name/short_name/theme_color/background_color/icons。
- `apps/web/public/*` 与 `apps/desktop/resources/*`、`apps/web/scripts/render-app-icons.ts`：favicon、apple-touch-icon、PWA 图标、桌面图标（用新品牌占位资产生成；正式资产到位后替换）。
- `packages/client/ui-brand-official`：侧栏 `Brand.tsx`（`OfficialBrandMark`/`OfficialBrandName`）、首页 `home-whale` 像素鲸装饰 → 替换为 Crypto 像素 logo mark（源自 `assets/crypto-logo.png`）与品牌装饰；像素 wordmark `assets/crypto-harness.png` 仅用于品牌展示位（欢迎页/登录页/侧栏字标），正文不换像素字体。保留包名或改为 client 插件挂载；默认/official profile 都启用新品牌。
- 共享品牌资产：在仓库内建立 `assets/brand/`（或 `packages/util/brand-assets`）存放从用户像素 PNG 派生的 SVG/PNG（favicon、PWA、侧栏 mark、wordmark），供 Web 与后续 Desktop 复用。
- `packages/client/ui-theme`：按 `#181A1C` / `#7EA0DD` / `#D3E1FD` / 灰阶 token 调整主题，`src/client/locales.ts` 文案。
- `packages/client/locale/src/locales/*.ts`（en/zh/ja/es/fr/de/ru/pt）与各 `ui-*/src/client/locales*`：产品名、欢迎语、标题、示例命令；遵循仓库 `verify-client-ui-i18n`，不硬编码文本。
- **用户可见泄漏清单清理**（逐一替换为 `Crypto Harness`/`crypto-harness`/中性表述）：
  - `ui-model-selection`、`ui-conversation`、`ui-entry-customization`、`ui-plugin-manager` 的 `DSH`/`dsh web` 文案；
  - `ui-creation-recommendations` 的 `.dsh-created-plugins/`（真实目录名同步改为 `.crypto-harness-created-plugins/` 并保留旧目录读取兼容）；
  - `ui-settings-models` 的 `$DSH_HOME/.env`（展示为 `$CRYPTO_HOME/.env` 或新的默认路径说明）；
  - 设置页中 DeepSeek 搜索指南/文档链接（改为可配置或自有文档占位，不指向 deepseek 域名）；
  - 账号/模型选择中 DeepSeek 账号入口与文案：先改中性文案，Phase 7 由新登录 UI 接管。
- `packages/client/product-analytics`、遥测/上报中的产品名与 URL：改为可配置，默认关闭或指向自有端点（端点待定）。

验收：`pnpm run build:web`；`pnpm run lint`（或仓库定义的定向 lint）；i18n 校验通过；启动 Web 冒烟检查标题、图标、侧栏、首页、设置页；更新受影响的 expected/截图类测试。

## 5. Desktop（Phase 4，本期范围为协调/最小化）

Desktop 客户端由其他同学负责，本期不做打包、签名、自动更新与安装器改造。只做：

- 确保共享品牌常量与资产（`assets/brand/`、品牌配置包）可被桌面端直接引用。
- 在 Phase 3 改动共享 Web UI 文案/主题后跑一次 desktop 共享代码的类型检查，并输出给桌面端同学的对接清单（品牌常量、资源路径、CLI 兼容别名 `dsh` 的保留情况）。
- 不改 `apps/desktop` 打包元数据、更新源或签名配置（避免与桌面端同学冲突）；若之后需要单独做，另立阶段。

## 6. 文档、README 与网站（Phase 5）

范围：根目录 README/BRAND/CONTRIBUTING/SAFETY，`docs/` 面向用户的入口文档，`packages/*/README.md` 中产品名，`website/` 站点标题/文案/导航/图标，`.agents/` 仅改被用户直接看到的模板（历史 notes/archived 不动）。

规则：

- 产品名全部换成 `Crypto Harness` / `crypto-harness` 命令（`dsh` 仅出现在兼容说明中）；保留上游 MIT 声明与 "built on DeepSeek Harness" 归属说明（符合 `BRAND_GUIDELINES.md` 要求，同时满足许可证）。
- 文档站构建需通过；双语规则遵循 `docs/AGENTS.md`（不手动跑翻译 skill，只做必需同步）。
- `.agents/notes/archived/**`、`LICENSE`、`THIRD_PARTY_NOTICES.md` 不改。

验收：`pnpm run test:docs`；`pnpm run doc-sync`（或项目规定的文档校验）；品牌审计脚本在表面集合内剩余仅白名单项。

## 7. 密码分析能力插件接入（Phase 6）

团队的密码分析能力 = 自己总结提炼的密码分析 skill + 多种工具接入，借鉴 DeepSeek Harness 现有的插件/技能机制以 Cordis 插件形式接入，不作为核心代码硬编码。

现状参考：

- Skill 包形态：`packages/skill/skill`、`skill-filesystem`、`skill-office`（技能内容随包分发、按 profile 挂载），及 `tool-skill` 让模型调用技能。
- 工具插件形态：`packages/*/tool-*`（如 `tool-schedule`、`tool-document`、`tool-workflow`），通过工具注册表向 agent 暴露；参数 schema、权限级别、结果 presenter 由各插件声明。
- 预设/组合形态：`packages/preset/persona`、`packages/preset/agent-preset` 与 `packages/bundle/web-app` 决定默认 profile 挂载哪些包。

改造：

1. **建立 `packages/cryptanalysis/` 包组**（遵循 `packages/README.md` 包分组与命名规则）：
   - `skill-cryptanalysis`：承载团队沉淀的密码分析 SKILL.md 与参考资料（结构对齐 `skill-office`，内容由用户后续提供/迁入；先用占位技能 + 模板目录说明如何投放）。
   - `tool-cryptanalysis-*`：每个外部工具/脚本一个 Cordis 工具插件（若工具已有 MCP/CLI 接口优先薄封装），包含参数 schema、权限模式、超时/沙箱、失败分类、结果展示与配置字段（路径/端点/超时等必须走 `Config`，不硬编码）。
   - `bundle-cryptanalysis`（或预设插件）：把上述 skill/tool 与密码分析定位的系统提示/persona 组合，挂载到默认 Web profile；可通过配置关闭。
2. **模型可见契约**：按 `agent-experience` 规范设计工具名/描述/参数与系统提示段落；“Model-visible ⟺ logged” 要求任何进入模型请求的密码分析输入都有 session 事件/日志重建路径。
3. **安全与部署**：工具在云服务器执行，明确工作目录、文件访问范围、子进程超时与资源限制、不可信输入校验；凭据类参数不落日志。
4. **测试与文档**：每个插件带单测（成功/失败/超时/配置缺失）；提供 `docs/cryptanalysis-plugins.md` 说明 skill 投放格式、新增工具插件的模板与清单，以及后续接入真实工具时需要用户提供的内容（skill 文件、工具清单、调用方式、凭据）。

> 依赖：团队现有 skill 正文、工具清单与调用协议由用户后续提供；Phase 6 交付可运行骨架、至少一个示例工具插件、挂载配置与接入文档，不伪造未提供的分析内容。

验收：默认 Web profile 启动后 skill 可被列出/读取，示例工具可被调用（单测 + 冒烟）；`pnpm run typecheck` 与相关测试通过。

## 8. 登录与 API 管理平台接入（Phase 7）

系统总体分为 **harness（本仓库）+ API 管理平台 + chat** 三大模块：用户在 API 管理平台注册、购买额度并获取 API 凭据；登录 harness 后自动读取该用户的 API（模型网关 baseUrl / API key / 额度状态）。模型 Provider 借鉴 DeepSeek 现有架构（多 Provider 配置 + 凭据存储 + 按计费来源排序的请求鉴权），不另造一套。

现状：

- 通用认证 seam：`packages/client/connection/src/authentication.ts`（`ConnectionAuthentication`）与 `packages/client/connection` 路由。
- 默认 token 登录：`packages/host/authentication-token`（启动 token → Cookie / `/connect` API 凭据）。
- DeepSeek 账号体系：`packages/account/deepseek-account`（浏览器登录、Platform 资料/余额）、`packages/account/deepseek-auth`（请求鉴权：按计费来源给模型/搜索 Provider 发放请求头、401 失效、登出中止）、`packages/account/deepseek-chat-import`，以及 `packages/client/ui-settings-account`、`ui-account-notifications` 等 UI。
- 模型 Provider：`packages/llm/llm-deepseek` 等通过统一 LLM 服务注册，配置含 baseUrl/模型列表/API key 引用；凭据存于 `packages/credentials`。

改造：

> 说明：外部认证与 API 管理平台接口由用户后续对接，当前接口文档未确定。本阶段只交付不绑定具体供应商的认证/凭据接缝、配置契约、Mock Provider、登录 UI 骨架和集成指南；真实适配器留插槽，待用户提供接口后单独实现。

1. **定义接入契约**：在 `docs/subsystems/crypto-auth.md` 写明两个可插拔接口——(a) 登录认证（开始登录、回调换身份、校验会话、登出/吊销）；(b) 平台 API 凭据读取（按登录身份获取模型网关 baseUrl、API key、过期时间、额度/余额状态），以及所需配置字段，不依赖具体协议。
2. **新增 `packages/auth/crypto-auth`（Host 插件）**：实现现有 `ConnectionAuthentication` / provider 接缝，不改 Connection 核心协议；配置项（`provider: 'local' | 'external' | 'mock'`、`issuer`/`baseUrl`、`clientId`、`clientSecretEnv`、`redirectUri`、`cookieMaxAgeDays`、`logoutUrl`、`apiCredentialEndpoint` 等）全部走 Cordis `Config`，不硬编码 tunable；外部适配器留桩并返回明确的未配置错误。
3. **凭据与模型 Provider 联动**：登录成功后自动读取平台 API 凭据并写入现有 `packages/credentials` 凭据存储，供 LLM Provider 使用（遵循现有 `deepseek-auth` 的请求头发放、401 失效、登出中止与并发安全模式）；默认模型网关/Provider 由平台配置驱动，DeepSeek Provider 保留为可选；额度不足/密钥过期/未配置等失败必须可见报告，不静默回退。
4. **新登录 UI（Web-only）**：登录页与账号菜单（默认 `local` 单用户 launch-token 模式保留兼容；`external`/`mock` 模式显示 Crypto 登录页与登录态/额度摘要），替换/隐藏 DeepSeek 账号登录、余额、通知入口；DeepSeek account 插件从默认 Web profile 移除或按配置禁用（包文件暂留，便于对照与回滚）；chat 模块的边界与联调点写入集成文档。
5. **测试**：Mock Provider 单测（登录成功/失败/过期/登出/并发会话、API 凭据读取/刷新/401 失效、未配置 external 失败路径）、Web 路由集成测试；凭据不落日志；不新增 Desktop 登录流程测试（本期不做 Desktop）。

验收：`pnpm run typecheck`；`crypto-auth` 及其 Web UI 测试通过；默认 Web profile 在 `local` 与 `mock` 模式下可启动并完成登录/登出/读取 mock API 凭据冒烟；`external` 未配置时报错清晰；品牌审计无 DeepSeek 账号登录可见文案；集成文档列出用户后续对接需提供/实现的清单。

## 9. 可选深层身份改名（Phase F，默认暂缓）

仅在产品确实需要独立 npm 包/独立生态时执行：

- 包 scope `@deepseek-ai/*` → `@crypto-harness/*`（codemod + `pnpm install` + lockfile 重建）。
- 环境变量 `DSH_*` → `CRYPTO_*`（统一兼容层 + 弃用告警）。
- 用户目录 `~/.dsh` → `~/.crypto-harness` 数据迁移。
- 仓库 URL / workflow / 发布流水线 / SDK 包名与 Python 包名。

风险：改动面覆盖几乎全仓，需独立分支、全量测试与单独评审；与套壳上线解耦。

## 10. 回归验证与交付（Phase 8）

按 [`dsh-pre-push-checks`](.agents/skills/dsh-pre-push-checks/SKILL.md) 原则执行最小充分集：

1. `pnpm run typecheck`、`pnpm run lint`、`pnpm run verify-*` 中与改动相关项（brand audit、i18n、docs gates）。
2. `pnpm run build`（`build:artifacts` + `build:check`）。
3. 定向测试：CLI、Web build、密码分析插件、认证/API 凭据、被改动的 client locale/theme 包；`test:expected` 与快照按需刷新（只刷因品牌文案变化的期望值，并逐条 review diff）。
4. Web 实机冒烟（面向云服务器部署）：
   - 启动 Web profile，用浏览器自动化检查标题/图标/侧栏/首页/登录页/设置页截图，确认无 `DeepSeek Harness`/`DSH` 可见残留；
   - 验证非本机访问/反向代理配置文档（部署说明写入报告）。
   - Desktop 不在本期冒烟范围。
5. 产出 `docs/crypto-harness-rebrand-report.md`：改动清单、截图、残留旧品牌白名单说明、遗留项与待用户对接项（认证/API 平台接口、密码分析 skill/工具内容）。

## 11. Codex 驱动协议

- 工作目录：`/home/xuanzhi/code/crypto-harness`。
- 调用方式：每阶段一个任务文件 `.codex-runs/phase-N/prompt.md`，执行 `codex exec --sandbox workspace-write -C /home/xuanzhi/code/crypto-harness --output-last-message ... "$(cat prompt)"`，日志落盘。
- Codex 只在目标仓库写文件；**不自动 commit/push**（由用户决定提交），每阶段结束运行本阶段验收命令并输出摘要与未解决项。
- Claude 在每阶段结束后：
  1. 检查 `git status` / `git diff --stat` 与关键文件 diff；
  2. 复跑验收命令；
  3. 对照本计划勾选阶段清单，记录偏差；
  4. 失败或越界时生成修复 prompt 重跑，最多 2 轮，之后向用户汇报阻塞。
- 阶段顺序：0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8；Phase F 待用户另行确认。
- 不触碰白名单外文件（`LICENSE`、`THIRD_PARTY_NOTICES.md`、`.agents/notes/archived/**`）；不得降低现有测试/校验强度来“通过”。

## 12. 关键风险

| 风险 | 缓解 |
|---|---|
| 全仓品牌字串 12k 文件，误改内部标识导致构建失败 | 先区分用户可见表面与内部标识；审计脚本带白名单；阶段化验收 |
| `ui-brand-official` 仅在 official build profile 生效 | 在默认 profile 也挂载新品牌；冒烟覆盖非 official 构建 |
| 品牌文案变更导致大量 expected/snapshot 失败 | 按包刷新且逐条 review，不批量盲刷 |
| 认证接入自定义接口不明确 | Phase 6 先做 seam + Mock + 配置化，接口文档到位后只补适配器 |
| 移除 DeepSeek 账号功能影响既有用户数据 | 优先配置禁用而非删包；保留会话/凭据兼容；不删 committed session format |
| 上游同步冲突 | 保持独立分支/上游 remote，品牌改动集中到品牌包、locale、脚本，减少核心逻辑改动面 |
