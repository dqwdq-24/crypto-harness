---
description: "The cryptanalysis package group: how team-authored skills and configured local tools plug into Crypto Harness, for readers choosing or maintaining the family."
kind: "package-group"
---

# cryptanalysis/ — cryptanalysis capability plugins

English | [中文](README.zh.md)

## Summary

This group carries cryptanalysis capabilities without adding domain techniques to the core harness. `skill-cryptanalysis` ships and discovers 12 PQAgent skill directories covering 11 families, `tool-cryptanalysis-local` exposes configured local commands as validated model tools, and `bundle-cryptanalysis` mounts the skill layer in the default Web profile and ships an opt-in PQAgent overlay. The default command adapter remains disabled; deployments own the container toolchain, workspace, execution limits, and credentials.

## Table of Contents

- [Packages](#packages)
- [Related documentation](#related-documentation)
- [Dev Note](#dev-note)

-----

<a id="packages"></a>
## Packages

| Package | Role |
|---|---|
| [`skill-cryptanalysis/`](skill-cryptanalysis/README.md) | Ships and discovers bundled PQAgent skill directories or a replacement asset root |
| [`tool-cryptanalysis-local/`](tool-cryptanalysis-local/README.md) | Exposes configured local commands as permission-aware model tools |
| [`bundle-cryptanalysis/`](bundle-cryptanalysis/README.md) | Adds the skill layer to Web and ships an opt-in PQAgent tool overlay |

<a id="related-documentation"></a>
## Related documentation

- [Cryptanalysis plugin integration](../../docs/user/guide/cryptanalysis.md) — deployment, team replacement, permissions, and security guidance.
- [Cryptanalysis subsystem](../../docs/subsystems/cryptanalysis.md) — plugin responsibilities, discovery, command execution, profile composition, and security rules.
- [Skill package family](../skill/README.md) — how packaged providers join the session skill catalog.

<a id="dev-note"></a>
## Dev Note

None.
