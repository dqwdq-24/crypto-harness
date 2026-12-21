# Crypto Harness 快速开始

[English](index.md) | 中文

![Crypto Harness 标志](../../../assets/brand/mark.png)

Crypto Harness 是一个密码分析 agent harness，将基于插件的 agent 运行时与密码分析技能、工具和工作流结合起来。这里的 Crypto 指密码分析，不指加密货币或交易。

## Crypto Harness 提供什么

- **可组合的能力。** profile 把 Cordis 插件组合为有序的 patch 层叠，因此你可以增加或替换模型、工具、技能与界面，而不改动核心 agent loop（智能体循环）。
- **持久 Session。** 对话历史、工具结果、运行时上下文与模型请求都可以从每条 Session 日志重建。
- **Web 优先的工作界面。** Web UI 提供模型设置、工作区、审批与长时 Session 控制；`crypto-harness` 还可以运行 `headless`、`sdk`、`acp` 与 `cua-mcp` profile。
- **可配置的提供商。** 模型提供商与凭据属于部署配置；保留的上游提供商适配器仍可作为可选提供商使用。

## 启动 Web UI

请先按照[根目录 README](../../../README.zh.md#run) 中的说明启动 Web UI；命令会打印其访问地址。本指南从服务器已经运行的状态开始。`crypto-harness` 进程会把启动时所在的目录作为默认文件系统位置；全新的 Web UI 则不会选中任何工作区，你需要添加一个工作区。

## 配置模型

打开**设置 → 模型**，选择模型提供商，输入其 API 密钥并保存。模型路由会立即可用，不需要重启服务器。

[模型配置指南](./providers.zh.md)介绍内置提供商、其他提供商和自定义 OpenAI 兼容端点。

## 选择工作区

点击**选择工作区**，添加启动 `crypto-harness` 时所在的项目目录，然后选中它。选中工作区前，会话输入框不可用。

## 运行任务

启动一个会话并发送：

> Summarize this repository and identify its main packages.

Agent（智能体）可以读取和编辑工作区文件、运行命令、委派工作并维护计划。如果根据当前权限策略，某项操作需要审批，Web UI 会先询问你。

## 继续使用

- [配置模型](./providers.zh.md)
- [导入对话](./deepseek-chat-import.zh.md)
- [使用自动电脑操作](./computer-use.zh.md)
- [添加密码分析插件](./cryptanalysis.zh.md)
- [在 Session 之间发送消息](../session-control.zh.md)
- [使用 Python SDK](./python-sdk.zh.md)
- [在反向代理之后发布 Web UI](./public-deployments.zh.md)
- [卸载桌面端](./desktop-uninstall-cleanup.zh.md)
- [使用其他 CLI 模式](../../../apps/cli/README.zh.md)
- [开发插件](../develop/basic/index.zh.md)
