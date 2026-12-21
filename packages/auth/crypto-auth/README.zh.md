---
description: "Crypto Harness 的供应商中立浏览器认证与 API 管理平台凭据：local、确定性 Mock 和已校验 external 适配器模式，以及仅限 Host 的模型授权。"
kind: "package-reference"
---

# @deepseek-ai/dsh-crypto-auth

[English](README.md) | 中文

## 概述

`dsh-crypto-auth` 通过 API 管理平台让用户登录，并把其模型网关凭据提供给 Host 请求。它拥有安全浏览器会话、state 与 CSRF 检查、感知额度的刷新、401 失效和 logout 取消。使用 `local` 保留启动 token 访问，使用 `mock` 验证完整流程，或挂载 external 适配器实现真实身份协议。浏览器只看到非机密身份、网关、到期和额度状态。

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

在 Web 组合中挂载 Host 插件。Local 模式是默认值，不登记交互式 Crypto 界面。

### 何时使用

现有启动 token 访问选择 `local`。只有必须验证真实 start、callback、Cookie、Peer、凭据、刷新和 logout 路径的开发和测试才选择 `mock`。只有独立挂载 `CryptoAuthAdapter` 时才选择 `external`；配置或适配器缺失会在加载时失败。

### 最小配置

```yaml
- id: crypto-auth
  name: '@deepseek-ai/dsh-crypto-auth'
  config:
    mode: mock
```

生成的[配置目录](../../../docs/config-catalog.zh.md#deepseek-aidsh-crypto-auth)拥有每个字段、默认值和边界。[子系统 contract](../../../docs/subsystems/crypto-auth.zh.md)拥有外部适配器接口、Cookie 语义、凭据生命周期和集成检查清单。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

服务向 `ctx.connection.authentication` 登记同步 Cookie 验证器，并在 mock 或 external 模式中为每个被接纳的浏览器会话创建一个 `crypto-user` Peer。Local 模式保留启动令牌 owner Peer。公开登录与回调路由只在核心校验 state 和已签名 CSRF Cookie 前保持匿名；成功回调签发独立的已签名会话 Cookie。`cryptoAuth` Remote 命名空间只向该被接纳 Peer 公开状态和显式刷新。

会话与签名密钥记录使用 `ctx.credentials`。模型密钥和不透明适配器 claims 仅限 Host；模型消费方接收请求头、元数据、中止信号和拒绝操作。携带租户 `userId` 的模型请求只能选择该用户的活跃浏览器会话。刷新按会话合并，并在释放请求头前检查额度。

### 源码映射

| 文件 | 职责 |
|---|---|
| [`src/index.ts`](src/index.ts) | 会话接纳、登录完成、凭据授权、刷新与 logout |
| [`src/session-store.ts`](src/session-store.ts) | 已签名 Cookie、待完成 state、凭据支持会话日志、到期与撤销 |
| [`src/adapters.ts`](src/adapters.ts) | 确定性 Mock Provider 与显式失败 external 桩 |
| [`src/http.ts`](src/http.ts) | 匿名浏览器路由、JSON/HTML 失败和品牌资源交付 |
| [`src/types.ts`](src/types.ts) | 适配器、身份、额度、状态与授权类型 |

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [Crypto 认证子系统](../../../docs/subsystems/crypto-auth.zh.md)——完整运行时 contract 与外部集成检查清单。
- [凭据存储](../../credentials/credentials/README.zh.md)——grant 记录与串行读改写。
- [Crypto Platform 模型 Provider](../../llm/llm-crypto-platform/README.zh.md)——随附模型消费方。
- [Web 认证客户端](../../client/ui-crypto-auth/README.zh.md)——已本地化账号与凭据控件。

-----

<a id="model-experience"></a>
## 模型体验

无，因为本包不贡献 prompt、工具或消息内容。它向模型 Provider 提供请求头和结构化失败，由这些 Provider 放入各自的模型可见结果。

#### KV Cache 影响

不失效；凭据与额度元数据绝不进入请求前缀。

## 已知限制与待办

<a id="known-limitations-and-deferred-work"></a>

- **外部协议属于集成工作**——没有内建生产身份或 API 管理端点。
- **每个未绑定模型请求只支持一个 Provider subject**——不同活跃 subject 作为歧义失败，不会选择另一个用户的凭据。
- **待完成登录是进程内的**——多实例部署的 start 与 callback 需要粘性路由。
- **不进行后台撤销轮询**——在验证、刷新或 401 拒绝路径观察 Provider 撤销。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者的工作上下文——点击展开</summary>

无。

</details>
