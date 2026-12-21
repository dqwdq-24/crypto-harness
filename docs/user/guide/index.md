# Crypto Harness quickstart

English | [中文](index.zh.md)

![Crypto Harness logo](../../../assets/brand/mark.png)

Crypto Harness is a cryptanalysis agent harness that combines a plugin-based agent runtime with cryptanalysis skills, tools, and workflows. Crypto here refers to cryptanalysis, not cryptocurrency or trading.

## What Crypto Harness provides

- **Composable capabilities.** Profiles combine Cordis plugins into an ordered patch stack, so you can add or replace models, tools, skills, and interfaces without changing the core agent loop.
- **Durable Sessions.** Conversation history, tool results, runtime context, and model requests stay reconstructable from each Session log.
- **Web-first work surface.** The Web UI provides model settings, workspaces, approvals, and long-running Session control; `crypto-harness` also runs the `headless`, `sdk`, `acp`, and `cua-mcp` profiles.
- **Configurable providers.** Model providers and credentials are deployment settings; the retained upstream provider adapters remain available as optional providers.

## Start the Web UI

Start the Web UI through the [root README](../../../README.md#run); the command prints its URL. This guide begins after that server is running. The `crypto-harness` process uses its invoking directory as the default filesystem location, but a fresh Web UI has no selected workspace until you add one.

## Configure a model

Open **Settings → Models**, choose a model provider, enter its API key, and save it. The model route becomes usable immediately without restarting the server.

The [model configuration guide](./providers.md) covers the built-in provider, other providers, and custom OpenAI-compatible endpoints.

## Choose a workspace

Click **Choose workspace**, add the project directory where you started `crypto-harness`, and select it. The session composer remains unavailable until a workspace is selected.

## Run a task

Start a session and send:

> Summarize this repository and identify its main packages.

The agent can read and edit workspace files, run commands, delegate work, and maintain a plan. The Web UI asks before operations that require approval under the active permission policy.

## Continue

- [Configure models](./providers.md)
- [Import chats](./deepseek-chat-import.md)
- [Use computer use](./computer-use.md)
- [Add cryptanalysis plugins](./cryptanalysis.md)
- [Send messages between Sessions](../session-control.md)
- [Use the Python SDK](./python-sdk.md)
- [Publish the Web UI behind a reverse proxy](./public-deployments.md)
- [Uninstall the Desktop app](./desktop-uninstall-cleanup.md)
- [Use other CLI modes](../../../apps/cli/README.md)
- [Develop a plugin](../develop/basic/index.md)
