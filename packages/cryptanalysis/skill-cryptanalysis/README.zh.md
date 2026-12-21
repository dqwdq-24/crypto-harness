---
description: "从随包资源或配置的绝对根目录提供并发现 12 个 PQAgent 密码分析技能。"
kind: "package-reference"
---

# @deepseek-ai/dsh-skill-cryptanalysis

[English](README.md) | 中文

## 概述

让密码分析 `SKILL.md` 说明可从随包资源或部署方拥有的目录进入共享技能目录。本包随包提供覆盖 11 个家族的 12 个 PQAgent 技能，包括规范的格密码目录和旧的 attice 别名；每个技能都把参考资料、脚本、示例、测试、报告模板和 agent 元数据放在一起。目录只暴露摘要供发现，并在调用后加载正文。当部署方拥有经批准的技能树时设置 `assetRoot`，并单独提供外部分析工具。

## 目录

- [使用本包](#use-this-package)
- [随包技能](#bundled-skills)
- [理解实现](#understand-the-implementation)
- [进一步探索](#further-exploration)
- [模型体验](#model-experience)
- [已知限制和待办工作](#known-limitations-and-deferred-work)
- [开发注记](#dev-note)

-----

<a id="use-this-package"></a>
## 使用本包

将插件与技能注册表和技能工具一起挂载。生成的[配置目录](../../../docs/config-catalog.zh.md#deepseek-aidsh-skill-cryptanalysis)给出每个字段及其约束。

```yaml
- name: '@deepseek-ai/dsh-skill'
- name: '@deepseek-ai/dsh-skill-cryptanalysis'
  config:
    assetRoot: /opt/pqagent/skill-release/skills
- name: '@deepseek-ai/dsh-tool-skill'
```

`assetRoot` 的每个直接子目录是一个技能，其中必须包含 `SKILL.md`。其 frontmatter 的 `name` 必须与目录一致，`description` 必填，`whenToUse`、`disable-model-invocation`、`user-invocable` 和 `metadata` 遵循与文件系统技能相同的加载契约。省略 `assetRoot` 时使用本插件随包提供的资源。加载正文中的相对引用从该技能目录解析。

将 `assetRoot` 设为 `/opt/pqagent/skill-release/skills` 等绝对目录，可替换该提供方的随包列表。不要在 `assetRoot` 下直接放置参考目录；每个直接子项都必须是有效技能文件夹。HMR 未重载包时，修改随包资源后需重启应用或重载插件。

<a id="bundled-skills"></a>
## 随包技能

本包包含 PQAgent Skills 2026.10.20 发布中的 12 个技能目录，覆盖 11 个家族：

| 家族 | 随包技能目录 |
|---|---|
| 格 | `lattice-cryptography-security-skill`（规范）、`attice-cryptography-security-skill`（旧别名） |
| 编码 | `code-based-cryptography-security-skill` |
| 哈希 | `hash-cryptography-security-skill` |
| HQC | `hqc-security-assessment-skill` |
| 同源 | `isogeny-cryptography-security-skill` |
| MPC-in-the-head | `mpc-in-the-head-security-skill` |
| 多变量 | `multivariate-cryptography-security-skill` |
| 后量子密钥交换 | `post-quantum-key-exchange-security-skill` |
| 对称密码 | `symmetric-cryptography-security-skill` |
| UOV | `uov-security-assessment-skill` |
| 形式化验证 | `crypto-paper-formal-verifier` |

两个格密码目录包含相同说明，只有 frontmatter 的 `name` 不同，以便两种历史拼写都能解析。全部 12 个 `SKILL.md` 都具有非空描述且未设置调用限制，因此每个随包技能都可由模型和用户调用。

本包保留上游方法、报告契约、夹具、参考资料、脚本、示例、测试、集成说明和 agent 元数据。只有三个 Python 辅助脚本与原发布不同：对称密码技能中的 `check_docker.py` 和 `check_toolchain.py` 通过 `PQAGENT_ROOT` 解析运行时，默认 `/opt/pqagent`；形式化验证器中的 `check_formal_tools.py` 通过同一变量解析 `source-manifest.json`，并明确回退到源代码历史。无缓存的随包内容省略 `__pycache__`、`.pytest_cache`、`.tmp_render_check` 和 `.DS_Store`。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

提供方按排序列出直接子目录，并在目录发现和加载时分别读取每个 `SKILL.md`。有效文件成为使用标准随包优先级的候选，带有目录资源基址和来自 frontmatter 的调用控制。缺失或无效文件会从目录省略，并对每种不同失败记录一次警告；临时文件系统故障会使目录不完整，以便注册表重试。

| 文件 | 作用 |
|---|---|
| [`src/index.ts`](src/index.ts) | 配置 schema、frontmatter 验证、提供方注册、发现和加载 |
| [`assets/lattice-cryptography-security-skill/SKILL.md`](assets/lattice-cryptography-security-skill/SKILL.md) | 12 个随包技能树及其相对资源的示例入口 |
| [`tests/skill-cryptanalysis.spec.ts`](tests/skill-cryptanalysis.spec.ts) | 目录发现、正文加载、替代根目录、销毁、配置和经适配的 Python 辅助脚本测试 |

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [技能子系统](../../../docs/subsystems/skills.zh.md)——提供方发现、优先级、目录发布和加载语义。
- [密码分析集成指南](../../../docs/user/guide/cryptanalysis.zh.md)——容器工具链、`assetRoot` 和部署流程。
- [密码分析包组](../README.zh.md)——适配器和 bundle 组合。

-----

<a id="model-experience"></a>
## 模型体验

模型通过共享技能目录和 `skill` 工具发现全部 12 个随包技能摘要，并且只在加载某个技能后接收其完整正文。

#### KV Cache 影响

目录变化使后续技能目录消息失效，已加载技能正文则追加到 Session 历史。修改单个正文不会改写已记录结果或稳定系统提示词。

## 已知限制和待办工作

<a id="known-limitations-and-deferred-work"></a>

- 本包提供技能说明和资源，不提供技能调用的 Sage、形式化验证、编译器、模糊测试或 PDF 工具。
- 经适配的运行时和 manifest 查询默认使用 `/opt/pqagent`；使用其他根目录的部署必须提供所需文件并设置 `PQAGENT_ROOT`。
- 旧 attice 目录有意重复规范的格密码家族，以保持拼写兼容。
- 仅支持直接子目录布局，不支持递归嵌套技能树。
- 资源目录从本地文件系统读取，不会复制到远程执行主机。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者工作上下文——点击展开</summary>

无。

</details>
