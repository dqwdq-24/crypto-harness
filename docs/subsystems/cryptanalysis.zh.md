# 密码分析能力插件

[English](cryptanalysis.md) | 中文

密码分析子系统在 Crypto Harness 中随包提供 PQAgent 评测技能，并把部署配置的本地命令暴露为模型工具，而不把领域方法写入核心 harness。默认 Web profile 启用随包技能提供方，并让命令适配器保持禁用。独立的按需覆盖层为提供所需工具的镜像配置 PQAgent doctor 和 PDF 读取命令。

## 目录

- [架构](#architecture)
- [技能发现](#skill-discovery)
- [本地命令工具](#local-command-tools)
- [Profile 组合](#profile-composition)
- [安全与所有权](#security-and-ownership)
- [已知限制](#known-limitations)
- [进一步阅读](#further-exploration)

-----

<a id="architecture"></a>
## 架构

| 包 | 职责 |
|---|---|
| [`skill-cryptanalysis`](../../packages/cryptanalysis/skill-cryptanalysis/README.zh.md) | 向 `ctx.skills` 注册随包技能提供方，并从随包资源或配置的绝对根目录加载直接技能目录。 |
| [`tool-cryptanalysis-local`](../../packages/cryptanalysis/tool-cryptanalysis-local/README.zh.md) | 向 `ctx.tools` 注册配置的本地命令，将声明的标量参数映射为 argv，并使用共享的审批、沙箱和子进程服务。 |
| [`bundle-cryptanalysis`](../../packages/cryptanalysis/bundle-cryptanalysis/README.zh.md) | 在 profile 中插入启用的技能提供方和禁用的本地命令适配器，并随包提供按需启用的 PQAgent 覆盖层。 |

这些包扩展共享的[技能](skills.zh.md)、[工具](tools.zh.md)、[审批](approval.zh.md)、[沙箱](sandbox.zh.md)和[子进程](subprocess.zh.md)子系统。它们不增加单独的密码分析服务或事件作用域，因此该子系统的所有者页面没有生成的 Cordis API。

-----

<a id="skill-discovery"></a>
## 技能发现

配置技能根目录下的每个直接子目录表示一个技能，并且必须包含 `SKILL.md`。目录名必须与 frontmatter 的 `name` 一致，`description` 为必填项，调用标志和元数据遵循共享技能约定。加载正文中的相对资源从该技能目录解析。

随包提供方扫描覆盖 11 个家族的 12 个技能目录：格、编码、哈希、HQC、同源、MPC-in-the-head、多变量、后量子密钥交换、对称密码、UOV 和论文形式化验证。旧拼写 `attice-cryptography-security-skill` 与规范目录 `lattice-cryptography-security-skill` 一同保留；两者说明相同，只有 frontmatter 名称不同。全部 12 个随包条目均可由模型和用户调用。

省略 `assetRoot` 时选择随包资源。将其设为 `/opt/pqagent/skill-release/skills` 等绝对目录会在不修改 harness 的情况下替换提供方的发现根目录。技能摘要进入 Session 目录；完整正文和引用资源只在共享 `skill` 工具加载时读取。

-----

<a id="local-command-tools"></a>
## 本地命令工具

`tools` 中的每个条目声明模型可见名称、描述、标量参数、可执行文件、固定参数、工作目录、超时、终止宽限时间、输出限制、权限模式和环境允许列表。[配置目录](../config-catalog.zh.md#deepseek-aidsh-tool-cryptanalysis-local)是接受字段和边界值的权威说明。

适配器在注册任何工具前校验全部配置条目，并解析每个可执行文件和工作目录。一次调用会校验参数，将每个声明值映射为独立的 argv 元素而不经过 shell 解析，根据 Session 策略收窄配置的权限模式，在需要时请求一次性审批，并在启动由提供方管理的进程范围前约束 argv。正常完成、超时、取消和销毁都会等待该进程范围结束。

按需启用的 `bundle-cryptanalysis/pqagent.patch.yml` 覆盖层提供两个标量命令条目。`pqagent_doctor` 以无模型参数运行 `pqagent doctor`，使用只读权限、120,000 ms 超时、1,000 ms 终止宽限和每条输出流 262,144 字节上限。`pqagent_read_pdf` 将 `pdf` 和 `output` 映射为必填位置参数，将 `ocr`、`language` 和 `maxPages` 映射为可选 `--ocr`、`--language` 和 `--max-pages` 选项，使用工作区写入权限、300,000 ms 超时和每条流 65,536 字节上限。两者都使用 `PQAGENT_WORKSPACE` 指定的已存在工作目录，默认 `/workspace/results`，并采用空环境允许列表。

每个捕获流分别受大小限制。非零退出、信号终止、超时、输出溢出、无效参数、沙箱不可用和进程失败均保留为不同结果。`CryptanalysisToolError` 为适配器失败提供稳定的 `CRYPTANALYSIS_*` 错误码；参数校验使用共享 `ToolArgsError`。技能通过 Bash 调用的分析程序不是本适配器中的条目，而是遵循 shell 工具策略。

-----

<a id="profile-composition"></a>
## Profile 组合

`bundle-cryptanalysis` 通过其声明的 `cordis.patch.yml` 插入默认启用的 `skill-cryptanalysis` 和默认禁用的 `tool-cryptanalysis-local`。未提供部署方拥有的可执行文件解析结果、已存在工作目录、限制和权限时，不会启用任何命令。

`pqagent.patch.yml` 被导出并随包发布，但不是 bundle 声明的补丁，因此绝不会自动加载。后续 `--patch` 覆盖层定位现有 `tool-cryptanalysis-local` 行，将其状态改为启用并替换完整配置。当部署希望使用镜像中的技能目录而不是随包资源时，另一次后续补丁可设置 `skill-cryptanalysis.assetRoot`。

[密码分析集成指南](../user/guide/cryptanalysis.zh.md)拥有部署示例、容器要求、启用、禁用和操作检查。

-----

<a id="security-and-ownership"></a>
## 安全与所有权

配置的权限模式是该命令允许的最大文件访问范围。更窄的 Session 策略要求执行前审批；更宽的 Session 策略会收窄到配置模式。模型无法通过工具参数扩大该模式。沙箱约束文件影响，但不会隔离网络访问或进程可见性。

PQAgent 覆盖层要求镜像在 `PATH` 上提供 `pqagent` 和 `pqagent-read-pdf`，并提供 `/opt/pqagent/runtime`、`/opt/pqagent/source-manifest.json`、所选技能使用的分析工具链，以及用于 PDF 提取的 Poppler 和 Tesseract 语言数据。参考镜像 `pqagent-security:2026.10.20-web-r2` 包含这些组件。随包的 Python 辅助脚本默认使用 `/opt/pqagent` 并遵循 `PQAGENT_ROOT`；缺失运行时文件时会产生可操作的错误或源代码历史回退，而不是难以理解的 traceback。

`envAllowlist` 只包含环境变量名，不包含值。子进程服务首先移除形似密钥的变量和 harness 变量；适配器随后只从服务器环境复制指定变量。PQAgent 覆盖层有意不允许注入任何环境值。凭据必须来自服务器端秘密注入，绝不能进入配置、提示词、工具参数、stdout 或 stderr。

本地适配器在 Harness 主机上执行，进程内 crypto tenant 策略不会隔离 agent 进程。所有浏览器用户共享 Harness 操作系统用户，因此 agent 和会话 shell 工具可以访问该操作系统用户可读的路径，包括共享凭据文件。不可信多用户部署要求每个租户拥有独立 Harness 进程和操作系统用户，或拥有独立可写卷和凭据存储的容器。[crypto tenant 子系统](crypto-tenant.zh.md#known-limitations)拥有执行隔离限制。

模型可见的工具定义、调用、结果、技能摘要和已加载技能正文都可以通过共享 Session 日志重建。

-----

<a id="known-limitations"></a>
## 已知限制

- 本包提供技能内容和适配器接线，不提供 PQAgent 二进制、分析工具链或容器镜像。
- 本地适配器只支持字符串、整数、数值和布尔标量参数；数组、文件、JSON 对象、stdin 协议、流式进度和远程执行需要专用适配器。
- 技能说明调用的复杂分析程序通过 Bash 运行，因此不会获得按命令配置的适配器参数或审批提示。
- 环境注入不是秘密存储集成。
- 本地执行在多个浏览器用户之间共享 Harness 操作系统用户；硬隔离需要独立进程、操作系统用户或容器。
- 参考镜像包含 Node 22.22.2，而本仓库要求 `^24.22.3 || >=26.13.1`；把本检出放入容器需要兼容的 Node 运行时。

-----

<a id="further-exploration"></a>
## 进一步阅读

- [密码分析包组](../../packages/cryptanalysis/README.zh.md)——包契约、随包技能和模型影响。
- [密码分析集成指南](../user/guide/cryptanalysis.zh.md)——容器配置、覆盖层使用和部署要求。
- [技能子系统](skills.zh.md)——目录优先级、调用策略和加载语义。
- [Crypto tenant 子系统](crypto-tenant.zh.md)——共享操作系统用户限制与部署指导。

## 开发备注

无。
