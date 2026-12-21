---
description: "密码分析包组：团队编写的技能和配置的本地工具如何接入 Crypto Harness，供选择或维护该能力族的读者使用。"
kind: "package-group"
---

# cryptanalysis/ —— 密码分析能力插件

[English](README.md) | 中文

## 概述

该包组承载密码分析能力，不把领域方法写入核心 harness。`skill-cryptanalysis` 随包提供并发现覆盖 11 个家族的 12 个 PQAgent 技能目录，`tool-cryptanalysis-local` 将配置的本地命令暴露为带参数验证的模型工具，`bundle-cryptanalysis` 在默认 Web profile 中挂载技能层，并随包提供按需启用的 PQAgent 覆盖层。默认命令适配器保持禁用；部署方负责容器工具链、工作区、执行限制和凭据。

## 目录

- [包](#packages)
- [相关文档](#related-documentation)
- [开发注记](#dev-note)

-----

<a id="packages"></a>
## 包

| 包 | 作用 |
|---|---|
| [`skill-cryptanalysis/`](skill-cryptanalysis/README.zh.md) | 随包提供并发现 PQAgent 技能目录或替代资源根目录 |
| [`tool-cryptanalysis-local/`](tool-cryptanalysis-local/README.zh.md) | 将配置的本地命令暴露为遵循权限语义的模型工具 |
| [`bundle-cryptanalysis/`](bundle-cryptanalysis/README.zh.md) | 为 Web 添加技能层，并随包提供按需启用的 PQAgent 工具覆盖层 |

<a id="related-documentation"></a>
## 相关文档

- [密码分析插件集成](../../docs/user/guide/cryptanalysis.zh.md)——部署、团队替换、权限和安全指南。
- [密码分析子系统](../../docs/subsystems/cryptanalysis.zh.md)——插件职责、发现、命令执行、profile 组合和安全规则。
- [技能包族](../skill/README.zh.md)——随包提供方如何加入会话技能目录。

<a id="dev-note"></a>
## 开发备注

无。
