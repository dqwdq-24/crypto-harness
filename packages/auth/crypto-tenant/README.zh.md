---
description: "为已通过认证的 Crypto Harness 浏览器用户保存 Session 与 Workspace 归属、限制租户工作区根目录，并登记 Remote 访问策略。"
kind: "package-reference"
---

# @deepseek-ai/dsh-crypto-tenant

[English](README.md) | 中文

## 概述

当一个 Host 服务多个已认证的 Crypto Harness 用户时，该包确保他们不会通过 Remote API 看到彼此的 Session、Workspace、附件或文件。它把每个浏览器用户映射到稳定租户 ID，持久保存 Session 与 Workspace 归属，把目录和文件 UI 操作限制在该用户的工作区根目录内，并登记默认拒绝的访问策略。Local 启动令牌模式仍以单 owner 身份运行并绕过租户限制。

## 目录

- [使用此包](#use-this-package)
- [理解实现](#understand-the-implementation)
- [延伸阅读](#further-exploration)
- [模型体验](#model-experience)
- [已知限制与后续工作](#known-limitations-and-deferred-work)
- [开发备注](#dev-note)

-----

<a id="use-this-package"></a>
## 使用此包

Web 组合会为每个 profile 挂载此服务。交互式认证不需要额外接线：`@deepseek-ai/dsh-crypto-auth` 会把每个 mock 或 external 浏览器会话接纳为 `crypto-user` Peer，本服务则提供 Gateway 读取的策略和归属记录。

### 何时选择

在单 Harness 实例上部署多用户 Web 服务时使用此包。它提供进程内归属与路径检查，并不是操作系统安全边界。如果必须防止用户通过 agent 工具或 Harness OS 用户读取其他用户数据，需要按用户划分容器或 Host 实例。

### 最小配置

```yaml
- name: '@deepseek-ai/dsh-crypto-tenant'
  config:
    tenantsRoot: /var/lib/crypto-harness/tenants
```

生成的[配置目录](../../../docs/config-catalog.zh.md#deepseek-aidsh-crypto-tenant)是字段的权威参考。省略 `tenantsRoot` 时，它在插件加载时解析为 `dshHomePath('tenants')`。

### 归属与访问行为

Crypto Auth 把 `userId` 派生为所配置 Provider 稳定 subject 的小写 SHA-256 十六进制摘要。用户 principal 仍保留 subject 和可选显示名用于归属展示。通过 `session/create` 创建的 Session 归属于调用者，普通 fork 继承源 Session 的归属，带 `parentSession` 的派生 Session 会在 Agent 发布时继承父会话归属。

服务把归属保存在 `crypto_tenant` 存储域中。记录缺失表示无归属：旧版和由 owner 创建的 Session 与 Workspace 对 owner 可见，但对任何 Crypto 用户都不可见。损坏记录会使域启动失败，而不会授予访问权。删除 Workspace 时移除其归属记录；以后实现的 Session 删除路径必须调用 `removeSessionOwner`。

策略授予全局启动读取和创建入口、每个自有 Session 的读取和写入操作，以及每个自有 Workspace 的变更操作。仅限 owner 的设置、插件管理、凭据、账户、MCP、连接器、配置、遥测和原生目录选择端点均未列入，因此会被拒绝。未知端点默认拒绝。

每个用户的工作区根目录是 `<tenantsRoot>/<userId>/workspace`。目录选择器的列举与创建、Workspace 纳管、Session 创建以及 Workspace 文件读取都会解析真实路径，并拒绝路径穿越、逃逸符号链接，以及位于自有 Session 工作区和用户租户根目录之外的路径。原始文件上传与 Session 导出 Fetch 路由会在读写前询问同一个 Remote 访问策略。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现内部细节 — 点击展开</summary>

### 设计概念

用户 ID 是适配器 subject 的确定性摘要，因此归属记录无需保存 Provider 凭据即可跨进程重启保留。单一串行变更链防止两个属主争抢同一 Session 或 Workspace。读取 API 同步读取域的内存表，每次归属变更则先持久化再变为可见。

服务只从自己的存储域读取归属，不会根据路径、Workspace 成员关系或是否存在已认证会话来推断访问权。派生 Session 从记录的父会话继承归属，因为 subagent 与 side conversation 的创建不经过顶层 Session 创建端点。

### 源码地图

| 文件 | 职责 |
|---|---|
| [`src/index.ts`](src/index.ts) | Cordis 服务、持久归属表、路径限制和 Agent 派生归属 |
| [`src/access-policy.ts`](src/access-policy.ts) | `crypto-user` 的默认拒绝角色与快照绑定 |
| [`src/principal.ts`](src/principal.ts) | 用于持久记录和路径段的派生用户 ID 校验 |
| [`src/config.ts`](src/config.ts) | 租户根目录默认值与绝对路径校验 |
| [`src/spec.ts`](src/spec.ts) | `crypto_tenant` 存储域版本与归属结构 |

</details>

-----

<a id="further-exploration"></a>
## 延伸阅读

以下页面说明相邻的归属与访问机制：

- [Crypto 认证](../crypto-auth/README.zh.md) — 登录会话、适配器和按用户选择模型凭据。
- [Crypto 租户子系统](../../../docs/subsystems/crypto-tenant.zh.md) — principal 模型、完整策略、路径限制和部署限制。
- [Remote 访问控制](../../api/remote-access/README.zh.md) — 资源绑定、Gateway 决策、列表过滤和访问快照。
- [Workspace 注册表](../../workspace/workspace/README.zh.md) — 持久 Workspace 标识和 Session 成员关系。

-----

<a id="model-experience"></a>
## 模型体验

### 租户访问控制

#### 模型看到什么

没有内容。此包不登记 `tool`、不注入提示词，也不追加 `session/event`。归属和路径决策留在 Host 中；只有已获准的 Session 操作会进入 Agent 运行时。

#### Token 影响

为零：租户 ID、归属记录或访问决策不会进入模型请求。

#### KV Cache 影响

相互独立：访问检查和归属写入不会修改请求前缀，因此不会使 Provider 缓存复用失效。

## 已知限制与后续工作

<a id="known-limitations-and-deferred-work"></a>

以下限制是 P0 安全边界的一部分，部署文档必须继续明确说明。

- **共享 OS 用户与进程** — 所有租户都以同一个 Harness 操作系统用户运行工具、子进程和 Agent。Agent 工具仍能读取租户根目录外的文件；如果知道路径，也能读取共享的 Host 凭据文件。硬性的密钥与执行隔离要求每个用户独立容器或 Host 实例，并使用独立 OS 用户与凭据存储。
- **应用层路径检查** — Workspace 文件、目录选择以及创建和 fork 入口会强制租户路径限制，但现有 shell、终端、文件系统工具和插件能力仍保留普通 OS 用户访问权限。不要把租户根目录视为操作系统挂载或沙箱。
- **单进程注册表** — 存储域没有跨进程变更推送或分布式变更锁。每个租户注册表只能有一个可写 Host；水平扩展需要共享事务型归属存储，以及粘性或共享认证状态。
- **没有旧数据认领 UI** — 无归属 Session 和 Workspace 仅 owner 可见。已有用户数据的部署需要显式运维迁移来分配归属，不能根据路径或显示名猜测。
- **没有 Session 删除端点** — Agent 正常释放不等于删除，因此 Session 归属记录会在释放后保留。以后实现 Session 删除时，必须在删除历史记录的同一操作中移除归属记录。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者工作上下文 — 点击展开</summary>

无。

</details>
