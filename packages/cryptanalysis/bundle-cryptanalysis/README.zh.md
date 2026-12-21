---
description: "向默认 Web profile 添加随包密码分析技能，并为已准备的容器提供按需启用的 PQAgent 工具覆盖层。"
kind: "package-bundle"
---

# @deepseek-ai/dsh-bundle-cryptanalysis

[English](README.md) | 中文

## 概述

默认 Web profile 包含此层，因此无需修改核心 bundle 即可发现覆盖 11 个家族的 12 个随包 PQAgent 技能。本地命令适配器以禁用状态插入，因为不存在通用可执行路径或工作区。对于 PQAgent 容器，应用随包的 `pqagent.patch.yml` 覆盖层即可启用 `pqagent_doctor` 和 `pqagent_read_pdf`；该覆盖层保持按需启用，不会为默认组合贡献工具。

## 目录

- [使用本包](#use-this-package)
- [理解实现](#understand-the-implementation)
- [进一步探索](#further-exploration)
- [模型体验](#model-experience)
- [已知限制和待办工作](#known-limitations-and-deferred-work)
- [开发注记](#dev-note)

-----

<a id="use-this-package"></a>
## 使用本包

新建的 `web` profile 在 `@deepseek-ai/dsh-web-app` 之后包含 `@deepseek-ai/dsh-bundle-cryptanalysis`。技能行已启用并扫描 12 个随包目录。命令适配器行以禁用状态插入，因为本 bundle 不为部署选择可执行路径、工作目录、限制或权限。

对于已准备的 PQAgent 容器，在默认 Web bundle 之后应用源码检出中的按需覆盖层：

```sh
crypto-harness --profile web \
  --patch packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
```

已安装包以 `@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml` 导出同一文件。在能够解析已安装包的项目或 profile 中：

```sh
crypto-harness --profile web \
  --patch "$(node -p "require.resolve('@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml')")"
```

覆盖层以只读权限启用 `pqagent_doctor`，以工作区写入权限启用 `pqagent_read_pdf`。它要求在 `PATH` 上提供 `pqagent` 和 `pqagent-read-pdf`，并使用 `PQAGENT_WORKSPACE` 指定的已存在工作目录，默认 `/workspace/results`。启动前将变量设为已存在的绝对目录；缺少可执行文件或目录会使适配器行失败且不注册任一工具。

默认技能行读取随包资源。若要改用 PQAgent 镜像中的技能目录，可应用后续行配置，将 `skill-cryptanalysis.assetRoot` 设为 `/opt/pqagent/skill-release/skills`。[密码分析集成指南](../../../docs/user/guide/cryptanalysis.zh.md)拥有容器内容、工具行为和安全要求。

要从部署中移除密码分析能力，可用后续补丁禁用两个行 id：

```yaml
- id: skill-cryptanalysis
  disabled: true
- id: tool-cryptanalysis-local
  disabled: true
```

通过 `crypto-harness --profile web --patch /path/to/cryptanalysis-disabled.patch.yml` 传入该覆盖层。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

[`cordis.patch.yml`](cordis.patch.yml) 是 bundle 声明的补丁，插入两个顶层行。`skill-cryptanalysis` 处于活动状态并贡献 12 个随包技能。`tool-cryptanalysis-local` 以禁用状态插入，因此默认组合没有配置任何命令。bundle 本身没有运行时服务；已加载的行负责所有行为、日志、权限和清理。

[`pqagent.patch.yml`](pqagent.patch.yml) 是额外的导出和发布文件，不是 `dsh.bundle.patch` 目标。它定位现有 `tool-cryptanalysis-local` 行，设置 `disabled: false`，并用 doctor 和 PDF 工具替换完整配置。由于 bundle 声明只指向 `cordis.patch.yml`，profile 绝不会隐式加载 PQAgent 覆盖层。

| 文件 | 作用 |
|---|---|
| [`cordis.patch.yml`](cordis.patch.yml) | 技能提供方和禁用的命令适配器所用的默认 Web 行 |
| [`pqagent.patch.yml`](pqagent.patch.yml) | 按需启用的 PQAgent 容器工具配置 |
| [`tests/bundle-cryptanalysis.spec.ts`](tests/bundle-cryptanalysis.spec.ts) | 默认 Web 成员关系、不变的默认行、包发布和覆盖层存在性 |

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [密码分析集成指南](../../../docs/user/guide/cryptanalysis.zh.md)——容器配置、覆盖层使用和安全。
- [密码分析包组](../README.zh.md)——提供方、适配器和 bundle 职责。
- [密码分析子系统](../../../docs/subsystems/cryptanalysis.zh.md)——组合、权限和执行限制。

-----

<a id="model-experience"></a>
## 模型体验

模型通过技能提供方和任何已启用的本地工具配置接收这些已挂载行拥有的目录和工具 schema。

#### KV Cache 影响

启用、禁用或重新配置某一行会改变其贡献的技能目录或工具定义。此类变化可能使从首个变化的模型可见提示词或 schema token 开始的重用失效。

## 已知限制和待办工作

<a id="known-limitations-and-deferred-work"></a>

- PQAgent 覆盖层要求外部容器镜像提供 `pqagent`、`pqagent-read-pdf`、运行时和分析工具链；本 bundle 不随包提供二进制。
- 覆盖层加载时，`PQAGENT_WORKSPACE` 必须指向已存在的绝对目录。
- 本地适配器只支持标量参数；复杂技能命令仍通过 shell 调用，并遵循 shell 工具策略。
- 本地执行在多个浏览器用户之间共享 Harness 操作系统用户；硬隔离需要按用户的进程、操作系统用户或容器。
- 在此 bundle 进入随包模板前创建的 profile 保留已保存的 bundle 列表；请将本包加入该 profile，或把两个默认行复制到其补丁中。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者工作上下文——点击展开</summary>

无。

</details>
