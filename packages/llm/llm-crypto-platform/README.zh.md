---
description: "使用已登录 API 管理平台凭据发送 Crypto Harness 模型请求的 Provider 路由，支持配置驱动模型，并显式报告缺失、额度、到期和 401 失败。"
kind: "package-reference"
---

# @deepseek-ai/dsh-llm-crypto-platform

[English](README.md) | 中文

## 概述

`dsh-llm-crypto-platform` 让 Crypto Harness 使用从已登录 API 管理平台获取的网关 URL 和 API 密钥发送模型请求。Provider 路由、显示名称、模型目录、请求限制和重试策略来自配置；凭据只来自 `ctx.cryptoAuth`。未登录、额度耗尽、到期和被拒绝密钥显式失败，绝不使用其他 Provider 的凭据。

## 目录

- [使用本包](#use-this-package)
- [理解实现](#understand-the-implementation)
- [进一步探索](#further-exploration)
- [模型体验](#model-experience)
- [已知限制与待办](#known-limitations-and-deferred-work)
- [开发备注](#dev-note)

-----

<a id="use-this-package"></a>
## 使用本包

当平台适配器已配置且平台网关提供 Messages 兼容协议时，把本 Provider 与 `crypto-auth` 一起挂载。它在默认 Web profile 中禁用。

### 何时使用

模型请求由 API 管理平台付费时选择它。保留的 API 密钥或账号 Provider 用于其各自显式配置的凭据。默认 Web Mock overlay 使用一个本地 Mock 模型启用本 Provider。

### 最小配置

```yaml
- id: llm-crypto-platform
  name: '@deepseek-ai/dsh-llm-crypto-platform'
  config:
    provider: crypto-platform
    displayName: Crypto Platform
    models:
      - id: platform-model
        name: Platform model
        inputModalities: [text]
```

生成的[配置目录](../../../docs/config-catalog.zh.md#deepseek-aidsh-llm-crypto-platform)拥有每个传输字段、默认值和边界。模型列表没有供应商默认值。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

插件复用现有 Messages 适配器传输，但不复用其凭据来源。对于每个模型请求，它从 `ctx.cryptoTenants` 读取 Session 的所属 `userId`，向 `cryptoAuth.connection(signal, userId)` 请求该用户的网关，并使用同一用户调用 `cryptoAuth.authorize(...)`。共享传输使用请求级基 URL。授权提供 logout 中止信号和 401 拒绝回调。Provider 把 `CryptoAuthError` 失败映射为 `LlmError`，不包含回退凭据。

### 源码映射

| 文件 | 职责 |
|---|---|
| [`src/index.ts`](src/index.ts) | Provider 路由、目录配置、凭据桥接、错误映射和模型发现 |

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [Crypto 认证子系统](../../../docs/subsystems/crypto-auth.zh.md)——会话、适配器、额度和 401 行为。
- [Crypto 租户子系统](../../../docs/subsystems/crypto-tenant.zh.md)——Session 归属和按用户选择凭据。
- [Crypto 认证包](../../auth/crypto-auth/README.zh.md)——Host 授权服务。
- [Messages 传输](../../llm/llm-deepseek/README.zh.md)——复用的适配器和请求设置。

-----

<a id="model-experience"></a>
## 模型体验

### 平台认证的模型请求

#### 模型看到什么

每个已配置 `provider` 路由上的请求通过 Messages 兼容传输携带 Conversation 消息。本插件不添加 prompt 文本或工具。未登录、凭据被拒绝和额度耗尽成为带稳定代码的请求错误结果。

#### Token 影响

认证和发现不增加输入 token。配置的模型上下文与输出限制成为后续组装使用的请求元数据。

#### KV Cache 影响

不失效；凭据轮换只改变缓存 prompt 前缀之外的请求头。

## 已知限制与待办

<a id="known-limitations-and-deferred-work"></a>

- **需要 Messages 兼容网关**——随附传输使用 `/v1/messages`；另一种协议需要另一个使用同一授权服务的 LLM 适配器。
- **需要 Session 归属**——交互式模型请求必须指定由 Crypto 用户拥有的 Session；无归属 Session 会以 `ACCOUNT_SIGN_IN_REQUIRED` 失败。
- **默认禁用**——部署必须选择交互认证适配器、提供模型目录并显式启用该行。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者的工作上下文——点击展开</summary>

无。

</details>
