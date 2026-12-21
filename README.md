# Crypto Harness

English | [中文](README.zh.md)

![Crypto Harness logo](assets/brand/mark.png)

Crypto Harness is an open-source cryptanalysis agent harness: it carries cryptanalysis skills, tools, and workflows into a plugin-based agent runtime. Crypto here refers to cryptanalysis, not cryptocurrency, trading, or a cryptography course.

Crypto Harness is built on DeepSeek Harness, an open-source agent harness published under the MIT License. It preserves the upstream plugin architecture and adds the Crypto Harness identity, Web experience, and cryptanalysis extension path. The identity record lives in [BRAND.md](BRAND.md), and upstream brand-use guidance lives in [BRAND_GUIDELINES.md](BRAND_GUIDELINES.md).

## Positioning and key features

- **Cryptanalysis focus.** Crypto Harness is the runtime for cryptanalysis skills, tools, and shared workflows. It provides no cryptocurrency or trading features.
- **Everything is a plugin.** Profiles compose Cordis plugins into an ordered patch stack, so deployments can add, replace, or remove capabilities without changing the core agent loop.
- **Analysis-ready sessions.** Durable Sessions, file and shell tools, web access, subagents, schedules, and approval controls support long-running analysis work.
- **Web-first operation.** The Web UI is the primary surface; `crypto-harness` also launches the `web`, `headless`, `sdk`, `acp`, and `cua-mcp` profiles.
- **Configurable model access.** Deployments configure model providers and credentials per profile; the retained upstream provider adapters remain available as optional providers.

<a id="run"></a>

## Run

### Install from npm

Install Node.js, then install the published package and start the Web UI:

```sh
npm install -g @deepseek-ai/dsh
crypto-harness web
```

The command starts the Web UI at `http://127.0.0.1:3080` by default and opens it in the default browser for a local launch. An SSH launch only prints the host URL because the SSH client or editor owns the local forwarded address. Pass `--no-open` to run the server without opening a browser. See the [Web UI guide](docs/user/guide/index.md).

The primary command is `crypto-harness`. The `dsh` command remains as a compatibility alias and prints a deprecation notice. `CRYPTO_HOME` selects the harness home (`~/.crypto-harness` by default); `DSH_HOME` and an existing `~/.dsh` directory remain compatible fallbacks. Legacy `DSH_*` environment settings remain readable where a `CRYPTO_*` replacement exists.

<a id="run-from-source"></a>

### Run from source

To run from a repository checkout:

```sh
cd /path/to/crypto-harness
pnpm install
pnpm run build
pnpm crypto-harness web
```

`pnpm run build` prepares the repository artifacts. `pnpm crypto-harness web` uses those built artifacts without rebuilding.

## Documentation

- [Web UI guide](docs/user/guide/index.md)
- [Development guide](docs/development.md)
- [Architecture](docs/architecture.md)
- [CLI reference](apps/cli/README.md)

The documentation website is built from this repository with `pnpm run docs:build`.

## Desktop

Desktop packaging, signing, and updating are owned by the Desktop team. Shared brand constants, assets, and the Web UI changes that flow into Desktop are listed in the [Desktop brand handoff](docs/desktop-brand-handoff.md).

Review the [safety notice](SAFETY.md) before running the project.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). For agents, follow [AGENTS.md](AGENTS.md).

## Upstream attribution

Crypto Harness is built on DeepSeek Harness, the open-source agent harness at [github.com/deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness). The upstream MIT license remains in [LICENSE](LICENSE), and third-party attribution remains in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

[MIT](LICENSE)

Third-party dependencies and their licenses are disclosed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
