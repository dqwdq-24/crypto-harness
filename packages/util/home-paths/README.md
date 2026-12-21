---
description: "Shared resolution of the Crypto Harness home, its compatibility environment names, category paths, and the shared agent configuration root, plus tilde expansion and stable watch paths."
kind: "package-library"
---

# @deepseek-ai/dsh-home-paths

English | [中文](README.zh.md)

## Summary

`@deepseek-ai/dsh-home-paths` resolves the Crypto Harness data root and the shared agent configuration root. An explicit path wins over `CRYPTO_HOME`, then `DSH_HOME`, then the operating-system home default; blank values are ignored. When the default directory is absent and legacy `.dsh` exists, resolution reads the legacy directory during migration. Public helpers render roots without machine paths, expand bare or current-user tilde forms, and canonicalize watch targets whose final components do not exist. Import it directly, not through `cordis.yml`.

## Table of Contents

- [Use this package](#use-this-package)
- [Understand the implementation](#understand-the-implementation)
- [Further Exploration](#further-exploration)
- [Known Limitations and Deferred Work](#known-limitations-and-deferred-work)
- [Dev Note](#dev-note)

-----

<a id="use-this-package"></a>
## Use this package

Use these helpers wherever a package must agree with the rest of the harness about where user data lives: resolve the home once, then derive every child path from it.

### Resolving the home

```ts
import { resolveDshHome, dshHomePath, dshCachePath } from '@deepseek-ai/dsh-home-paths'

const home = resolveDshHome()                // explicit path, CRYPTO_HOME, DSH_HOME, then ~/.crypto-harness
const settings = dshHomePath('settings')     // join one child onto the resolved home
const cache = dshCachePath('models')         // $CRYPTO_HOME/cache/models, default ~/.crypto-harness/cache/models
```

An explicit configured path has the highest precedence, then `CRYPTO_HOME`, then `DSH_HOME`, then the current default `~/.crypto-harness`. If that directory does not exist and the legacy `.dsh` directory exists under the operating-system home, the legacy directory is used until the current default exists. Empty or whitespace-only environment values are unset, so a blank override never resolves the home to the current working directory. A blank explicit path, a path containing a NUL byte, or an unsupported named-user tilde form throws `HomePathError` with code `INVALID_HOME_PATH`.

`resolveHarnessHome` returns the selected path and its source. For a legacy-default result, `harnessHomeMigrationNotice` returns a one-line migration notice naming the actual legacy and destination paths; user-visible launchers print it once per invocation.

`dshCachePath(...segments)` derives paths from the resolved home's `cache` directory. With no segments it returns the cache directory itself. Pass an initial options object, `dshCachePath({ dshHome: home }, ...segments)`, to use an explicit configured home with the same precedence and tilde expansion. It returns an absolute path without creating directories.

<a id="choosing-a-category"></a>
### Choosing a category for a new path

```ts
import { dshPath } from '@deepseek-ai/dsh-home-paths'

const index = dshPath('state', 'my-plugin', 'index.json')             // $CRYPTO_HOME/state/my-plugin/index.json
const models = dshPath({ category: 'cache', dshHome: '~/other-dsh' }, 'my-plugin') // ~/other-dsh/cache/my-plugin
```

A new file under the home uses `dshPath(category, ...segments)` and passes its owner's directory name, normally the package name without the `@deepseek-ai/dsh-` prefix, as the first segment. Use `config` for files a person writes to configure the harness, `data` for records whose loss loses user work, sign-ins, or installed software, `state` for logs, indexes, ids, and other records the harness can lose without losing user work, `cache` for content it can rebuild or download again, and `backup` for backup archives, which users can delete at any time without affecting the harness. Loader `!!js` config expressions receive the same function, for example `root: !!js dshPath('data', 'my-plugin')`. `dshPath` returns an absolute path without creating directories.

Existing entries keep their current locations: conventional top-level entries such as `sessions/`, `profiles/`, `skills/`, `AGENTS.md`, `.env`, and `.credentials.yaml` stay at the top level, and the [home path categories proposal](../../../.agents/notes/proposed/architecture/2026-11-04-dsh-home-path-categories.md) lists the category of every other existing path.

### Resolving the shared agents root

```ts
import { resolveAgentsHome, agentsHomeDisplay } from '@deepseek-ai/dsh-home-paths'

const agents = resolveAgentsHome()   // configured path, else DSH_AGENTS_HOME, else ~/.agents
agentsHomeDisplay(agents)            // ~/.agents, or DSH_AGENTS_HOME for any configured root
```

`resolveAgentsHome` applies the same explicit-over-environment-over-default precedence, blank-value handling, tilde expansion, and path validation as `resolveDshHome`. The root is deliberately outside the Harness home because other agent tools share it; `dsh-agent-instructions` reads its user-global `AGENTS.md`, and `dsh-skill-filesystem` scans its `skills/` directory.

### Displaying a home

For user-facing paths, render a root symbolically rather than as a machine path. `dshHomeDisplay` reports `~/.crypto-harness` for the current default, `$CRYPTO_HOME` or `$CRYPTO_HOME` for the matching environment selection, and `~/.crypto-harness` only while the legacy default fallback is active. The default shared agents root displays as `~/.agents`, and any configured shared agents root as `DSH_AGENTS_HOME`. None of these display forms leaks an absolute machine path.

### Expanding user paths

`expandHomePath` expands a leading `~`, `~/`, or `~\` against the operating-system home and leaves everything else untouched — non-tilde paths and named-user forms such as `~alice/...` pass through unchanged.

### Canonicalizing watch paths

`canonicalizeWatchPath` gives a native filesystem watcher one canonical spelling of its target: the deepest existing ancestor is resolved through `realpath` and any missing suffix is restored, so a file or directory can be watched before it is created. This prevents Windows from treating a regular-file ancestor as ordinary absence, and prevents 8.3 short-name aliases from mixing with the long paths the native watcher backend emits.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The package is built on one principle: harness user data lives under one root, and the shared agent configuration root stays separate because other agent tools read it too. `resolveHarnessHome` owns the home precedence, compatibility environment names, and filesystem fallback; `resolveRoot` owns the shared agents-root rule.

### Source map

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Home resolution, path joining, display, tilde expansion, and watch-path canonicalization |

### Resolution rules

`resolveHarnessHome` reads the explicit override, then `readBrandEnv(environment, 'HOME')`, which selects `CRYPTO_HOME` before `DSH_HOME`. Without either value it selects `~/.crypto-harness`, except that an absent current default with an existing legacy `.dsh` directory selects the legacy directory. `resolveDshHome` returns the selected path, and `harnessHomeMigrationNotice` describes a legacy-default selection. `resolveAgentsHome` reads the explicit value for `DSH_AGENTS_HOME` or `~/.agents`. Every selected path is tilde-expanded, validated, and normalized to an absolute path; `dshHomePath` and `dshPath` join child segments with Node's platform path rules. The display helpers compare the resolved path against known defaults and environment selections, so neither default nor configured roots leak absolute machine paths.

### Canonicalization mechanics

`canonicalizeWatchPath` walks up from the target until it finds an existing ancestor, resolves it with `realpath`, proves it is an enumerable directory, and restores the missing suffix. Errors other than absence propagate, and a missing-suffix ancestor that is not a directory is rejected.

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

Read these pages when you need the launcher or the consumers that depend on a single home root.

- [Boot package](../../boot/app-boot/README.md) — the launcher that resolves the home before any plugin mounts.
- [Shell environment](../../shell/shell-env/README.md) — how `DSH_HOME` reaches model shell calls.
- [Anonymous user id](../../identity/anonymous-user-id/README.md) — a stored identity file under the resolved home.

-----

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>


These limits define when the helpers are not the right tool. They are current package constraints, not a task backlog.

- **Expansion is deliberately narrow** — only bare `~`, `~/...`, and `~\...` use the current operating-system home; named-user forms such as `~alice/...`, environment variables, and shell expressions remain unchanged.
- **Home resolution validates input only** — `HomePathError` reports blank, NUL-containing, and unsupported named-user tilde paths; filesystem permissions and directory creation remain the caller's responsibility.
- **Canonicalization reads but never mutates** — `canonicalizeWatchPath` performs `realpath` probes and propagates errors other than absence; callers still own directory creation, permissions, and trust policy for the resulting path.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
