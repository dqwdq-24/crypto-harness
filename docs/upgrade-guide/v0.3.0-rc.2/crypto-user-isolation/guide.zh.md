---
kind: upgrade-guide
description: "Crypto Auth mock 与 external 浏览器用户现在按租户隔离，而不再作为 owner Peer。"
---

# Crypto Auth 浏览器用户现在按租户隔离

[English](guide.md) | 中文

## 变更

在 `mock` 与 `external` 模式中，每个被接纳的浏览器会话过去会创建 `owner` Peer，使所有已登录用户拥有完整 Host 权限。现在它会创建 `crypto-user` Peer，并根据适配器 subject 派生稳定用户 ID。随附 `crypto-tenant` 策略只允许启动读取，以及针对该用户自有 Session 与 Workspace 的操作。设置、插件管理、凭据、账户、MCP、连接器、配置、遥测、自定义 Remote 命名空间和原生目录选择端点在显式加入策略前都会被拒绝。没有归属记录的旧 Session 与 Workspace 仅 owner 可见。

Web 组合现在挂载 `@deepseek-ai/dsh-crypto-tenant`。Crypto 用户的第一个 Workspace、默认 Session 目录、Workspace 纳管、目录选择器浏览、Workspace 文件操作、终端操作以及原始文件上传/导出路由都被限制在 `<tenantsRoot>/<userId>/workspace` 和自有资源内。模型请求会选择所属 Session 用户的已登录凭据。Local 模式保留启动令牌 owner Peer 与现有任意路径行为。

受影响者：使用 `mock` 或 `external` 模式 Crypto Auth 的部署、调用随附允许列表之外 Remote 端点的自定义浏览器插件、依赖每个已登录用户都作为 owner 的自动化，以及期望这些用户的首次 Workspace 位于操作系统 Documents 目录的安装。

## 迁移

1. 对于单用户 Local 部署，保留 `crypto-auth.config.mode: local`。无需迁移数据；启动令牌 owner 保留现有访问权。
2. 对于交互式部署，保留随附 `crypto-tenant` 行，并在可写卷上设置显式绝对 `tenantsRoot`。首次启动前备份 Harness home。现有无归属 Session 与 Workspace 仍仅 owner 可见；在向用户开放部署前，要么为每个用户导出并重新创建所需数据，要么通过 `ctx.cryptoTenants` 分配归属。
3. 审查自定义浏览器插件与脚本。把 owner 专用端点替换为受支持的 Session 或 Workspace 作用域操作，或者把该集成保留在 owner/local profile。在策略允许列表与测试显式覆盖之前，自定义 Remote 命名空间对 `crypto-user` 保持拒绝。
4. 启动 profile，以两个用户登录，并确认各自 `session/list` 与 `workspace/follow` 只包含其自有资源、跨用户变更调用返回 `remote-access/denied`，且每个模型请求使用所属 Session 用户的凭据。
