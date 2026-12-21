---
description: "Crypto Harness 主目录、兼容环境变量名称、类别路径与共享 agent 配置根目录的共享解析，以及波浪号展开与稳定监听路径。"
kind: "package-library"
---

# @deepseek-ai/dsh-home-paths

[English](README.md) | 中文

## 概述

`@deepseek-ai/dsh-home-paths` 解析 Crypto Harness 数据根目录与共享 agent 配置根目录。显式路径优先于 `CRYPTO_HOME`，其次 `DSH_HOME`，最后是操作系统主目录下的默认值；空白值会被忽略。默认目录不存在而旧 `.dsh` 存在时，解析在迁移期间读取旧目录。公开辅助函数可显示不含机器路径的根目录，仅展开单独或当前用户的波浪号形式，并规范化最终路径段尚不存在的监听目标。请直接导入本库，不要通过 `cordis.yml` 加载。

## 目录

- [使用本包](#use-this-package)
- [理解实现](#understand-the-implementation)
- [进一步探索](#further-exploration)
- [已知限制与延期工作](#known-limitations-and-deferred-work)
- [开发备注](#dev-note)

-----

<a id="use-this-package"></a>
## 使用本包

当包必须与 harness 的其他部分就用户数据存放位置达成一致时使用这些辅助函数：先解析一次主目录，再从中派生所有子路径。

### 解析主目录

```ts
import { resolveDshHome, dshHomePath, dshCachePath } from '@deepseek-ai/dsh-home-paths'

const home = resolveDshHome()                // explicit path, CRYPTO_HOME, DSH_HOME, then ~/.crypto-harness
const settings = dshHomePath('settings')     // join one child onto the resolved home
const cache = dshCachePath('models')         // $CRYPTO_HOME/cache/models, default ~/.crypto-harness/cache/models
```

显式配置的路径优先级最高，然后是 `CRYPTO_HOME`、`DSH_HOME` 与当前默认值 `~/.crypto-harness`。如果当前默认目录不存在，而操作系统主目录下的旧 `.dsh` 目录存在，则在当前默认目录出现之前使用旧目录。空或仅含空白的环境变量视为未设置，因此空白的覆盖值绝不会把主目录解析到当前工作目录。空白显式路径、包含 NUL 字节的路径，以及不支持的指定用户波浪号形式会抛出 `HomePathError`，错误码为 `INVALID_HOME_PATH`。

`resolveHarnessHome` 返回选中的路径及来源。对于旧默认目录回退结果，`harnessHomeMigrationNotice` 会返回一条迁移提示，列出实际旧路径与目标路径；用户可见的启动器每次调用只打印一次。

`dshCachePath(...segments)` 从解析出的主目录下的 `cache` 目录派生路径。不传路径段时返回缓存目录本身。传入首个选项对象 `dshCachePath({ dshHome: home }, ...segments)` 可使用显式配置的主目录，遵循相同的优先级与波浪号展开规则。它返回绝对路径，不会创建目录。

<a id="choosing-a-category"></a>
### 为新路径选择类别

```ts
import { dshPath } from '@deepseek-ai/dsh-home-paths'

const index = dshPath('state', 'my-plugin', 'index.json')             // $CRYPTO_HOME/state/my-plugin/index.json
const models = dshPath({ category: 'cache', dshHome: '~/other-dsh' }, 'my-plugin') // ~/other-dsh/cache/my-plugin
```

主目录下的新文件使用 `dshPath(category, ...segments)`，并把负责方的目录名作为第一个路径段传入，该目录名通常是去掉 `@deepseek-ai/dsh-` 前缀的包名。`config` 用于用户为配置 harness 而编写的文件；`data` 用于丢失后会导致用户工作成果、登录信息或已安装软件丢失的记录；`state` 用于日志、索引、id，以及 harness 丢失后不会导致用户工作成果丢失的其他记录；`cache` 用于 harness 可以重新构建或重新下载的内容，`backup` 用于备份压缩包，用户可以随时删除，不影响 harness 运行。Loader `!!js` 配置表达式也可以使用同一个函数，例如 `root: !!js dshPath('data', 'my-plugin')`。`dshPath` 返回绝对路径，不会创建目录。

现有条目保留当前位置：`sessions/`、`profiles/`、`skills/`、`AGENTS.md`、`.env` 和 `.credentials.yaml` 等约定的顶层条目保留在顶层，其他每个现有路径所属的类别由 [home 路径类别提案](../../../.agents/notes/proposed/architecture/2026-11-04-dsh-home-path-categories.zh.md)列出。

### 解析共享 agents 根目录

```ts
import { resolveAgentsHome, agentsHomeDisplay } from '@deepseek-ai/dsh-home-paths'

const agents = resolveAgentsHome()   // configured path, else DSH_AGENTS_HOME, else ~/.agents
agentsHomeDisplay(agents)            // ~/.agents, or DSH_AGENTS_HOME for any configured root
```

`resolveAgentsHome` 采用与 `resolveDshHome` 相同的显式值优先于环境变量、环境变量优先于默认值的规则，以及空白值处理、波浪号展开和路径校验。该根目录刻意位于 Harness 主目录之外，因为其他 agent 工具也会共享它：`dsh-agent-instructions` 读取其中的用户全局 `AGENTS.md`，`dsh-skill-filesystem` 扫描其中的 `skills/` 目录。

### 展示主目录

面向用户的路径请以符号形式渲染根目录，而不是机器路径。`dshHomeDisplay` 对当前默认值显示 `~/.crypto-harness`，对匹配的环境变量选择显示 `$CRYPTO_HOME` 或 `$CRYPTO_HOME`，仅在旧默认目录回退启用时显示 `~/.crypto-harness`。默认共享 agents 根目录显示为 `~/.agents`，任何已配置的共享 agents 根目录显示为 `DSH_AGENTS_HOME`。这些展示形式都不会泄露机器的绝对路径。

### 展开用户路径

`expandHomePath` 针对操作系统主目录展开开头的 `~`、`~/` 或 `~\`，其余内容原样保留——非波浪号路径以及 `~alice/...` 等指定用户的形式不做任何改动。

### 规范化监听路径

`canonicalizeWatchPath` 为原生文件系统 watcher 提供目标路径的一种规范化写法：先通过 `realpath` 解析层级最深的现有祖先，再拼回缺失的后缀，因此文件或目录在创建之前就可以被监听。这可以防止 Windows 把普通文件祖先当作普通缺失处理，也防止 8.3 短名别名与原生 watcher 后端发出的长路径混用。

-----

<a id="understand-the-implementation"></a>
## 理解实现

<details>
<summary>实现细节——点击展开</summary>

本包建立在一个原则上：harness 的用户数据位于同一个根目录下，而共享 agent 配置根目录保持独立，因为其他 agent 工具也会读取它。`resolveHarnessHome` 负责主目录优先级、兼容环境变量名与文件系统回退；`resolveRoot` 负责共享 agents 根目录规则。

### 源码地图

| 文件 | 职责 |
|---|---|
| [`src/index.ts`](src/index.ts) | 主目录解析、路径拼接、展示、波浪号展开与监听路径规范化 |

### 解析规则

`resolveHarnessHome` 先读显式覆盖值，然后读 `readBrandEnv(environment, 'HOME')`，它先选择 `CRYPTO_HOME`，再选择 `DSH_HOME`。两者均未设置时选择 `~/.crypto-harness`；但当前默认目录不存在且旧 `.dsh` 目录存在时，会选择旧目录。`resolveDshHome` 返回选中路径，`harnessHomeMigrationNotice` 描述旧默认目录选择。`resolveAgentsHome` 读取 `DSH_AGENTS_HOME` 的显式值或 `~/.agents`。所有选中路径都会展开波浪号、校验并规范化为绝对路径；`dshHomePath` 与 `dshPath` 用 Node 的平台路径规则拼接子路径段。展示辅助函数把解析路径与已知默认值及环境变量选择比较，因此默认值与已配置根目录都不会泄露机器的绝对路径。

### 规范化机制

`canonicalizeWatchPath` 从目标向上逐级查找，直到找到现有祖先，用 `realpath` 解析它、证明它是可枚举目录，再拼回缺失的后缀。除路径不存在以外的错误都会传播；缺失后缀的祖先若不是目录则被拒绝。

</details>

-----

<a id="further-exploration"></a>
## 进一步探索

当你需要启动器或依赖统一主目录根的消费方时，阅读以下页面。

- [boot 包](../../boot/app-boot/README.zh.md)——在任何插件挂载之前解析主目录的启动器。
- [shell 环境](../../shell/shell-env/README.zh.md)——`DSH_HOME` 如何到达模型 shell 调用。
- [匿名用户 id](../../identity/anonymous-user-id/README.zh.md)——位于解析后主目录下的存储身份文件。

-----

## 已知限制与延期工作

<a id="known-limitations-and-deferred-work"></a>


这些限制说明这些辅助函数何时不是合适的工具。它们是当前包约束，不是任务积压。

- **展开范围刻意保持狭窄**——只有单独的 `~`、`~/...` 和 `~\...` 使用当前操作系统主目录；`~alice/...` 等指定用户的形式、环境变量与 shell 表达式保持不变。
- **主目录解析只校验输入**——`HomePathError` 报告空白路径、包含 NUL 的路径与不支持的指定用户波浪号形式；文件系统权限和目录创建仍由调用方负责。
- **规范化只读不改**——`canonicalizeWatchPath` 执行 `realpath` 探测并传播除路径不存在以外的错误；调用方仍负责目录创建、权限，以及对结果路径应用信任策略。

<a id="dev-note"></a>
### 开发备注

<details>
<summary>维护者的工作上下文——点击展开</summary>

无。

</details>
