# 密码分析插件

[English](cryptanalysis.md) | 中文

## 概述

Crypto Harness 以 Cordis 包加载密码分析能力，而不是把团队方法硬编码进核心。默认 Web profile 挂载覆盖 11 个家族的 12 个随包 PQAgent 技能目录，并以禁用状态插入本地命令适配器。当部署提供 PQAgent 容器工具和已存在可写工作区时，按需启用的 `pqagent.patch.yml` 覆盖层会启用 `pqagent_doctor` 和 `pqagent_read_pdf`。这些工具在运行 Crypto Harness 的主机上执行；网络隔离、容器内容和按用户隔离仍由部署方负责。

## 目录

- [包布局](#package-layout)
- [随包技能](#packaged-skills)
- [使用 PQAgent 容器](#use-the-pqagent-container)
- [配置本地工具](#configure-local-tools)
- [权限、隔离与云安全](#permissions-isolation-and-cloud-security)
- [启用或禁用 bundle](#enable-or-disable-the-bundle)
- [集成清单](#integration-checklist)
- [进一步探索](#further-exploration)

<a id="package-layout"></a>
## 包布局

能力位于 `packages/cryptanalysis/`。`skill-cryptanalysis` 随包提供并发现技能，`tool-cryptanalysis-local` 将配置的本地命令映射为模型工具，`bundle-cryptanalysis` 把两行插入 profile。[包组](../../../packages/cryptanalysis/README.zh.md)链接每个包的契约和生成的配置目录。

新建的 `web` profile 在 `@deepseek-ai/dsh-web-app` 之后加载 `@deepseek-ai/dsh-bundle-cryptanalysis`。在此 bundle 进入 Web 模板前创建的 profile 会保留已保存的 bundle 列表；请将该 bundle 加入该 profile，或者把其 `cordis.patch.yml` 中的两行复制到后续覆盖层。

<a id="packaged-skills"></a>
## 随包技能

每个技能是一个直接子目录，其中包含 `SKILL.md`。目录名和 YAML frontmatter 中的 `name` 必须一致；`description` 必填。可选的 `whenToUse`、`metadata`、`disable-model-invocation` 和 `user-invocable` 字段遵循共享技能契约。加载正文可通过相对路径引用同目录脚本或参考资料，相对路径从该技能目录解析。

本包包含 PQAgent Skills 2026.10.20 发布中的 12 个技能目录：`attice-cryptography-security-skill`、`code-based-cryptography-security-skill`、`crypto-paper-formal-verifier`、`hash-cryptography-security-skill`、`hqc-security-assessment-skill`、`isogeny-cryptography-security-skill`、`lattice-cryptography-security-skill`、`mpc-in-the-head-security-skill`、`multivariate-cryptography-security-skill`、`post-quantum-key-exchange-security-skill`、`symmetric-cryptography-security-skill` 和 `uov-security-assessment-skill`。它们覆盖 11 个家族，因为 `attice-cryptography-security-skill` 是规范目录 `lattice-cryptography-security-skill` 的旧拼写兼容别名；该别名具有相同说明，只有 frontmatter 名称不同，因此无需重复加载两者。

全部 12 个技能都具有非空描述，并可由模型和用户调用。除 [使用 PQAgent 容器](#use-the-pqagent-container)中说明的三处辅助脚本路径适配外，其方法、报告契约、夹具、参考资料、脚本、示例、测试、集成说明和 agent 元数据均按原发布保留。

省略 `assetRoot` 时使用这 12 个随包目录。将 `assetRoot` 设为绝对外部目录，例如 PQAgent 镜像中的 `/opt/pqagent/skill-release/skills`，可用部署方拥有的技能目录替换该提供方的列表：

```yaml
- id: skill-cryptanalysis
  config:
    assetRoot: /opt/pqagent/skill-release/skills
```

替换目录只能包含直接技能文件夹；不要把参考或素材目录直接放在 `assetRoot` 下。

<a id="use-the-pqagent-container"></a>
## 使用 PQAgent 容器

`pqagent-security:2026.10.20-web-r2` 镜像提供 `/opt/pqagent/runtime`、`/opt/pqagent/bin/pqagent`、`/opt/pqagent/venv`、`/opt/pqagent/source-manifest.json` 和 `/opt/pqagent/skill-release/skills`。它还在 `PATH` 上提供 `pqagent-read-pdf`、Poppler（`pdfinfo`、`pdftotext`、`pdftoppm`）、具有 `eng` 和 `chi_sim` 语言数据的 Tesseract，以及 Python 3.12、GCC、G++、Clang、Cppcheck、Valgrind、AFL++、CMake、Ninja、OpenSSL、Z3、fplll、EasyCrypt、Why3、Alt-Ergo、CryptoVerif、ProVerif、Rocq、Isabelle、Tamarin 和 Maude 等分析可执行程序。`pqagent doctor` 检查可用性；可用性检查成功不能证明提交的算法。

按需启用的覆盖层定位已禁用的 `tool-cryptanalysis-local` 行，不修改 `cordis.patch.yml`，因此默认 Web 组合不会因它增加工具。在源码检出目录中，可在默认 Web 层之后应用：

```sh
crypto-harness --profile web \
  --patch packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
```

已安装包以 `@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml` 导出并随包发布同一文件。在能够看到已安装包的项目或 profile 中解析该导出：

```sh
crypto-harness --profile web \
  --patch "$(node -p "require.resolve('@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml')")"
```

覆盖层根据 `PQAGENT_WORKSPACE` 设置每个工具的 `workingDirectory`，默认值为 `/workspace/results`。启动 profile 时，将变量设为已存在的绝对目录：

```sh
PQAGENT_WORKSPACE=/srv/pqagent/results \
  crypto-harness --profile web --patch packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
```

适配器在注册任何工具前解析 `PATH` 上的 `pqagent` 和 `pqagent-read-pdf` 并检查工作目录。缺少可执行文件或目录会使适配器行失败且不暴露任何 PQAgent 工具；请在启动前修正 `PATH` 或 `PQAGENT_WORKSPACE`。

经适配的 Python 辅助脚本默认使用 `/opt/pqagent`，并在部署把工具链放在其他位置时遵循 `PQAGENT_ROOT`。对称密码技能中的 `check_docker.py` 和 `check_toolchain.py` 要求 `<root>/runtime/container_inventory.py`，缺失时会以可操作的错误信息退出。形式化验证器的 `check_formal_tools.py` 读取 `<root>/source-manifest.json`，并在可选 manifest 缺失时给出明确提示并回退到已安装源代码历史。`PQAGENT_ROOT` 不会改写镜像提供包装脚本内部硬编码的路径；其他根目录还必须在 `PATH` 上提供所需命令。

当容器镜像、`PATH` 或已安装工具链可能不完整，且分析前需要就绪报告时，使用 `pqagent_doctor`。它以只读权限注册，每条输出流上限为 262,144 字节。

检查 PDF 规范、论文或参数文档前，使用 `pqagent_read_pdf`。提供 PDF 和一个尚不存在的新输出目录；命令会写入 `text.txt`、逐页文本以及记录源文件哈希、页数和每页提取方式的 `extraction.json`。`ocr` 接受 `auto`、`always` 或 `never`；`language` 默认 `eng+chi_sim`；`maxPages` 默认 500。自动模式只对字母数字字符少于 20 个的页面使用 OCR，因此遇到损坏的文字层或漏读图片的混合文档时，请使用新输出目录和 `ocr: always` 重试。公式、下标、矩阵、参数和表格必须对照原始页面核实；OCR 只是近似结果。

`tool-cryptanalysis-local` 只接受映射为独立 argv 元素的字符串、整数、数值和布尔标量参数。两个 PQAgent 命令符合这一模型。技能调用的许多分析程序仍是通过 Bash 执行的工具，其参数遵循 shell 工具的 Session 策略，而不是本适配器中的配置条目；当操作需要数组、文件、JSON 对象、stdin 协议、流式进度或远程执行主机时，应使用专用适配器。

<a id="configure-local-tools"></a>
## 配置本地工具

启用 `tool-cryptanalysis-local`，并为每个命令添加一个 `tools` 条目。[适配器契约](../../../packages/cryptanalysis/tool-cryptanalysis-local/README.zh.md)定义所有字段、参数绑定规则、错误代码和限制，生成的[配置目录](../../config-catalog.zh.md#deepseek-aidsh-tool-cryptanalysis-local)拥有可接受的值和边界。

`baseArgs` 位于模型绑定参数之前。每个模型值成为独立 argv 元素，绝不经过 shell 语法。适配器拒绝未知、缺失或类型错误的参数，分别限制每条捕获流，并以 JSON 返回 `{ exitCode, stdout, stderr }`。调用与结果经过正常工具注册流程，因此模型可见输入和输出可从 Session 历史重建。`envAllowlist` 指定子进程服务完成常规清理后复制的服务器环境变量名称；值在调用时读取，绝不进入配置、工具参数或诊断。

<a id="permissions-isolation-and-cloud-security"></a>
## 权限、隔离与云安全

`permissionMode` 是该配置命令可获得的最大文件访问权限。如果 Session 当前策略更窄，进程启动前需要通过共享审批服务获得一次性批准；如果当前策略更宽，则收窄到配置模式。模型无法通过工具参数提升权限，审批不可用或被拒绝时不会执行。覆盖层为 `pqagent_doctor` 授予只读权限，为 `pqagent_read_pdf` 授予工作区写入权限，并使用空环境允许列表。

在 `read-only` 和 `workspace-write` 下，适配器通过配置的沙箱提供方约束精确 argv，再通过 `ctx.subprocess` 启动由提供方管理的进程范围。完成、超时、取消或服务销毁时，它会等待该范围终止。沙箱控制文件影响，不控制网络访问或进程可见性，因此部署方仍须隔离网络和主机资源。应以非特权账号运行工具，将二进制和脚本放在模型可写工作区之外，只读挂载输入，并在可写工作区中为每个任务分配独立结果目录。

进程内 crypto tenant 策略不是 agent 工具的操作系统隔离边界。已认证用户共享 Harness 操作系统用户；只要操作系统允许，agent、Bash 和配置工具可以读取租户工作区之外的路径或共享凭据文件。对于不可信用户，应为每个租户部署独立 Harness 进程和操作系统用户，或为每个租户部署具有独立可写卷和凭据存储的容器，并将每个已认证用户路由到正确实例。[crypto tenant 子系统](../../subsystems/crypto-tenant.zh.md#known-limitations)拥有完整的隔离限制。

参考镜像当前包含 Node 22.22.2 和 Harness 运行时 0.1.7-rc.2。该 Node 版本不满足当前检出的 `^24.22.3 || >=26.13.1` 引擎范围，因此即使镜像可以运行其内置参考运行时，把本仓库的 Harness 打包进容器仍需要兼容的 Node 运行时。

<a id="enable-or-disable-the-bundle"></a>
## 启用或禁用 bundle

默认 Web 层启用 `skill-cryptanalysis`，并以禁用状态插入 `tool-cryptanalysis-local`。`pqagent.patch.yml` 是后续行级覆盖层；它不是 bundle 声明的 `cordis.patch.yml`，也绝不会被隐式加载。仅在已准备 PQAgent 可执行文件和工作区的部署中应用它。

要关闭随包能力，或在应用 PQAgent 覆盖层后禁用适配器，可应用后续补丁禁用所需行：

```yaml
- id: skill-cryptanalysis
  disabled: true
- id: tool-cryptanalysis-local
  disabled: true
```

从 profile 的有序 bundle 列表中移除本 bundle 可避免加载任一行。后续补丁按 profile 顺序覆盖，因此放在 `pqagent.patch.yml` 之后的禁用覆盖层可以在不修改已安装 bundle 的情况下移除其工具。

<a id="integration-checklist"></a>
## 集成清单

生产使用前，部署方必须：

- 提供包含所需可执行文件和工具链的镜像；当本检出在容器内运行时，还须包含兼容的 Node 运行时。
- 决定使用随包的 12 个技能还是经批准的 `assetRoot`，然后用 `pqagent_doctor` 验证所选集合。
- 创建配置的 `PQAGENT_WORKSPACE` 目录，只读挂载输入，并在可写结果卷下为每个任务分配新输出目录。
- 仅在基础行存在后应用 `pqagent.patch.yml`，并在这些前提满足前保持默认组合不含 PQAgent 工具。
- 对不可信多用户部署使用非特权操作系统账号、明确网络策略以及按用户隔离的容器或进程。
- 通过服务器端秘密注入提供凭据，并在 `envAllowlist` 中只允许必需变量名；绝不要把值写入配置、提示词、工具参数或输出。

<a id="further-exploration"></a>
## 进一步探索

- [密码分析包组](../../../packages/cryptanalysis/README.zh.md)——包契约、随包技能和模型影响。
- [工具适配器契约](../../../packages/cryptanalysis/tool-cryptanalysis-local/README.zh.md)——标量参数绑定、沙箱行为与进程限制。
- [技能子系统](../../subsystems/skills.zh.md)——目录、调用策略和资源加载。
- [Crypto tenant 子系统](../../subsystems/crypto-tenant.zh.md)——共享操作系统用户限制与部署指导。
- [子进程子系统](../../subsystems/subprocess.zh.md)——进程范围、输出捕获和环境清理。

## 开发注记

无。
