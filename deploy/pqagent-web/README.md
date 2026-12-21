# PQAgent Web deployment

This directory packages the production-style Crypto Harness Web launch around the existing `pqagent-security:2026.10.20-web-r2` image. The entrypoint validates the mounted model configuration and the twelve bundled assessment skills, generates a credential-free Cordis overlay, and starts the Web profile on one concrete container address.

To move this deployment to another Linux host, including storage sizing, secret handling, network cutover, verification, and rollback, follow [MIGRATION.md](MIGRATION.md). The migration export and import scripts create and verify a self-describing bundle without starting services.

For the approved `chat.cryptollm.net` deployment to `8.137.78.198`, use the
standard-path packaging and cutover runbook in
[`target-server/README.md`](target-server/README.md). Its scripts target
`/opt/crypto-harness`, `/srv/pqagent`, and loopback port `18090`; they are not
the original-path migration described below.

## Prerequisites

- A built repository checkout containing `apps/cli/lib/bin.js` and the cryptanalysis bundle. The repository, this deployment directory, the model configuration, and inputs are mounted read-only.
- A Linux x86-64 `landlock-run` executable. The launcher uses the existing ignored path `native/system/packages/linux-x64/bin/landlock-run` when present. If it is missing, pass `PQAGENT_LANDLOCK_BIN` or `--landlock-bin`; the launcher refuses to overwrite a different existing binary and prints the installed SHA-256 digest.
- A host Node 24 executable if the image's Node is older. The default candidate is `/tmp/crypto-harness-toolchain.DmwrtA/bin/node`. The launcher checks the major version and mounts the executable at `/node24`.
- A readable `/config/model.json` and optionally `/config/api-key` inside the container. The API key file is mounted read-only, read by the entrypoint, and assigned only to the child process environment; its contents never enter the generated patch or Docker arguments.
- A writable `/state` and `/workspace/results`. The entrypoint creates `/tmp/pqagent-home` with mode `0700`, XDG directories, `HOME=/tmp/pqagent-home`, and `TMPDIR=/tmp`. This is required because Sage writes under `$HOME/.sage` while the local command sandboxes run with `workspace-write`.
- Docker access on the host. The launcher never stops or replaces another running container. It only replaces a stopped container carrying its own `pqagent-web.managed=true` label.

## Network topology

The Web process rejects wildcard bind addresses, so the container listens on its own address from `hostname -i` and Docker publishes only `127.0.0.1:<port>:<port>`. The default host port is `18080`. The existing frpc proxy forwards local port `18080` to remote port `16080`, and nginx terminates HTTPS for `pqagent.cryptollm.net` on `8.137.78.198`.

The default public root is `https://pqagent.cryptollm.net/`. Host and Origin checks use the configured trusted-host authorities, which include the public DNS name, the public address, the private network addresses, and loopback. TLS is not terminated inside this container. The existing certificate is self-signed, so clients must trust it explicitly or use a trusted replacement.

## Start and verify

Run from the repository root:

```sh
deploy/pqagent-web/run.sh start
deploy/pqagent-web/run.sh status
deploy/pqagent-web/run.sh verify
deploy/pqagent-web/run.sh url
```

The defaults create container `crypto-harness-web`, mount the checked-in deployment at `/opt/pqagent-web`, mount the repository at `/repo`, use `127.0.0.1:18080`, and keep state, input, and results under `deploy/pqagent-web/var/`. Override the paths or name with flags such as `--config-dir`, `--state-dir`, `--input-dir`, `--results-dir`, `--container-name`, and `--port`, or with the `PQAGENT_*` variables listed by `deploy/pqagent-web/run.sh --help`.

`verify` reads the launch token from `docker logs`, exchanges it through `127.0.0.1:<port>` with the public Host and Origin headers, creates a standard-preset session in `/workspace/results`, checks that all twelve bundled skill names are present, verifies that `pqagent-model` is registered, and checks the generated model and tool rows without printing their endpoint or any credential. `url` prints only the tokenized public login URL; do not paste it into tickets or logs.

`logs` prints the last 200 container log lines and can therefore contain a launch token. `stop` stops the named container and preserves its bind-mounted state. A later `start` with the same managed container name replaces the stopped container and generates a new launch token.

## Switch from the existing deployment

The existing `pqagent-web-*` container is not named by the new launcher's default `crypto-harness-web` start command and is never stopped automatically.

To validate the new package on a test port without interrupting production, use separate state and results directories:

```sh
deploy/pqagent-web/run.sh start --container-name pqagent-web-next --port 18081 \
  --state-dir "$PWD/deploy/pqagent-web/var/switch-state" \
  --results-dir "$PWD/deploy/pqagent-web/var/switch-results"
deploy/pqagent-web/run.sh verify --container-name pqagent-web-next --port 18081 \
  --state-dir "$PWD/deploy/pqagent-web/var/switch-state"
```

The test container still advertises `https://pqagent.cryptollm.net/`, so `verify` exercises the public Host and Origin trust fence against the local port. Public traffic remains on port `18080` until cutover.

For cutover, stop the test instance, retain the old container, stop the old process, and bind the new deployment to `18080` with frpc and nginx unchanged:

```sh
deploy/pqagent-web/run.sh stop --container-name pqagent-web-next
docker stop <old-pqagent-container>
deploy/pqagent-web/run.sh start --port 18080 \
  --state-dir "$PWD/deploy/pqagent-web/var/switch-state" \
  --results-dir "$PWD/deploy/pqagent-web/var/switch-results"
deploy/pqagent-web/run.sh verify
```

Expect a short cutover gap because the same host port cannot be bound twice. To roll back, stop the new container and start the retained old container without changing frpc or nginx:

```sh
deploy/pqagent-web/run.sh stop
docker start <old-pqagent-container>
```

## Configuration and updates

`model.json` contains exactly these fields: `base_url`, `model`, `context_window`, `max_tokens`, and `compat`. The entrypoint requires an HTTP(S) API root without credentials, query, or fragment, rejects a `/chat/completions` suffix, requires positive integer limits with `max_tokens < context_window`, and passes the `compat` object through to the OpenAI-completions provider. The API key file may be absent or empty; either case launches with the local placeholder `local-no-key`. Change model settings only in the read-only config mount, then stop and start the managed container so the entrypoint generates a fresh overlay.

Keep the API key file permission-restricted on the host, for example mode `0600`. Never add the key to a Docker `--env`, `--env-file`, image layer, generated patch, shell history, or repository file.

The skill asset directory must contain exactly the twelve expected child directories, each with a `SKILL.md`. After updating the checkout, run `pnpm run build` so `apps/cli/lib` and the cryptanalysis package artifacts are current before restarting the container. A prompt change in `prompt.txt` or a skill catalog change also requires a container restart because both are incorporated into startup configuration.

## Isolation and limits

This is a single-user local launch-token deployment. The random launch token authenticates an owner browser, and the Web adapter is not an in-process multi-user login system. Do not expose it as a shared multi-tenant service.

The container has all Linux capabilities dropped, `no-new-privileges`, private IPC shared memory of 2 GB, and read-only repository, deployment, configuration, and input mounts. Model calls may reach the configured remote endpoint, and the agent can execute installed analysis tools inside the container and writable results directory. The Landlock or bubblewrap runner confines local tool subprocesses further; the container alone is not a substitute for that sandbox.

The Web server itself listens over plain HTTP on the container address. Keep its host publication on loopback and terminate TLS in nginx. Do not publish the container port on all host interfaces.

## Troubleshooting

- **`403` from an API check:** confirm `PQAGENT_PUBLIC_URL`, `PQAGENT_TRUSTED_HOSTS`, nginx's Host header, and browser Origin all name an allowed public authority. The bind address is accepted separately but does not replace the public host.
- **`agent-preset/invalid` or session creation waiting for `pluginManager`:** keep `plugin-manager` and `tool-plugin-manager` enabled. The standard preset requires them; this deployment disables only telemetry, direct provider, web, inventory, and related rows that do not participate in session creation.
- **Sage or `pqagent_doctor` cannot write its home:** confirm the entrypoint created `/tmp/pqagent-home` as mode `0700`, `HOME=/tmp/pqagent-home`, `TMPDIR=/tmp`, and `pqagent_doctor` uses `workspace-write`. A read-only permission mode fails because Sage writes `$HOME/.sage`.
- **Landlock unavailable or disabled:** confirm the mounted `/repo/native/system/packages/linux-x64/bin/landlock-run` is executable and matches the intended binary digest. Alternatively make `bwrap` available in the image. Do not run the container with added capabilities or without the sandbox.
- **Model or skill startup error:** inspect `deploy/pqagent-web/run.sh logs`. Missing, malformed, or incorrectly named model fields and any skill directory count other than twelve fail before the Web server starts.
- **Public URL fails while local verification passes:** check that the existing frpc process is connected and still maps local port `18080` to remote port `16080`, then check nginx's upstream and certificate for `pqagent.cryptollm.net`. This launcher does not restart, edit, or validate frpc or nginx.
