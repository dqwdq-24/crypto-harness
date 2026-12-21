# PQAgent Web 迁移运行手册

本手册把现有单机部署迁到新的 Linux x86_64 主机，覆盖保留远端 frps/nginx 和在新主机完全自托管两种网络方案。迁移脚本只负责打包、校验、还原、加载镜像和探测 Landlock；它们不会停止旧服务，也不会启动容器、frpc、frps 或 nginx。frp 目录存在 `frps` 可执行文件时会一并打包，供目标主机自托管 frps 使用。

若目标是把服务直接部署到标准路径 `/opt/crypto-harness`、使用
`/srv/pqagent` 数据目录并由目标机现有 nginx 代理
`https://chat.cryptollm.net/`，请改用
[`target-server/README.md`](target-server/README.md)。下面的原路径迁移流程
保留用于旧布局和 frp 拓扑，不替代目标服务器的 Phase 2/3 运行手册。

## 容量与前置条件

迁移包包含模型密钥和 frpc token，必须按秘密材料保管。下文容量是当前部署的估算值，实际大小随 Git 对象、`node_modules`、结果文件和 Docker 层而变化。

| 阶段 | 内容 | 估算 |
| --- | --- | ---: |
| 迁移包 | 压缩镜像 `pqagent-security-2026.10.20-web-r2.tar.gz` | 6.5 GiB |
| 迁移包 | 仓库 tar（含 `.git`、依赖和构建产物） | 3.8 GiB |
| 迁移包 | deploy、config、workspace、state 和 frpc 客户端 | 约 0.4 GiB |
| 迁移包合计 | 不含可选回滚集 | 约 10.7 GiB |
| 可选回滚集 | 旧 runtime、旧 state 和旧脚本 | 约 0.85 GiB 加脚本，合计约 11.6 GiB |
| 新主机还原 | 未压缩的应用文件 | 约 4.5 GiB |
| 新主机加载 | 镜像解压后的 Docker 占用 | 约 17 GiB |

新主机若保留迁移包，单纯迁入就会同时占用约 10.7 GiB 的迁移包、4.5 GiB 的还原文件和 17 GiB 的已加载镜像。还要为 Docker 构建/缓存与解压临时空间、日志、后续结果以及版本升级留出余量，因此建议至少有 **60 GiB** 空闲空间，带回滚集或计划继续构建时建议 **80 GiB** 以上。旧主机创建迁移包需要额外约 12 GiB，带回滚集约 15 GiB；若 `/var/lib/docker`、迁移包目录和工作目录位于不同文件系统，应分别执行 `df -h`，尤其保证 Docker 数据目录至少有 25 GiB 可用空间。

大量 `tar`、双重 SHA-256 校验和 `gzip -dc | docker load` 会持续占用磁盘与 CPU。建议至少准备 8 GiB 可用内存和 2 个 vCPU，4 个 vCPU 更稳妥；不要与 Docker 构建、全量测试或另一份备份同时运行。完成导入并通过校验后可在确认不需要审计或重试时删除迁移包，以释放其约 11 GiB 空间。

目标主机必须是 Linux x86_64，并安装 Docker 24 或更高版本。内核必须支持 Landlock；不要只根据内核版本推断，应以 `landlock-run --probe` 返回 `0` 为准，返回 `125` 表示不可用，应更换内核或主机。还原步骤会执行该探测。Bash、GNU `tar`、`gzip`、`sha256sum` 和基础 coreutils 是必需的；`rsync` 只用于可选的断点传输，Python 只在使用 SDK/脚本做额外检查时需要。仓库已包含所需的构建产物，迁移时不需要在目标主机重新安装依赖或构建。

执行账号需要读取源文件、写入迁移包与目标路径，并有权访问 Docker。脚本保留符号链接、权限和硬链接；跨用户恢复时文件归执行账号所有，不依赖旧主机的数字 UID。

## 导出前冻结

预复制可以在旧服务运行时进行，用于估算耗时和空间，但它不能作为最终迁移包。最终导出前，先停止旧应用容器和旧 frpc，使 `state` 与 `workspace/results` 在同一个停止时点快照；`state` 引用会话与结果，两者不一致会导致会话不可读或结果缺失。只读的 `workspace/input` 可在冻结前校验，但不要在最终校验后继续修改。

停止旧服务也避免同一个远端代理端口同时由两台 frpc 占用。保留旧容器、旧程序目录和状态文件，不要在导出成功后删除它们；它们就是最快回滚点。frpc 的具体停止命令取决于现有启动方式，应沿用当前运维流程并确认进程已退出，不能只关闭终端窗口。

## 旧主机导出

以下命令使用脚本内置的当前路径和镜像名；若实际位置不同，用 `--image-archive`、`--repo`、`--deploy`、`--config`、`--workspace`、`--state`、`--frp` 和 `--image` 覆盖。先执行一次通用选项检查：

```sh
deploy/pqagent-web/migrate-export.sh --help
```

在旧主机收紧秘密文件权限；这些命令只改变权限，不会显示内容：

```sh
chmod 0700 '/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/config'
chmod 0600 '/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/config/api-key'
chmod 0600 '/home/xuanzhi/下载/frp_0.72.0_linux_amd64/frpc.toml'
```

停止旧容器和 frpc 后，在仓库根目录创建最终迁移包。`--output` 必须是源目录之外的专用目录，不能放在被归档的仓库、部署目录或工作区内：

```sh
deploy/pqagent-web/migrate-export.sh \
  --output /home/xuanzhi/pqagent-transfer-20261218
```

需要在新主机快速恢复旧 Web 时增加 `--include-rollback`。若旧 state 或脚本不在默认位置，同时传入 `--rollback-runtime`、`--rollback-state`、`--rollback-scripts`；不确定路径时先用 `--help` 核对，不要猜测后继续。

脚本会把镜像原样复制为压缩归档，分别计算源文件和副本的 SHA-256 并比较；随后把仓库、部署目录、配置、工作区、新状态和旧回滚集分别写成保留元数据的 tar 文件。它从 deploy 归档中排除已失效的 `login-url.txt`，并从部署目录排除另行导出的嵌套 state；frp 只收录 `frpc` 与 `frpc.toml`。脚本不会复制整个离线交付包中的测试目录、旧安装包、Easytier 文件或其他非运行必需内容，也不会读取或打印 `api-key`、`frpc.toml` 的值。最终目录包含 `metadata/layout.tsv`，导入脚本据此把所有文件还原到原来的绝对路径。

导出完成时会打印迁移包总大小，并生成覆盖镜像、元数据和全部角色归档的 `MANIFEST.sha256`。可独立复核：

```sh
(cd /home/xuanzhi/pqagent-transfer-20261218 && sha256sum -c MANIFEST.sha256)
```

迁移包目录权限为 `0700`，归档权限为 `0600`。将其视为包含密钥的单一备份，只通过已经认证且加密的通道传到目标主机，例如受信的 SSH 内网链路；不要把整个目录上传到公开网盘、工单或共享日志。可选的 `rsync -aH --numeric-ids -e ssh /home/xuanzhi/pqagent-transfer-20261218/ <user>@<new-host>:/home/xuanzhi/pqagent-transfer-20261218/` 会保留权限与硬链接，传输完成后仍需在目标上重新运行校验，不能以 `rsync` 成功输出代替 SHA-256 校验。

## 新主机导入

先在目标主机确认系统、Docker 守护进程和空间。Docker 服务、数据目录以及非 root 用户的 `docker` 权限应按该主机发行版的标准离线安装流程配置：

```sh
uname -srm
docker version --format '{{.Server.Version}}'
df -h /var/lib/docker /home /home/xuanzhi
```

把迁移包放到受保护目录，例如 `/home/xuanzhi/pqagent-transfer-20261218`。由于仓库本身还在包中，导入前先把 `migrate-import.sh` 单独放到目标主机的临时路径，例如 `/tmp/pqagent-migrate-import.sh`，并通过与迁移包相同或更可信的通道取得该脚本。恢复完成后应改用仓库内的副本。只做完整性和元数据检查：

```sh
bash /tmp/pqagent-migrate-import.sh \
  --bundle /home/xuanzhi/pqagent-transfer-20261218 \
  --verify-only
```

正式导入时不传 `--target-root`，脚本会先验证全部 SHA-256，再拒绝任何已存在的非空目标目录，按记录的绝对路径还原文件，检查 Node 24、CLI/Web 构建产物、12 个技能、配置和目录，然后执行 `landlock-run --probe`。之后它用 `gzip -dc ... | docker load` 加载镜像，并核对标签对应镜像的完整 ID 和 `linux/amd64` 平台：

```sh
bash /tmp/pqagent-migrate-import.sh \
  --bundle /home/xuanzhi/pqagent-transfer-20261218
```

`--target-root` 只用于临时目录演练，会改变所有路径，不能用于生产启动。`--skip-restore` 可只做镜像加载；`--skip-docker` 和 `--skip-probe` 仅用于没有 Docker/Landlock 的脚本测试，不能作为迁移验收。导入脚本不会启动容器、frpc 或 nginx，也不会修改 DNS、TLS 或防火墙。

容器通过 bind mount 使用仓库、部署脚本、模型配置、输入、结果和状态，因此生产环境必须还原到相同绝对路径。脚本最后会打印带全部路径的启动命令；应使用以下等效入口，并保留 `--deploy-dir` 指向仓库内的当前部署脚本、`--state-dir` 指向迁入的新状态目录：

```sh
/home/xuanzhi/code/crypto-harness/deploy/pqagent-web/run.sh start \
  --repo /home/xuanzhi/code/crypto-harness \
  --deploy-dir /home/xuanzhi/code/crypto-harness/deploy/pqagent-web \
  --config-dir '/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/config' \
  --state-dir /home/xuanzhi/code/crypto-harness-deploy/state \
  --input-dir '/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/workspace/input' \
  --results-dir '/home/xuanzhi/code/PQAgent-Web-离线交付包-20261020-r2/PQAgent-Docker/workspace/results' \
  --node-bin /home/xuanzhi/code/crypto-harness-deploy/bin/node \
  --landlock-bin /home/xuanzhi/code/crypto-harness/native/system/packages/linux-x64/bin/landlock-run
```

若仓库没有该 Landlock 文件，导入脚本会打印改用 `/home/xuanzhi/code/crypto-harness-deploy/bin/landlock-run` 的命令。若沿用旧手工 `docker run` 命令，必须保持同样的只读/读写挂载、`127.0.0.1:18080` 发布方式、丢弃 capabilities、`no-new-privileges`、2 GiB 共享内存和 Node 24 入口，不能只启动镜像默认入口。启动后先检查本地服务，不要立即开放 frpc：

```sh
/home/xuanzhi/code/crypto-harness/deploy/pqagent-web/run.sh status
/home/xuanzhi/code/crypto-harness/deploy/pqagent-web/run.sh verify \
  --state-dir /home/xuanzhi/code/crypto-harness-deploy/state
```

`docker logs` 和 `run.sh logs` 会显示本次启动生成的登录 token，`run.sh url` 会打印完整 token 登录地址；只能在受信的本地终端查看，不能粘贴到工单、聊天、监控或命令记录。每次重新创建容器都会生成新 token，旧链接随即失效；仅 `docker restart` 不会重新执行入口脚本生成 token。`verify` 会在配置的状态目录创建标准会话，这是其预期副作用。

## 网络方案 A：保留现有 frps/nginx

现有公网入口仍在 `8.137.78.198`，nginx 继续终止 `https://pqagent.cryptollm.net` 的 TLS，现有 frps 仍把远端 `16080` 转发给已连接的 frpc 本地 `18080`。此方案不修改 DNS、nginx、证书或 frps；新的 frpc 使用迁移包中的 `frpc` 和原 `frpc.toml` 连接同一服务器。

先在新主机启动并验证应用，确认本地 `18080` 正常。正式切换时保持旧应用和旧 frpc 停止，再启动新应用和新 frpc：

```sh
cd /home/xuanzhi/下载/frp_0.72.0_linux_amd64
./frpc -c ./frpc.toml
```

只运行一份指向该 `remotePort` 的 frpc。若旧进程尚未释放连接，先停止旧进程，不要靠反复重启新进程抢占端口。公网检查应从另一台受信客户端访问域名；自签名证书必须指定受信证书或 CA，不能把关闭证书校验当作验收结果。

## 网络方案 B：在新主机自托管 frps/nginx

当前远端的 frps 配置、nginx 站点配置、TLS 证书/私钥和防火墙规则不在本机，迁移脚本也不会收集它们。必须从 `8.137.78.198` 单独、安全地导出并审查这些文件，再在新主机安装对应的 frps/nginx；不要从未知默认配置推断上游端口或证书路径。frps 配置和 frpc 配置都含有认证材料，应分别设为仅服务账号可读。

新主机至少允许公网 TCP `80`/`443` 到 nginx，并允许 frpc 到新 frps 的监听端口；若 frps 与 frpc 同机，可把 frps 绑定到回环并避免公网暴露。当前示例的 frps 端口是 `41143`，但应以实际导出的 `frps.toml` 为准。若 frpc 仍需在另一台机器运行，只向确定的客户端地址开放该端口，不要默认对全网开放。配置好证书后，将 `frpc.toml` 的服务器地址/端口以及 nginx 上游改为新拓扑，并在代码托管之外更新这些秘密配置；应用若通过新公网 IP 而不是域名访问，还必须把该主机名/IP加入 `PQAGENT_TRUSTED_HOSTS`，否则会得到 `403`。

切换前先在新主机启动 frps、nginx、应用和 frpc，用临时 Host 解析测试，不先改公网 DNS：

```sh
curl --resolve pqagent.cryptollm.net:443:<NEW_PUBLIC_IP> \
  --cacert /path/to/trusted-or-self-signed-certificate \
  -o /dev/null -w '%{http_code}\n' https://pqagent.cryptollm.net/
```

自签名场景应把证书分发给客户端并通过 `--cacert` 或系统信任库验证；正式域名建议安装受信 CA 证书。用 `Host`/`Origin` 与浏览器一致的请求验证登录和会话，再降低旧 DNS TTL、把 A 记录指向新主机。DNS 传播期间新旧 frps 都可能收到连接，应保持两边状态和入口一致或选择短时切换窗口。回滚时把 DNS 指回旧服务器，不要只停止新 nginx。

## 验收清单

- `run.sh status` 显示容器为 `running`，`docker inspect` 的退出码正常；无宿主机端口冲突或反复重启。
- 新主机本地验证通过：未带 token 的站点返回 `401`，错误 Host/Origin 不泄露页面；带容器当前日志中新 token 的链接可换取会话 cookie。自签名证书通过 `--cacert` 验证，DNS 用 `--resolve` 或真实 A 记录确认指向预期主机。
- `run.sh verify` 成功创建标准会话，确认会话结果写入还原后的 results；容器状态目录仍使用迁入的 `state`，没有误用仓库内另一份空状态。
- 会话中恰好可见 12 个内置 PQ 技能，`pqagent doctor`/`pqagent_doctor` 报告通过；`run.sh verify` 还应确认 `pqagent-model` 已注册且生成的配置行正确。
- 可选执行一次最小模型调用，确认新主机到 `model.json` 中 API 端点的 DNS、路由、代理、防火墙和 TLS 可用。不要在命令、截图或日志中打印 API key；模型不可达时先查网络和出站策略，不要通过改镜像或把 key 写入参数来绕过。
- 最后通过公网域名验证登录与会话；确认新容器日志含本次启动的 token，且没有把日志或 `run.sh url` 输出保存到共享位置。重启容器后应得到不同的新 token。

## 回滚

最快回滚是在旧主机保留原应用容器、旧 frpc 和旧状态。新主机切换失败时，先停止新应用和新 frpc，再启动旧应用和旧 frpc；方案 A 不需要改 DNS，方案 B 需把 DNS 指回旧入口。同一主机的 `18080` 只能由一个进程绑定，必须按“先停后启”的顺序操作。

若新主机已导入 `--include-rollback`，可停止新应用和 frpc 后，用迁入的旧脚本、旧 runtime 和旧 state 在新主机启动旧版本。旧 state 是导出时点的快照，不包含切换后新建的会话；不要把新版本仍在写入的 state 热拷贝进旧版本，也不要让新旧进程共享同一个状态目录。新版本切换后产生的数据应保留在原处，直到确认不再需要审计或恢复；本迁移不承诺从新状态降级到旧版本。
