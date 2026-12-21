# Crypto Harness

[English](README.md) | 中文

![Crypto Harness 标志](assets/brand/mark.png)

Crypto Harness 是一个开源的密码分析 agent harness（智能体框架）：它把密码分析技能、工具与工作流带入基于插件的 agent 运行时。这里的 Crypto 指密码分析，不指加密货币、交易或密码学课程。

Crypto Harness is built on DeepSeek Harness，后者是采用 MIT 许可证发布的开源 agent harness。本项目保留上游的插件架构，并加入 Crypto Harness 的产品身份、Web 体验与密码分析扩展路径。身份决策记录见 [BRAND.md](BRAND.md)，上游品牌使用规范见 [BRAND_GUIDELINES.zh.md](BRAND_GUIDELINES.zh.md)。

## 定位与核心功能

- **聚焦密码分析。** Crypto Harness 是承载密码分析技能、工具与共享工作流的运行时，不提供加密货币或交易功能。
- **一切皆插件。** profile 把 Cordis 插件组合为有序的 patch 层叠，因此部署方可以增加、替换或移除能力，而不改动核心 agent loop（智能体循环）。
- **面向分析任务的 Session。** 持久 Session、文件与 shell 工具、Web 访问、subagent、定时任务和审批控制支撑长时间的分析工作。
- **Web 优先。** Web UI 是主要界面；`crypto-harness` 还可以启动 `web`、`headless`、`sdk`、`acp` 与 `cua-mcp` profile。
- **可配置的模型访问。** 部署方按 profile 配置模型提供商与凭据；保留的上游提供商适配器仍可作为可选提供商使用。

<a id="run"></a>

## 运行

### 从 npm 安装

安装 Node.js，然后安装已发布的包并启动 Web UI：

```sh
npm install -g @deepseek-ai/dsh
crypto-harness web
```

该命令默认会在 `http://127.0.0.1:3080` 启动 Web UI，本机启动时还会用默认浏览器打开页面。通过 SSH 启动时只打印宿主机 URL，因为本地转发地址由 SSH 客户端或编辑器持有。传入 `--no-open` 可仅运行服务器而不打开浏览器。详见 [Web UI 指南](docs/user/guide/index.zh.md)。

主命令是 `crypto-harness`。`dsh` 命令保留为兼容别名，并会打印弃用提示。`CRYPTO_HOME` 选择 harness 主目录（默认 `~/.crypto-harness`）；`DSH_HOME` 和已有的 `~/.dsh` 目录仍作为兼容回退。存在 `CRYPTO_*` 替代项时，旧 `DSH_*` 环境设置仍可读取。

<a id="run-from-source"></a>

### 从源码运行

如需从仓库源码运行：

```sh
cd /path/to/crypto-harness
pnpm install
pnpm run build
pnpm crypto-harness web
```

`pnpm run build` 会准备仓库产物。`pnpm crypto-harness web` 会直接使用这些已构建产物，不会重新构建。

## 文档

- [Web UI 指南](docs/user/guide/index.zh.md)
- [开发指南](docs/development.zh.md)
- [架构](docs/architecture.zh.md)
- [CLI 参考](apps/cli/README.zh.md)

文档网站通过 `pnpm run docs:build` 从本仓库构建。

## 桌面端

桌面端的打包、签名与更新由 Desktop 团队负责。会进入桌面端的共享品牌常量、资产与 Web UI 改动列在 [桌面端品牌对接](docs/desktop-brand-handoff.zh.md)。

运行本项目前，请阅读[安全说明](SAFETY.zh.md)。

## 参与贡献

参见 [CONTRIBUTING.zh.md](CONTRIBUTING.zh.md)。面向 agent：请遵循 [AGENTS.md](AGENTS.md)。

## 上游归属

Crypto Harness is built on DeepSeek Harness，即位于 [github.com/deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness) 的开源 agent harness。上游 MIT 许可证保留在 [LICENSE](LICENSE)，第三方归属信息保留在 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 许可证

[MIT](LICENSE)

第三方依赖及其许可证见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
