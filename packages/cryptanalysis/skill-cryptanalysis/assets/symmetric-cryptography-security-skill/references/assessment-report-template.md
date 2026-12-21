# {{算法名称}} 安全评测报告

<!--
这是评测输出模板。正文结论必须来自 assessment_manifest.json；不要用模板文字
替代实际证据。没有执行的检查写为 BLOCKED、PENDING、THEORETICAL 或
NOT_ESTABLISHED，不得写成“未发现问题”。英文报告保持相同的章节编号、字段
和结论状态。
-->

## 算法基本信息

| 项目 | 内容 |
|---|---|
| 算法/构造名称 | {{name}} |
| 版本/提交 | {{version_or_commit}} |
| 原语 | {{primitive}} |
| 模式或 AEAD | {{mode_or_aead}} |
| 密钥长度 | {{key_size}} |
| 分组/字长 | {{block_or_word_size}} |
| 轮数 | {{rounds}} |
| Nonce/IV 与计数器 | {{nonce_iv_counter_rules}} |
| 标签长度 | {{tag_length}} |
| 实现语言与构建系统 | {{language_and_build}} |
| 评测对象 | {{source_binary_or_api}} |
| 输入 SHA-256 | `{{source_sha256}}` |
| 声称的安全目标 | {{claimed_security_goal}} |
| 威胁模型 | {{threat_model}} |
| 授权测试边界 | {{authorized_boundary}} |
| 评测时间/评测者 | {{date}} / {{evaluator}} |

**总状态：** `{{overall_status}}`
**总体风险：** `{{overall_risk}}`
**一句话结论：** {{executive_conclusion}}

### 评测范围摘要

| 评测维度 | 状态 | 关键证据 |
|---|---|---|
| 原语设计 | `{{status}}` | {{evidence}} |
| 模式与组合 | `{{status}}` | {{evidence}} |
| 实现 | `{{status}}` | {{evidence}} |
| 部署与配置 | `{{status}}` | {{evidence}} |

## 第一章 算法设计与理论安全性

### 1.1 构造与参数

说明状态表示、轮函数、常量、密钥扩展、非线性层/ARX 运算、轮数和参数选择。
标明评测的是完整参数还是降轮、降密钥、玩具实例。

### 1.2 安全目标与攻击面

说明 PRP/PRF、IND-CPA、INT-CTXT、IND-CCA、抗 nonce 误用或其他确切安全游戏，
以及攻击者需要的密文、明文、选择明文、选择密文、相关密钥或物理访问能力。

### 1.3 密码分析与安全强度

| 攻击路线 | 目标参数 | 数据/查询 | 时间 | 内存 | 成功率 | 状态 | 证据 |
|---|---|---:|---:|---:|---:|---|---|
| 穷举基线 | {{parameters}} | {{data}} | {{work}} | {{memory}} | {{success}} | `{{status}}` | {{evidence}} |
| 差分/线性/结构攻击 | {{parameters}} | {{data}} | {{work}} | {{memory}} | {{success}} | `{{status}}` | {{evidence}} |
| 代数/求解器攻击 | {{parameters}} | {{data}} | {{work}} | {{memory}} | {{success}} | `{{status}}` | {{evidence}} |
| 相关密钥/其他 | {{parameters}} | {{data}} | {{work}} | {{memory}} | {{success}} | `{{status}}` | {{evidence}} |

解释每个结果与完整安全目标之间的关系。降轮或缩小实例只能作为结构性证据，
不能直接写成完整参数被攻破。

## 第二章 模式、协议与密钥生命周期安全

### 2.1 Nonce/IV、计数器与密钥使用规则

记录唯一性、不可预测性、重用、计数器溢出、并发状态、重启恢复、重密钥和多用户
限制。给出发现对应的源代码位置、配置项或协议字段。

### 2.2 认证、解析与错误行为

检查关联数据覆盖、标签长度与比较、填充、截断、重放/重排、失败验证响应、
oracle 暴露和序列化差异。分别记录设计问题与实现问题。

### 2.3 模式测试结果

| 场景 | 输入/前置条件 | 预期 | 实际 | 状态 | 证据 |
|---|---|---|---|---|---|
| 正常向量 | {{input}} | {{expected}} | {{actual}} | `{{status}}` | {{evidence}} |
| Nonce/IV 重用 | {{input}} | {{expected}} | {{actual}} | `{{status}}` | {{evidence}} |
| 畸形长度/标签 | {{input}} | {{expected}} | {{actual}} | `{{status}}` | {{evidence}} |
| 失败验证/重放 | {{input}} | {{expected}} | {{actual}} | `{{status}}` | {{evidence}} |

## 第三章 实现与工程安全

### 3.1 构建与执行环境

记录容器镜像 digest、操作系统、编译器和 flags、CPU 特性、库/provider 版本、
硬件加速路径及环境变量。所有执行命令必须能在证据目录中复现。

### 3.2 实现检查

覆盖长度与整数运算、内存安全、解析器、错误处理、随机数/DRBG、密钥清零、
常数时间、硬件/软件分派和 API 边界。区分代码缺陷与算法本身的安全结论。

### 3.3 动态与差分测试

| 检查 | 工具/版本 | 命令 | 重复次数 | 结果 | 状态 | 证据 |
|---|---|---|---:|---|---|---|
| KAT/一致性 | {{tool}} | `{{command}}` | {{runs}} | {{result}} | `{{status}}` | {{evidence}} |
| ASan/UBSan/Valgrind | {{tool}} | `{{command}}` | {{runs}} | {{result}} | `{{status}}` | {{evidence}} |
| Fuzzing | {{tool}} | `{{command}}` | {{runs}} | {{result}} | `{{status}}` | {{evidence}} |
| 常数时间/侧信道 | {{tool}} | `{{command}}` | {{runs}} | {{result}} | `{{status}}` | {{evidence}} |
| 参考实现差分 | {{tool}} | `{{command}}` | {{runs}} | {{result}} | `{{status}}` | {{evidence}} |

## 第四章 评测证据、问题与整改

### 4.1 问题清单

| 编号 | 标题 | 严重性 | 类型 | 状态 | 影响范围 |
|---|---|---|---|---|---|
| {{finding_id}} | {{title}} | `{{severity}}` | `{{claim_type}}` | `{{status}}` | {{scope}} |

每个问题必须包含以下内容：攻击路线和数学描述、受影响参数、前置条件、预期与
实际结果、复现入口命令、源/二进制/配置 hash、证据路径、稳定性统计、独立验证、
整改建议和剩余风险。`Severe`/`High` 问题必须有第二种实现、检查器或独立方法验证。

### 4.2 复现代码展示

每个问题都要展示完整、可执行的复现代码或指向已保存源码文件。不能只写伪代码、
攻击思路或工具名称。代码应使用脱敏输入，并固定工作目录、参数、随机种子和输出
格式；密钥等秘密值不得写入报告。

#### 问题 {{finding_id}}：{{title}}

**复现范围：** `{{reproduction_scope}}`
**入口文件：** `{{entry_file}}`
**工作目录：** `{{working_directory}}`
**依赖与版本：** {{prerequisites}}
**源/二进制/配置 SHA-256：** `{{input_hashes}}`

**入口命令：**

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "{{working_directory}}"
{{reproduction_command}}
```

**复现源码：**

```python
# 文件：{{entry_file}}
# 将此处替换为报告所声称的完整可执行源码；不要省略关键逻辑。
{{reproduction_source_code}}
```

**预期结果：**

```text
{{expected_result}}
```

**实际结果：**

```text
{{actual_result}}
```

**输出文件与证据：**

| 文件 | SHA-256 | 说明 |
|---|---|---|
| `{{stdout_file}}` | `{{stdout_sha256}}` | 标准输出 |
| `{{stderr_file}}` | `{{stderr_sha256}}` | 标准错误 |
| `{{actual_result_file}}` | `{{actual_sha256}}` | 结构化实际结果 |
| `{{evidence_file}}` | `{{evidence_sha256}}` | 环境、命令和退出码记录 |

若源码超过报告适合展示的长度，正文仍须保留入口文件、命令、预期/实际结果和
证据路径；完整源码必须保存于 `{{case_dir}}/findings/{{finding_id}}/src/`，并在
manifest 的 `reproduction.files` 中逐项登记。

### 4.3 复现与稳定性记录

稳定性必须使用有界 loop 推理记录：先定义安全相关不变量、可控变量、停止条件和最大
循环次数；每轮根据上一轮观察决定继续、确认、调查或停止。只记录可审计的假设、事实
和决策，不把隐藏思维过程当作证据。

| 问题编号 | 不变量 | 可控变量 | 停止条件 | 最大轮次 | 实际轮次 | 最终状态 |
|---|---|---|---|---:|---:|---|
| {{finding_id}} | {{invariant}} | {{controlled_variables}} | {{stop_condition}} | {{max_iterations}} | {{iterations}} | `{{stability}}` |

#### Loop 迭代记录

| 轮次 | 假设 | 命令 | 输入/源码 hash | 观察结果 | 相对上一轮差异 | 决策 |
|---:|---|---|---|---|---|---|
| {{iteration}} | {{hypothesis}} | `{{command}}` | `{{input_hashes}}` | {{observation}} | {{delta_from_previous}} | `{{decision}}` |

每轮必须保存到 `{{case_dir}}/findings/{{finding_id}}/runs/{{iteration}}/`，不能覆盖
失败或矛盾运行。若达到最大轮次、结果振荡或无法解释矛盾，状态必须为
`UNSTABLE`、`NOT_ESTABLISHED` 或 `BLOCKED`，不能强行写成 `CONFIRMED`。

### 4.4 整改计划

| 优先级 | 整改项 | 代码/配置位置 | 回归测试 | 验收标准 | 负责人/期限 |
|---|---|---|---|---|---|
| {{priority}} | {{remediation}} | {{location}} | {{regression}} | {{acceptance}} | {{owner_due}} |

### 4.5 限制与最终结论

列出未测试面、缺失的源代码/工具/硬件、未执行的攻击、参数外推限制和环境差异。
明确哪些结论是 `EXECUTED`、`THEORETICAL`、`NOT_ESTABLISHED`、`BLOCKED` 或
`PENDING`。只有完成必需覆盖并通过 manifest 校验后，才能给出最终风险等级。

**最终结论：** {{final_conclusion}}

**证据目录：** `{{case_dir}}`
**Manifest：** `{{case_dir}}/assessment_manifest.json`
**校验命令：**

```bash
python3 scripts/validate_manifest.py --case-dir {{case_dir}}
```
