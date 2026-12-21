---
description: "Crypto 认证包组：登录适配器、浏览器会话、租户归属与访问策略、API 平台凭据，以及外部集成检查事项。"
kind: "package-group"
---

# auth/——Crypto 认证与平台凭据

[English](README.md) | 中文

## 概述

该组把 Web 浏览器连接到部署选择的身份提供方和 API 管理平台。`crypto-auth` 拥有已签名浏览器会话、仅限 Host 的平台凭据、模型授权、Mock 适配器和外部适配器 contract。`crypto-tenant` 拥有多用户 Session 与 Workspace 归属、租户工作区根目录，以及已认证浏览器用户的访问策略。真实身份与 API 管理协议仍由单独挂载的实现负责。

## 目录

- [包](#packages)
- [相关文档](#related-documentation)
- [开发备注](#dev-note)

-----

<a id="packages"></a>
## 包

| 包 | 职责 |
|---|---|
| [`crypto-auth/`](crypto-auth/README.zh.md) | 浏览器登录会话、安全 Cookie、凭据存储、模型请求授权与适配器 |
| [`crypto-tenant/`](crypto-tenant/README.zh.md) | 按用户划分的归属、工作区根目录限制，以及 Crypto 浏览器用户的 Remote 访问策略 |

<a id="related-documentation"></a>
## 相关文档

- [Crypto 认证子系统](../../docs/subsystems/crypto-auth.zh.md)——架构、适配器 contract、安全规则和外部集成检查清单。
- [Crypto 租户子系统](../../docs/subsystems/crypto-tenant.zh.md)——principal 模型、归属存储、路径限制和部署限制。
- [凭据存储](../credentials/README.zh.md)——用于签名密钥、会话、Provider claims 和模型 API 密钥的 Host 记录。
- [Crypto Platform 模型 Provider](../llm/llm-crypto-platform/README.zh.md)——消费已授权请求头的模型路由。

<a id="dev-note"></a>
## 开发备注

无。
