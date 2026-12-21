# 桌面端品牌对接

[English](desktop-brand-handoff.md) | 中文

## 范围

本文档记录 Desktop 可以复用的 Crypto Harness 品牌输入，以及仍需 Desktop 团队完成的改动。本次不修改 `apps/desktop` 的打包、签名、更新元数据或产品元数据。

## 共享品牌常量

共享身份位于 [`@deepseek-ai/dsh-brand-config`](../packages/util/brand-config/README.zh.md)，代码在 `packages/util/brand-config`。请导入 `BRAND`，不要重复书写字符串或颜色：

- `displayName`（`Crypto Harness`）、`shortName`（`Crypto`）、`shortCode`（`CH`）与 `cliName`（`crypto-harness`）。
- `envPrefix`（`CRYPTO_`）与 `legacyEnvPrefix`（`DSH_`），以及用于优先读取当前值并兼容回退的 `readBrandEnv()`。
- `homeDirName`（`.crypto-harness`）与 `legacyHomeDirName`（`.dsh`），以及 `workspacePluginDirName`（`.crypto-harness-created-plugins`）及其兼容读取名。
- `palette`（`darkBackground`、`lightBackground`、`primaryBlue`、`lightBlueStart`、`lightBlueEnd`、`logoGrayLight`、`logoGrayDark`）与 `assets`（`mark`、`wordmark`）。

不要修改 `@deepseek-ai/*` 包 scope、`engines.dsh`、`dsh.bundle`、`dsh.profile` 或内部配置键；这些仍是技术标识。

## 品牌资产

规范标志源为 `assets/crypto-logo-white.jpg`。早期像素 PNG 仍保留在 `assets/` 中未改动，但不再用于界面品牌。`scripts/derive-brand-assets.py` 校验 JPG 摘要、裁剪环形标志，并把派生文件写入 `assets/brand/`：

- `assets/brand/mark.png`，用于侧栏与紧凑展示位置。
- `assets/brand/favicon-32.png`、`favicon-48.png`、`icon-192.png`、`icon-512.png`、`icon-maskable-512.png` 与 `apple-touch-icon.png`，用于 Web 与 Desktop 图标位置。
- `assets/brand/` 文件使用平滑 LANCZOS 缩放并保留深色标志背景；不再提供像素字标资源。

## 已可供 Desktop 使用的共享 Web UI 改动

使用共享 Client 与 Web 产物的 Desktop 构建无需 Desktop 专用副本即可获得以下改动：

- `packages/client/ui-brand-official` 在每种 client 构建配置中于侧栏和欢迎主视觉渲染 `crypto-logo-white.jpg` 环形标志，并在空白首页保留无图片的装饰网格。
- `packages/client/ui-theme` 把调色板映射为亮色与暗色的语义 token。
- 八种语言的 Client 本地化词典均使用 `Crypto Harness`、`crypto-harness`、`CRYPTO_HOME` 与 `.crypto-harness-created-plugins`；旧路径仍可读取。
- `packages/client/ui-settings-*`、`ui-plugin-manager`、`ui-entry-customization` 与 `ui-creation-recommendations` 使用共享 client 提供的中性账号与品牌文案。
- `apps/web/public` 的图标与 manifest 元数据派生自 `assets/brand/`；Desktop 窗口和安装器图标也应复用这些派生文件，而不要使用上游鲸鱼素材。

## Desktop 仍需完成的工作

以下内容仍由 Desktop 团队负责，本阶段没有修改它们：

- 产品元数据与 Electron 身份：`apps/desktop` 中的 `productName`、`appId`、可执行文件与窗口标题、应用菜单标签、关于对话框、崩溃报告与日志产品名，以及公司和作者元数据。
- `apps/desktop/resources` 下的图标与展示素材、托盘或任务栏图标、安装器美术资源，以及仍使用上游产品名的 Desktop 专用本地化字符串。
- 安装器、卸载器、文件关联、协议处理器、Windows 与 macOS 打包标识、签名证书、公证与发布产物名称。
- 自动更新源 URL、通道名、更新提示与更新校验元数据。
- 在共享辅助程序代码改名之前，Computer Use 辅助程序名（`DSH Computer Use.app` 与 `DSH Computer Use Dev.app`）及 macOS 缓存路径的 Desktop 专用副本。
- `apps/desktop/package.json` 仍保留旧描述，并已记录为基线残留；Desktop 元数据改动落地时再更新它。

## CLI 兼容性

`crypto-harness` 是主可执行文件，`dsh` 保留为兼容别名，并向 stderr 打印一行弃用提示。`CRYPTO_HOME` 优先于 `DSH_HOME`；默认主目录为 `~/.crypto-harness`，若已有 `~/.dsh` 目录则回退读取它。`CRYPTO_TELEMETRY_DISABLED` 与 `CRYPTO_PERMISSION_MODE` 优先于对应的 `DSH_*` 变量。Desktop 的启动命令应使用 `crypto-harness`，需要隔离时显式传入主目录。

## 注意事项

- 不要自行编造 Crypto Harness 仓库 URL；上游来源仍是获得许可的 DeepSeek Harness 仓库，并可作为归属声明保留。
- 保持 `LICENSE` 与 `THIRD_PARTY_NOTICES.md` 不变，并保留上游的“built on DeepSeek Harness”归属声明。
- 若干运行时提示词与辅助程序包名在代码中仍使用上游产品名（`packages/core/system-prompt`、`packages/context/harness-dev-context`、Creator 角色设定与 Computer Use 应用名）。它们的 README 引用当前行为，并在代码与快照一次性更新前保留为基线残留。
- Python SDK 运行时 wheel 仍安装 `dsh` 控制台命令并要求 `DSH_HOME`；`docs/user/guide/python-sdk.zh.md` 对该运行时仍然准确，应作为单独的后续项处理。
