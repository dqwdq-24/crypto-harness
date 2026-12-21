# 目标服务器部署手册（Phase 2/3）

本目录把 Web 服务部署到 `8.137.78.198` 的标准路径：应用位于
`/opt/crypto-harness`，数据位于 `/srv/pqagent`，容器只发布到
`127.0.0.1:18090`，公网入口为 `https://chat.cryptollm.net/`。

> **阶段限制：** Phase 1 只交付并验证脚本，不创建完整迁移包，不连接目标
> 服务器，不启动容器，不修改 nginx、frp、DNS，也不停止 `new_webui`。只有
> Phase 2 获批后才能导出、传输和导入；只有 Phase 3 获批后才能切换 nginx。

## 1. 先解决目标机空间

目标机的 Docker 数据目录是 `/data/docker`。导入器会先查询 Docker 实际的
`DockerRootDir`，并要求该文件系统至少有 **25 GiB** 可用空间；不足时会在
加载镜像前失败。当前 `/data` 只有约 14 GiB，即使 `/` 空间充足也不能直接
导入，因为镜像解压层写入 `/data/docker`，而不是 `/`。

Phase 2 前必须经主机负责人批准并完成以下一种准备：扩容 `/data`、把 Docker
数据盘迁移到有足够容量的文件系统，或正式调整 Docker 的 `DockerRootDir`。
导入脚本不会调整分区、挂载、交换空间或 Docker 配置。建议为镜像导入、
日志和后续结果预留至少 50 GiB；导入过程会同时读取约 6.5 GiB 压缩包并解压
约 17 GiB 镜像。迁移准备完成后在目标机确认：

```sh
docker info --format 'DockerRootDir={{.DockerRootDir}}'
df -h "$(docker info --format '{{.DockerRootDir}}')"
docker version --format '{{.Server.Version}}'
```

Docker 必须为 24 或更高版本，主机必须是 Linux x86_64 且内核支持 Landlock。
当前机器约有 5 GiB 可用内存和 8 vCPU；建议在 Phase 2 前通过关闭无关服务或
增配使常驻可用内存达到约 8 GiB。如果无法增配，应经负责人批准配置
4–8 GiB 的磁盘交换空间，避免镜像解压和 OCR/分析工具同时运行时发生 OOM。
导入器会实际运行 `landlock-run --probe`，不根据内核版本猜测支持情况。

## 2. Phase 2：导出并传输

在旧工作站冻结最终数据前，先停止旧 Web 进程，使 `state` 与
`workspace/results` 来自同一时点。保留旧容器、旧目录和旧启动方式作为
回滚点。下面的导出命令只创建新的目标格式迁移包，不操作旧服务：

```sh
cd /home/xuanzhi/code/crypto-harness
deploy/pqagent-web/target-server/export-bundle.sh \
  --output /home/xuanzhi/pqagent-chat-target-20261218
```

脚本先核对源镜像与 `IMAGE_SHA256SUMS`，再复制压缩镜像并比较源、副本摘要。
它生成裁剪后的运行时、配置、状态和工作区归档，记录镜像 ID、manifest ID
和 linux/amd64 平台，最后用 `MANIFEST.sha256` 覆盖包内所有文件。脚本不显示
配置内容。迁移包含模型密钥，目录权限为 `0700`，归档和清单为 `0600`；只能
经已经认证并加密的链路传输，例如受信内网上的 `rsync`：

```sh
rsync -aH --numeric-ids \
  /home/xuanzhi/pqagent-chat-target-20261218/ \
  root@8.137.78.198:/root/pqagent-chat-target-20261218/
```

传输后在目标机重新校验，不把 `rsync` 成功当成完整性证明：

```sh
sudo bash /root/pqagent-chat-target-20261218/scripts/import-bundle.sh \
  --bundle /root/pqagent-chat-target-20261218 \
  --verify-only
```

## 3. Phase 2：导入、启动和本机验证

`--verify-only` 只检查哈希、布局与镜像元数据。正式导入手动指定迁移包：

```sh
sudo bash /root/pqagent-chat-target-20261218/scripts/import-bundle.sh \
  --bundle /root/pqagent-chat-target-20261218
```

导入器先确认 Docker 数据目录空间和容器名称，再暂存并验证运行时、Node 24、
Landlock、12 个 PQAgent skills、`model.json`、工作区和状态，之后把配置及
运行数据所有者设为 UID/GID 1000，目录设为 `0700`，配置文件设为 `0600`。
最后用 `gzip -dc | docker load` 加载镜像并核对完整镜像 ID 和平台。它不启动
容器，也不修改 nginx、frp、DNS 或任何其他服务。

非空的目标目录默认拒绝覆盖。显式传入 `--force` 时，旧目录会改名为同级的
`*.preimport-<UTC 时间>` 备份；脚本不删除这些备份。若
`crypto-harness-web` 已存在则始终拒绝导入，即使使用 `--force`，以免替换
正在被容器 bind mount 的目录。

导入成功后启动并验证：

```sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/start.sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/status.sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/verify.sh
```

`verify.sh` 从容器当前日志中提取启动 token 但不会打印它，通过
`127.0.0.1:18090` 并使用 `Host` 和 `Origin` 均为
`https://chat.cryptollm.net` 的请求创建验证会话，检查 12 个技能以及
`pqagent-model` 和两个本地分析工具的配置。首次运行会写入
`/srv/pqagent/state/generated/pqagent-web.patch.json`，并在状态目录创建一个
验证会话，这是预期行为。

不要使用会输出 token 的 Docker 日志命令。确实需要在受信本地终端登录时，
显式运行下列命令；输出的 URL 本身就是凭据，不要粘贴到工单、聊天、监控或
共享日志：

```sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/url.sh
```

停止新容器可运行 `stop.sh`；它保留 `/srv/pqagent` 下的状态和结果。再次运行
`start.sh` 会创建新容器并生成新 token，旧登录链接随即失效。

## 4. Phase 3：暂停旧聊天并切换 nginx

只有在 Phase 3 获批、本机 `verify.sh` 已通过且确认 `new_webui` 是应暂停的
旧聊天容器后，才执行切换。脚本会先按 UTC 时间戳把现有配置备份到
`/root/pqagent-backups/`，安装 `chat.cryptollm.net.conf` 并运行 `nginx -t`；
只有验证成功才 reload。`--pause-chat` 会先暂停 `new_webui`，所以还必须
显式给出 `--confirm-pause-chat`。默认不带这两个参数时不会停止任何容器：

```sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/apply-chat-nginx.sh \
  --pause-chat --confirm-pause-chat
```

新配置只替换 `/etc/nginx/conf.d/chat.cryptollm.net.conf`。它保留 80 端口
ACME 路径 `/www/wwwroot/pqagent.cryptollm.net` 和 HTTPS 跳转，使用
`/etc/letsencrypt/live/chat.cryptollm.net/` 下既有证书，把 `/` 及 WebSocket
请求反向代理到 `127.0.0.1:18090`。测试或 reload 失败时脚本自动恢复备份；
如果它已暂停 `new_webui`，也会重新启动该容器。脚本不会修改其他 nginx
配置、frp 或 DNS。

切换后先在目标机再次运行 `verify.sh`，再从受信客户端检查 HTTPS、ACME
路径、登录和一次正常会话。未带 token 的站点状态可由下面命令观察，输出
不应包含页面内容或凭据：

```sh
curl --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' https://chat.cryptollm.net/
```

随后只为本次验收在受信终端显式运行 `url.sh`，在浏览器中完成登录；不要
记录或转发该 URL。验收还应确认 `new_webui` 保持暂停、没有容器反复重启、
新会话写入 `/srv/pqagent/state` 与 `/srv/pqagent/workspace/results`，并且
模型调用可达。模型 key 仅在容器内由 `/config/api-key` 读取，不进入 Docker
参数、迁移命令或检查输出。

## 5. 回滚

最快的回滚是恢复上一版 nginx 配置并重新启动旧聊天。下面命令在 nginx
恢复并 reload 成功后，停止 `crypto-harness-web`、启动 `new_webui`；两个
容器动作都来自显式参数：

```sh
sudo /opt/crypto-harness/deploy/pqagent-web/target-server/rollback.sh \
  --start-chat --stop-new
```

默认恢复备份目录中时间戳最新的一份。需要指定备份时使用
`--backup /root/pqagent-backups/chat.cryptollm.net.conf.<UTC>.bak`。回滚后的
nginx 校验或 reload 失败时，脚本会恢复切换前的当前配置。确认不再需要
新容器后才能显式增加 `--remove-new`；该选项要求容器已经停止，不会代为
停止。不要用新版本产生的数据覆盖旧版状态，也不要热拷贝仍在写入的数据。

旧工作站、旧容器和旧数据在验收完成前都应保留。迁移包仍含密钥；确认
不再需要审计或重试后，按批准的密钥销毁流程删除源端和传输副本，不能把
它们移入公开备份或日志系统。
