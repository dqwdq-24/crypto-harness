---
name: post-quantum-key-exchange-security-skill
description: 通用后量子密钥交换安全评测，覆盖 KEM、AKE 及混合密钥交换构造。
author: Anxiao Song
affiliation: CityU of Macau; Xidian University
created: 2026-10-05
creation_date: 2026-10-05
---

# 通用后量子密钥交换安全评测 / Post-Quantum Key Exchange Security Assessment

## 边界与入口 / Scope and intake

本 skill 仅面向**已获本地授权、具有明确版本与来源的具体构造**，包括独立 KEM、交互式 AKE、混合 KEM 和混合 AKE；它不是一个对“后量子密钥交换”整体的安全认证。没有目标规范/参数/游戏来源时，只输出评测计划与 `DRAFT/草稿`，不编造位安全性、攻击成功、已运行工具或完整覆盖。先读本文件及 `references/routing-and-games.md`、`references/assessment-and-evidence.md`、`references/manifest-contract.md`、`references/report-mapping.md`、`references/sources.md`。以源文件版本、提交号、实际 SHA-256 和节/页/行锚点为依据；代码和证明只有**确实提供且核对版本**才进入相应维度。

**严禁跨家族迁移攻击。** LWE/MLWE/BKZ、码基 ISD/解码、SIDH/SIKE 辅助像等是互不替代的构造专属路径。先从被测源码推导关系式、困难假设与验证/拒绝条件，再选符合前提的攻击和独立评估器；不能因其他 skill 的检查表存在就照搬攻击、参数、假设、证明或结论。来源列表只是背景入口，不能代替被测资料。

## 强制路由、游戏与四条轨 / Mandatory dispatch

`algorithm.route` 恰为 `KEM | AKE | HYBRID_KEM | HYBRID_AKE` 之一；每个参数集单独记载来源锚点、实际角色与目标。KEM/混合 KEM 优先轨为 `KEY_RECOVERY`（目标公钥下恢复长期秘密或等价解封装能力）、`CHALLENGE_ATTACK`（严格根据声称的 IND-CPA/IND-CCA 或源定义游戏挑战密钥区分/恢复）、`SECURITY_STRENGTH`；AKE/混合 AKE 为 `SESSION_KEY_RECOVERY`（指定新鲜目标会话的会话密钥）、`SESSION_ATTACK`（目标会话的源定义 Test/认证/伙伴或其他攻击）、`SECURITY_STRENGTH`。**所有路由额外必测 `CORRECTNESS_DFR`**：成功概率、解封装/协商/握手错误与失败处理及其密钥影响，不能把正常拒绝直接认定攻击。三条优先轨及正确性轨都要有按参数集记录的正/负/未测 campaign；未测保持 `PENDING`。

- **KEM**：写明 IND-CPA/IND-CCA 的挑战、查询限制、密文是否允许向解封装 oracle 查询（IND-CCA 挑战密文不允许）、解封装失败和替代秘密；自行封装、语法合法密文或攻击者自有密钥不是目标破坏。KEM 的 IND-CCA 不自动等于认证 AKE 安全。
- **交互式 AKE**：先明确参与方角色/身份、静态与临时密钥、partnering/session identifier、freshness、Test、Reveal、Corrupt、主动消息控制与时间顺序；按实际协议检查实体认证、PSK/签名使用、forward secrecy、KCI、UKS、身份与全转录绑定、协商/算法降级。未声称性质标 `NOT_APPLICABLE` 并说明来源，不得默认为可保证。
- **混合路由**：写出每个组件的真实公钥/密文/会话产物、组合器/KDF 的输入及域分离、角色身份与转录/算法协商绑定；分别验证“仅一个组件安全”的**准确模型与证明前提**（例如另一组件被敌手选择、弱密钥或自适应泄漏时是否仍成立）。测试 cross-protocol 误用、协商降级、串联/拼接编码歧义、组件失败及回退；不能把两个组件的安全位数相加，也不能凭一个组件声称自动推出混合安全。

**FINAL validator 当前覆盖边界：** KEM 仅标准来源可锚定 IND-CPA/IND-CCA（两者同声称时须核对同一挑战分布/目标/前提、由 IND-CCA 蕴含较弱游戏）；AKE 需要真实源定义的 `AKE_KEY_IND`、fresh Test/伙伴 Reveal 及所支持的 FS 模型。若实际目标只声称其它 KEM 游戏、只有认证/确认而无 key-ind Test、或者采用不同的来源定义新鲜性/腐化条件，照真实来源登记并保持 `DRAFT/UNSUPPORTED_PENDING`，需专门扩展 validator，不得硬套模板、改写真实游戏求 FINAL。混合固定套件不强加不存在的协商认证；有协商则必须检查真实性/降级。按 `references/routing-and-games.md` 完成适用性矩阵；不是 KEM 的目标不做 IND-CCA 解封装假实验，也不把 AKE 的 Test/Reveal 条件塞入纯 KEM 游戏。`CORRECTNESS_DFR` 对每个参数集和每种路由都需要实测或如实标未测；DFR 的值及影响只能来自真实分布/解码器/协议和重复运行。

## 工作流程与证据门禁 / Workflow and evidence gates

1. 建立 `<project>/.pq-key-exchange/cases/` 个案，管理工具仅放 `<project>/.pq-key-exchange/tools/`。先库存并哈希规范、参数、证明、真实实现、KAT 与评估工具；初始化会生成 `source_map.md`、`key_exchange_decomposition.md`、`algorithm_spec.md`、`security_model.md`、`attack_surface.md`、`reduction_graph.md`、`formalization_plan.md` 的**待核实占位草稿**；评测者必须依据真实资料填充，不能将占位文本视为分析完成。对各参数集画出随机性→长期/临时密钥→公开消息/密文→验收/解封装→会话秘密/KDF→目标游戏的依赖图。区分 DESIGN、PROOF、CODE 三维。
2. 明确完整成功谓词（正确目标公钥或新鲜目标会话；指定挑战游戏；查询和时间限制）及攻击者接口；按三条优先轨和 `CORRECTNESS_DFR` 执行有命令、日志、版本、种子与失败记录的案例。负结果仅是已测试范围内的负证据。缩小参数实例与目标全参数结论必须隔离。
3. 每参数集适用的强度攻击分别执行来源/版本固定的**独立且构造适用**外部攻击实现或估计器，记录输入、成功概率、时间/内存、成本单位与预处理、经典/量子各自的算法模型及运行日志。自行推算只能交叉核查；不可机械减半经典指数、不可用格评估器证明码基安全。缺工具/不支持时保留 `PARTIAL/PENDING`。
4. 若声称证明，画定理→游戏跳跃→假设与损失图，检查随机预言机/QROM 模型、模拟查询、失败事件、参与方与 freshness 前提、组件安全组合条件；对适用证明至少实际运行一个源推导的方案特定外部形式/概率义务。证明缺口不是已成功攻击。若有真实实现，运行原始构建/KAT、外部静态分析、sanitizer、适用动态检查与至少三轮独立 fuzz，并按目标实际 parser/握手路径、泄漏和异常进行检查；缺失能力不得计为已执行。
5. 每条最终 `DESIGN-*`/`PROOF-*`/`CODE-*` 发现必须可在单个 manifest 中追溯源锚点、案例内完整复现源码的路径/SHA-256 与精确命令、实际/预期输出、范围、游戏/目标、稳定性运行记录、双语影响与建议、证据路径及哈希。确定性≥3、随机≥30 独立种子、外部估计器/形式验证≥2、侧信道≥5 批、fuzz≥3 独立活动；保留矛盾结果。`Severe/High` 需真正独立第二核验路径。运行器 exit=0 或 `--expect` 字面 token **不能**独自验证密码学成功谓词。
6. 单一 `assessment_manifest.json` 生成中英四章报告。草稿维持 `DRAFT` 和 `PENDING`；最终必须哈希证据、通过 `validate_manifest.py --final`、由人工签署来源/目标/真实执行核验。结构检查不具备证明密码学结论为真的能力，报告不得把脚手架、CLI smoke test 或没有实际对象的测试称为完成评测。

## 项目内命令 / Project-local CLI

以下是**接口约定**，运行前核对当前脚本 `--help` 与 `references/manifest-contract.md`，以脚本真实字段为准；各命令本身不运行攻击。不要在非授权系统上执行复现；无下载许可时仅记录本地工具缺口。

```bash
PROJECT_ROOT="$(pwd)"
SKILL_ROOT="$PROJECT_ROOT/skills/post-quantum-key-exchange-security-skill"
CASE_DIR="$(python3 "$SKILL_ROOT/scripts/init_assessment.py" --project-root "$PROJECT_ROOT" --source PATH_TO_AUTHORIZED_VERSIONED_TARGET --route KEM)"
# 可按已证实的来源改用 AKE/HYBRID_KEM/HYBRID_AKE；可加 --name NAME。
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json"
python3 "$SKILL_ROOT/scripts/run_stability_suite.py" --command 'EXACT_CASE_REPRO_COMMAND' --workdir "$CASE_DIR" --kind deterministic --runs 3 --output-dir "$CASE_DIR/evidence/stability/campaign-id" --expect VERIFIED_LITERAL_TOKEN
# 先对真实游戏成功条件作独立核验，再在单 manifest 记录实际证据与双语结论。
python3 "$SKILL_ROOT/scripts/render_report.py" "$CASE_DIR/assessment_manifest.json" --output-dir "$CASE_DIR"
# 满足所有适用轨、实际工具执行、完整复现、重复试验及人工复核后才能尝试：
python3 "$SKILL_ROOT/scripts/hash_evidence.py" "$CASE_DIR"
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json" --final
```

注意：对于没有明确版本、参数或来源的默认 `--source` 空案例，只能创建范围待定的草稿。阅读 `references/report-mapping.md` 保持中英四章与逐条发现一致。
