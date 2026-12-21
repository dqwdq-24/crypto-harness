---
description: "将配置的本地密码分析命令暴露为模型工具，提供参数验证、沙箱策略、审批和有界进程生命周期。"
kind: "package-reference"
---

# @deepseek-ai/dsh-tool-cryptanalysis-local

[English](README.md) | 中文

## 概述

无需向 Crypto Harness 添加工具专用代码，即可把团队的本地命令行工具暴露给模型。每个配置项将声明的标量参数 schema 映射为独立 argv 元素，通过共享沙箱与审批模型应用配置的模式，并经由受管子进程服务运行，同时设置截止时间、输出上限和进程范围清理。真实命令、安全限制、描述和凭据仍由部署方提供。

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

为团队提供的每个命令添加一个 `tools` 条目。生成的[配置目录](../../../docs/config-catalog.zh.md#deepseek-aidsh-tool-cryptanalysis-local)是字段及边界的权威来源。以下示例使用随包的确定性辅助程序展示完整接线；请将名称、描述、路径、参数、限制、权限和允许列表替换为团队值。

```yaml
- name: '@deepseek-ai/dsh-tool-cryptanalysis-local'
  config:
    tools:
      - name: cryptanalysis_helper
        description: Run the configured local helper and return its stdout, stderr, and exit code.
        executable: /usr/bin/node
        baseArgs:
          - /opt/crypto-harness/examples/deterministic-helper.mjs
          - echo
        timeoutMs: 30000
        terminationGraceMs: 1000
        maxOutputBytes: 65536
        workingDirectory: /opt/crypto-harness/work
        permissionMode: workspace-write
        envAllowlist: []
        parameters:
          - name: label
            description: Text value passed to the helper.
            type: string
            required: true
            binding:
              kind: positional
          - name: verbose
            description: Include verbose diagnostics.
            type: boolean
            binding:
              kind: option
              flag: --verbose
```

`executable` 必须是绝对路径或裸可执行文件名；插件在加载时解析该值。`workingDirectory` 必须是已存在的绝对目录。`baseArgs` 位于模型绑定参数之前，参数按声明顺序绑定。字符串、整数、数字或位置布尔值贡献一个值元素；选项贡献标志和值；布尔选项为真时只贡献标志。值绝不会拼接成 shell 命令。

`permissionMode` 是该命令可得到的最大访问权限。若 Session 当前策略更宽，则收窄到此模式；若当前策略更窄，则在任何进程启动前通过共享审批服务请求一次性批准。模型不能经此适配器请求更宽模式。`danger-full-access` 是明确的部署选择，会使该命令跳过文件隔离。

`envAllowlist` 列出在子进程服务执行常规敏感名称和 harness 变量清理后，仍要显式从服务器进程复制的变量。配置中只有名称；值在调用时读取，绝不会进入工具参数、描述或诊断。只列出命令实际需要的变量。

[密码分析 bundle](../bundle-cryptanalysis/README.zh.md)随包提供 `pqagent.patch.yml`，作为为已准备容器配置 `pqagent_doctor` 和 `pqagent_read_pdf` 的部署示例。该覆盖层保持按需启用，本适配器包不提供任何可执行文件。技能通过 Bash 调用的复杂分析程序不会成为这个标量适配器中的条目。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

注册先验证每个字段、解析每个可执行文件并检查每个工作目录，全部通过后才注册任何工具。调用时根据声明的参数构建 JSON Schema，并拒绝缺失、类型错误或未知参数。随后解析 Session 沙箱策略，在配置模式更宽时使用共享升级审批，在受限模式下约束精确 argv，并通过 `ctx.subprocess` 启动。

提供方收到调用方中止信号与配置截止时间的融合信号。两条路径都会终止提供方管理的进程范围，调用会等待该范围结束后再返回。每条输出流最多保留 `maxOutputBytes`；溢出会使调用失败，不会静默返回被截断的分析结果。启动错误保留 `SubprocessError`，沙箱错误保留 `SandboxUnavailableError`，适配器错误使用 `CryptanalysisToolError` 代码 `CRYPTANALYSIS_INVALID_CONFIG`、`CRYPTANALYSIS_TIMEOUT`、`CRYPTANALYSIS_EXIT_NONZERO`、`CRYPTANALYSIS_OUTPUT_LIMIT`、`CRYPTANALYSIS_TERMINATED`、`CRYPTANALYSIS_PROCESS_FAILED` 或 `CRYPTANALYSIS_SANDBOX_DENIED`。工具注册表通过正常 Session 路径记录每次模型可见调用、参数和结果。

| 文件 | 作用 |
|---|---|
| [`src/index.ts`](src/index.ts) | schema、验证、工具注册、argv 绑定、审批、隔离和进程生命周期 |
| [`src/error.ts`](src/error.ts) | 稳定的结构化错误类与代码 |
| [`examples/deterministic-helper.mjs`](examples/deterministic-helper.mjs) | 仅用于配置示例和测试夹具的离线确定性命令 |
| [`tests/tool-cryptanalysis-local.spec.ts`](tests/tool-cryptanalysis-local.spec.ts) | 成功、输入验证、权限、环境、输出、超时、取消和加载失败覆盖 |
| [`tests/pqagent-loader.spec.ts`](tests/pqagent-loader.spec.ts) | PQAgent 覆盖层的真实 Loader 组合、argv 映射、沙箱模式以及缺少可执行文件或目录时的拒绝 |

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

- [密码分析集成指南](../../../docs/user/guide/cryptanalysis.zh.md)——团队输入、部署、安全和云端执行。
- [子进程子系统](../../../docs/subsystems/subprocess.zh.md)——受管范围、有界捕获和环境清理。
- [沙箱子系统](../../../docs/subsystems/sandbox.zh.md)——隔离模式和运行器行为。

-----

<a id="model-experience"></a>
## 模型体验

### 工具声明

#### 模型看到什么

每个配置条目对应一个直接工具，使用配置的名称、描述和标量参数描述。模型看不到可执行路径、环境值或审批实现细节。

#### Token 影响

配置方通过名称、描述和参数数量控制 schema 大小。只要本插件对调用作用域可见，每个配置的工具都会列出。

#### KV Cache 影响

只要名称、描述、参数声明和可见性不变，前缀就保持稳定。修改工具配置或重载插件可能使从首个变化 schema token 开始的重用失效。

### 工具结果

#### 模型看到什么

成功调用返回一个 JSON 文本块，包含 `exitCode`、`stdout` 和 `stderr`，每条输出流受 `maxOutputBytes` 限制。参数问题报告 `ToolArgsError`；执行失败报告实现部分列出的结构化名称和代码。取消的调用报告共享工具取消失败。

#### Token 影响

每条流最多增加 `maxOutputBytes`，再加固定 JSON 包装或错误诊断，并在压缩前保留在 Session 历史中。

#### KV Cache 影响

只追加；结果位于可复用请求前缀之后，不会使现有 KV Cache 条目失效。

## 已知限制和待办工作

<a id="known-limitations-and-deferred-work"></a>

- 参数仅支持标量字符串、整数、数字和布尔值；数组、文件、JSON 对象和 stdin 载荷需要专用适配器。
- 适配器只在本地主机运行，不会把命令转发给选定的远程执行主机。
- 环境值来自服务器进程；尚未实现密钥存储集成。
- 随包辅助程序只是示例，不是密码分析能力。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者工作上下文——点击展开</summary>

无。

</details>
