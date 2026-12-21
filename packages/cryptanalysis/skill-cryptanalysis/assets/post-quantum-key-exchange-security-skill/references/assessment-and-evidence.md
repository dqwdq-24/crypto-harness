# 来源、分解、复现与证据纪律 / Assessment and evidence discipline

## 第一步：限定范围

取得授权后记录被测 source path、实际 SHA-256、规范版本、源码 commit/构建选项、parameter-set id、适用范围、来源页/节/行、公开测试向量与安全声明（含游戏、量子或经典背景）；外部文献只能证明其自身版本中的论点，不能替代目标输入。目标未提供、只知算法家族或版本冲突时仅形成草稿计划。区分规范、作者实现与实际部署代码；若 proof 不存在/代码不提供，记录真实适用性和不确定性，不能默填“已审计”。所有采样→keygen→公钥/交互→encap/decap 或会话 accept→KDF/输出的量、分布、边界、异常及源码位置须可重建。

先为每参数集绘制依赖图、source map、threat/game map。设计、证明、代码三维各记覆盖、证据、限制，不把工具安装当运行、不把证明前提漏洞当 full-target exploit、不把一次 toy 演示当标准参数破坏。不改变原始目标代码以“修复”后再测试；建议修复放在 finding 中。

## 三轨加正确性 campaign

每轨记录 `{参数集, 路由, 游戏或性质, 被测假设, 攻击者能力, 目标对象, 观察与成功谓词, 来源锚点, 命令, 种子/次数, 版本/环境, 日志哈希, 正负证据, 局限}`。`CORRECTNESS_DFR` 必须单列，每 key 与总体平均、诚实/恶意输入分开。未发现是限定实验下的 `NOT_ESTABLISHED` 而非已证明安全。对于 AKE，验证 Test 新鲜性、partner Reveal 限制和 Corrupt 时序；对于 KEM，验证源定义的密文 challenge 禁问边界；对 hybrid 验证整个组合器/握手目标，不能只把单一组件失败当最终会话密钥失败。

强度评估按源推导参数、假设和攻击模型选择**版本固定且独立维护**的适用外部估计器或独立核验的来源工具：日志记工具来源/commit/hash、参数输入/成功率/成本单位/内存/预处理、经典量子各自算法与资源模型和局限。每个适用攻击家族及参数集有运行记录；缺失外部估计器 => `PARTIAL/PENDING`。作者表格或自写 Python 公式仅供交叉核验。绝不可把量子成本设为经典指数直接一半；不同门/位操作、查询/时间、内存等指标不可不经转换就取最小。

## 证明、实现与人工复核

证明图：具体声称的定理/游戏 → reduction 和 oracle 模拟 → 构造或组合器的前提 → 时间/查询/优势损失、坏事件/DFR、随机/量子预言机差异；AKE 加 partnering、freshness、authentication、FS/腐化时序，hybrid 加一好组件的独立性/提取器条件。声称正式证明时，实际运行一个来源导出的构造专属外部概率/计算义务（适用的 EasyCrypt/CryptoVerif 或同等 checker），generic smoke test 不算证明覆盖。形式义务失败只限制所建模结论，不自动推出密钥失守。

真实代码在场时执行目标 build/KAT、外部静态分析、目标路径 sanitizer、适用的动态分析与至少三轮独立 fuzz；区分 KEM 公钥/密文解析与 AKE 状态机、身份/证书/消息解析及 hybrid 协商，按攻击者实际能力设计输入。记录缺失工具的项目局部获取尝试和失败原因；未经执行都保持缺口。检查 RNG、拒绝/解封装时序、验证顺序、常时行为及参考/优化版差异时说明观测模型，不能凭微基准自动主张远程泄漏。案例及工具只在 `<project>/.pq-key-exchange/{cases,tools}/`，不使用未经授权目标、系统级安装或无授权下载。

## 发现与可重复性

`DESIGN-*`、`PROOF-*`、`CODE-*` 最终 finding 各携带源锚点、目标游戏与谓词、双语描述/影响/建议、完整可执行/可送检复现**源码**、入口命令、预期与实际结果、环境及成功/失败记录、SHA-256 和诚实范围：`FULL_PARAMETERS`, `REDUCED_INSTANCE`, `ESTIMATOR_REPRODUCTION`, `FORMAL_MODEL`, `IMPLEMENTATION_HARNESS`。中英声明以 manifest 为唯一事实源；当前 validator 的 `finding.repro.source` 记录的是**案例内实际复现源码文件的 `{path,sha256}`**，并非内嵌源码；须核对文件真实内容与命令、哈希及报告展示一致。没有源码实体化命令时不得声称已运行不存在的 materializer。除完整目标参数外，不声称实际攻击目标密钥/会话。

重复次数：deterministic≥3 clean runs；stochastic≥30 独立种子/密钥；estimator/formal≥2 pinned runs；side_channel≥5 独立批次；fuzzing≥3 独立 campaigns。保存每次 seed、command、exit、运行时间、环境指纹、日志路径/哈希及矛盾结果。标记 `--expect` 只是文本匹配，必须独立核实挑战限制、真正目标密钥或会话、种子是否被使用及原始未修改的代码输出。Severe/High 需独立第二方法/检查器/实现且同样可追溯。稳定失败不能删除记录或升级严重度。

只有适用轨和能力真实完成、最终校验、证据哈希、人工审阅并签名后，才可依范围给四级 `Severe/严重`、`High/高`、`Medium/中`、`Low/低`；缺口为 `PENDING`，真正不适用维度才 `NOT_APPLICABLE`。负结果并非证明安全，已完成低风险结论只覆盖已声明版本、游戏与参数。结构 validator 和测试脚本只能校验机器记录，不会独立鉴别代码路径、真假日志或密码学正确性。
