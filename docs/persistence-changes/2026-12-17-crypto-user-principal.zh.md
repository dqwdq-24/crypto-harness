---
description: "记录持久化类型更改及其兼容性确认。"
kind: persistence-change
---

# 2026-12-17-crypto-user-principal

[English](2026-12-17-crypto-user-principal.md) | 中文

## 概述

当已认证的 Crypto Harness 浏览器用户向自有 Session 提交提示时，把 crypto-user principal 变体加入持久化的 Remote 用户消息来源。

## 目录

- [声明](#declaration)
- [兼容性](#compatibility)
- [验证](#verification)
- [开发备注](#dev-note)

<a id="declaration"></a>
## 声明

```yaml persistence-change
schemaVersion: 1
id: 2026-12-17-crypto-user-principal
baseline: false
changes:
  - root: "event:agent/inbox/spliced"
    previous: "2026-11-25-latest-reminder-source"
    after: "874561617c3fe9f067a589e230191d18f5ca9965c83a7bae500acde49cdcaf94"
    decision: same-version
  - root: "event:developer/message"
    previous: "2026-11-25-latest-reminder-source"
    after: "50db44467270ff9e479fb7f81320225becf49c3964e0071426e286e50dc31e79"
    decision: same-version
  - root: "event:session/title-llm-request"
    previous: "2026-11-25-latest-reminder-source"
    after: "e5f31e85c379d29b5d9ee66ef46aa9f49b6d8197ad8ed64ee0b47f3f1ae4a999"
    decision: same-version
  - root: "event:user/message"
    previous: "2026-11-25-latest-reminder-source"
    after: "e5976eac9aad84cf2fc94738a0df37ae6ca08268d87f59c9801fdd1f4c4311b5"
    decision: same-version
```

<a id="compatibility"></a>
## 兼容性

Owner 与进程内提示省略可选 principal，因此现有 Session 日志与 owner 来源保持不变。新记录保留 source kind 'user'，并增加包含稳定租户用户 ID、Provider 作用域 subject 和可选显示名的 JSON principal；不增加凭据或授权事实。不认识该可选 principal 类型的读取方会将其保留为元数据，并把消息显示为普通用户输入。Crypto Harness 读取方根据持久归属注册表授权，而不信任已记录的 principal；当前读取方也把缺少此变体的旧日志当作 owner 来源输入。SESSION_FORMAT_VERSION 不变。

<a id="verification"></a>
## 验证

crypto-tenant、crypto-auth、llm-crypto-platform、connection、file-upload、session-log-export、session-controller、workspace-controller、workspace-files、terminal-controller、directory-picker、workspace 与 Web 认证 profile 的定向 Vitest 套件：125 个文件、2,289 个测试通过。pnpm run typecheck 的五个门禁全部通过；pnpm run build:check 的两个聚合检查全部通过。

<a id="dev-note"></a>
## 开发备注

无。
