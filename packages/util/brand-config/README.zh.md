---
description: "供 Host 与 Client 代码共享的无依赖 Crypto Harness 产品名、兼容名称、调色板颜色与资源路径。"
kind: "package-library"
---

# @deepseek-ai/dsh-brand-config

[English](README.md) | 中文

## 概述

`dsh-brand-config` 提供一个冻结的 `BRAND` 值，包含 Crypto Harness 的产品命名、命令与环境变量前缀、主目录与工作区目录名、视觉调色板颜色以及源资源路径，并提供当前名称与兼容环境变量名称的共享读取器。Host 与 Client 包直接读取这些字段，不再重复字面量。该模块不导入任何 Node 内置模块，也不注册任何内容，因此浏览器 bundle 与宿主进程可以共享同一组常量。

## 目录

- [使用此包](#use-this-package)
- [理解实现](#understand-the-implementation)
- [延伸阅读](#further-exploration)
- [已知限制与待办](#known-limitations-and-deferred-work)
- [开发备注](#dev-note)

-----

<a id="use-this-package"></a>
## 使用此包

当包需要当前产品名、命令名、环境变量前缀、主目录名、工作区插件目录名、调色板颜色或品牌资源路径时，导入 `BRAND`。

```ts
import { BRAND, type BrandConfig } from '@deepseek-ai/dsh-brand-config'

const productName: BrandConfig['displayName'] = BRAND.displayName
```

`legacyCliName`、`legacyEnvPrefix`、`legacyHomeDirName` 与 `legacyWorkspacePluginDirName` 字段为迁移代码和提示提供兼容值。旧值不是新渲染文案的替换目标。

`assets` 字段给出由 `assets/crypto-logo-white.jpg` 派生的标志图仓库相对路径。消费应用负责将其映射到自身的部署位置。

对同时具有 `CRYPTO_*` 与旧 `DSH_*` 名称的用户可见设置，使用 `readBrandEnv(env, suffix)`。当前名称优先；当前值缺失或仅含空白时回退到旧名称。结果保留精确值并指出选中的变量，因此调用方无需重复前缀规则即可报告或校验来源。

```ts
import { readBrandEnv } from '@deepseek-ai/dsh-brand-config'

const selected = readBrandEnv(process.env, 'HOME') // CRYPTO_HOME, else DSH_HOME
```

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现内部细节——点击展开</summary>

该包为调色板、资源路径和产品身份定义只读字面量接口。`BRAND`、`BRAND.palette` 与 `BRAND.assets` 在运行时被冻结，因此 JavaScript 消费方无法在模块求值后修改共享身份。

### 源码映射

| 文件 | 职责 |
|---|---|
| [`src/index.ts`](src/index.ts) | 冻结的品牌身份、兼容名称、调色板与资源路径 |

</details>

-----

<a id="further-exploration"></a>
## 延伸阅读

- [品牌决策记录](../../../BRAND.md)——产品命名、定位与视觉决策。
- [品牌表面清单](../../../docs/brand-surface-inventory.zh.md)——经审计的用户可见表面与替换策略。
- [品牌资源生成器](../../../scripts/derive-brand-assets.py)——确定性的图标与标志派生。

-----

## 已知限制与待办

<a id="known-limitations-and-deferred-work"></a>

- **不制定部署策略**——该包通过兼容环境变量名选择传入值，但不读取文件系统状态、不校验路径，也不决定部署公开哪些设置。
- **资源路径是源路径**——该包不打包图片，也不解析部署 URL。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者的工作上下文——点击展开</summary>

无。

</details>
