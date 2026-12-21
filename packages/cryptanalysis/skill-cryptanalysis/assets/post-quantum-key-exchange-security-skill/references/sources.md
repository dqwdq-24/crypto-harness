# 背景来源登记 / Background source register

仅作**查找精确定义的入口**，绝不把外部通用规范当作用户实际目标版本/实现/证明；使用时读取正文、记录出版/修订版本、页节号、字节级 SHA-256 与目标版本差别，不从摘要推断参数或安全位数。不因资料列在此处就说完成调查或测得结果。

- [NIST FIPS 203, ML-KEM](https://csrc.nist.gov/pubs/fips/203/final)：标准化 KEM 的来源候选；不代表所有格方案，也不定义任意 AKE 的伙伴/认证游戏。
- [NIST SP 800-227, Recommendations for Key-Encapsulation Mechanisms](https://csrc.nist.gov/pubs/sp/800/227/final)：KEM 使用/目标的背景入口；实际挑战限制以被测方案游戏为准。
- [RFC 9180, Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180)：KEM/密钥日程、context 绑定的参考示例；HPKE 不自动满足有状态交互 AKE 的 forward secrecy 或实体认证声称。
- [RFC 9370, Multiple Key Exchanges in IKEv2](https://www.rfc-editor.org/rfc/rfc9370)：多轮协商及组合参考实例；不可自动套用至另一协议的 suite/转录/partnering。
- [HQC 官方项目](https://pqc-hqc.org/)：仅在明确版本及参数实际使用码基关系时，针对其解码/失败与强度寻找独立适用来源；不可将 ISD 估算搬至格或同源构造。
- 格、码基与同源构造各自需要来源定义的关系和专用估计器；本 skill 不依赖其它本地 skill 才能运行，**不共享跨家族方程、攻击有效性或安全估计**。

对交互式 AKE，须另外寻获被测协议指定版本/论文或标准的原始 partnering/freshness/Test/Reveal/Corrupt 定义以及认证与 forward secrecy 命题，逐一核对消息、身份、密钥时间线与实现。对混合协议，应引用其实际组合器/KDF 的来源及其准确的“一组件安全”定理或局限；本登记不预设存在这样的定理。量子模型、成本单位、DFR 及任何数值只能来自真实目标与适用独立执行证据。
