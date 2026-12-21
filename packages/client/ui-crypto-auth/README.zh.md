---
description: "Crypto 认证在 mock 与 external 模式下的 Web 账号摘要、凭据就绪状态、额度、刷新和退出控件，在 local 启动 token 模式中隐藏。"
kind: "package-reference"
---

# @deepseek-ai/dsh-client-ui-crypto-auth

[English](README.md) | 中文

## 概述

`dsh-client-ui-crypto-auth` 显示已登录的 API 平台用户，以及非机密模型网关、到期、就绪状态和额度。它从侧栏页脚提供显式的凭据刷新和退出操作。Local 模式不渲染任何内容，保留启动 token Web 行为。浏览器绝不接收或渲染模型 API 密钥、Provider claims 或会话 Cookie。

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

Web bundle 无需配置即可挂载本包。Host 的 `crypto-auth` 行注入活跃模式；客户端只在 `mock` 与 `external` 中登记控件。

### 何时使用

与交互式 `crypto-auth` 部署一起使用。Local 启动 token 部署让它保持惰性；不含 Crypto 认证 Host 服务的组合必须移除该行。

### 最小配置

```yaml
- id: ui-crypto-auth
  name: '@deepseek-ai/dsh-client-ui-crypto-auth'
```

本包没有本地 Config 字段。认证模式和公开路由路径通过 [`dsh-crypto-auth`](../../auth/crypto-auth/README.zh.md) 拥有的非机密 `CRYPTO_HARNESS_AUTH_CONFIG` index 注入传入。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

插件通过生成的 `ctx.remote.cryptoAuth` 命名空间读取已认证状态并执行显式刷新。退出登录使用公开同源 logout 路由，让 Host 清除 `HttpOnly` Cookie；客户端从不读取该 Cookie。状态是注入的快照存储，账号对话框使用共享 Button 与 Modal 原语，不拥有全局状态。

所有可见文本、状态标签、操作和失败都使用类型化八语言字典。对话框以文本展示网关 URL、浏览器本地化到期时间和额度元数据，长值会在窄布局中换行。

### 源码映射

| 文件 | 职责 |
|---|---|
| [`src/client/index.ts`](src/client/index.ts) | Remote 状态/刷新、logout fetch、快照状态、slot 登记和 local 模式保护 |
| [`src/client/CryptoAccount.tsx`](src/client/CryptoAccount.tsx) | 侧栏触发器、摘要对话框、禁用/忙碌状态和可见失败 |
| [`src/client/locales.ts`](src/client/locales.ts) | 类型化英语、中文、日语、西班牙语、法语、德语、俄语和葡萄牙语文案 |

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [Crypto 认证子系统](../../../docs/subsystems/crypto-auth.zh.md)——Cookie、凭据与模型授权行为。
- [Crypto 认证 Host 包](../../auth/crypto-auth/README.zh.md)——状态和刷新 Remote 所有者。
- [侧栏 slots](../../client/ui-sidebar/README.zh.md)——触发器使用的页脚操作位置。

-----

<a id="model-experience"></a>
## 模型体验

无，因为本包只渲染 Host 状态，不向模型发送任何内容。

#### KV Cache 影响

不失效；UI 状态不进入模型请求。

## 已知限制与待办

<a id="known-limitations-and-deferred-work"></a>

- **仅限 Web**——Desktop 保留自身呈现，不挂载本包。
- **摘要而非完整账号管理**——注册、购买和 API 密钥管理留在外部 API 管理平台。
- **不显示机密**——对话框有意不能展示、复制或编辑模型 API 密钥。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者的工作上下文——点击展开</summary>

无。

</details>
