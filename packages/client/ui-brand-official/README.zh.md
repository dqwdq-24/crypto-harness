---
description: "Web 客户端的 Crypto Harness 侧栏品牌、欢迎页标记与装饰性首页背景。"
kind: "package-reference"
---

# @deepseek-ai/dsh-client-ui-brand-official

[English](README.md) | 中文

## 概述

随产品提供的 Web 与 Desktop 组合默认加载本包。它在侧栏展示 Crypto Harness 标志与产品名，并在空白首页绘制低对比度装饰背景，不改变界面正文字体。

所有客户端构建 profile 都获得同一套品牌。本包只占用现有品牌 slot，不增加模型请求、设置或需要单独安装的 bundle。

## 目录

- [使用本包](#use-this-package)
- [理解实现](#understand-the-implementation)
- [进一步探索](#further-exploration)
- [模型体验](#model-experience)
- [已知限制与延期工作](#known-limitations-and-deferred-work)

-----

<a id="use-this-package"></a>
## 使用本包

随产品提供的 Web 与 Desktop 组合已挂载本包。品牌不需要配置选择，`DSH_CLIENT_BUILD_PROFILE` 不再门控侧栏或首页图形。

侧栏在易读的“Crypto Harness”名称旁显示裁剪后的 `crypto-logo-white.jpg` 环形标志。空白首页在标题旁显示同一标志，并在内容后方仅绘制低对比度的装饰网格。

首页图案是静态、随主题变化且不可交互的装饰，并从辅助技术中隐藏。它保持在窄视口内，并在空白首页被 Session 替换时移除。

### 替换品牌

自有身份的部署不组合本包，而是组合另一个占用 `sidebar.brand.mark`、`sidebar.brand.name`、`conversation.hero.brand.mark` 与 `conversation.hero.frame` 的包。占用声明的 slot 是唯一的组合路径。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

浏览器半部通过声明感知的 `ctx.slots.inject()` 调用注册全部四个占用项。注册会等待对应 slot 的声明，在卸载时原子撤回，因此不依赖激活顺序或 HMR。

包内标志文件是规范源 `assets/crypto-logo-white.jpg` 的副本；`assets/brand/` 下的派生图标同样来自该源。图案使用主题对比 token 与装饰网格适配明暗主题；它不持有 canvas、观察器、计时器或输入处理器。Host 半部是空的 Loader 席位。

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [ui-sidebar](../ui-sidebar/README.zh.md)——声明并确定侧栏品牌 slot 的尺寸。
- [ui-conversation](../ui-conversation/README.zh.md)——声明欢迎页标记与 frame 层。
- [Web 客户端架构](../../../docs/subsystems/web-client.zh.md)——解释浏览器插件组合。

-----

<a id="model-experience"></a>
## 模型体验

无，因为本包只贡献浏览器呈现。

#### KV Cache 影响

无；本包既不组装也不发送提供方请求。

## 已知限制与延期工作

<a id="known-limitations-and-deferred-work"></a>

- 首页背景仅作装饰，不包含字标图片；紧凑导航只显示标志与产品名。

### 开发备注

无。
