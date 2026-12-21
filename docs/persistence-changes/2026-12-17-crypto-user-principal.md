---
description: "Records a persistence type transition and its compatibility acknowledgement."
kind: persistence-change
---

# 2026-12-17-crypto-user-principal

English | [中文](2026-12-17-crypto-user-principal.zh.md)

## Summary

Adds the crypto-user principal variant to persisted Remote user-message sources when an authenticated Crypto Harness browser user prompts an owned Session.

## Table of Contents

- [Declaration](#declaration)
- [Compatibility](#compatibility)
- [Verification](#verification)
- [Dev Note](#dev-note)

<a id="declaration"></a>
## Declaration

```yaml persistence-change
schemaVersion: 1
id: 2026-12-17-crypto-user-principal
baseline: false
changes:
  - root: "event:agent/inbox/spliced"
    previous: "2026-11-25-latest-reminder-source"
    after: "874561617c3fe9f067a589e230191d18f5ca9965c83a7bae500acde49cdcaf94"
    decision: same-version
  - root: "event:developer/message"
    previous: "2026-11-25-latest-reminder-source"
    after: "50db44467270ff9e479fb7f81320225becf49c3964e0071426e286e50dc31e79"
    decision: same-version
  - root: "event:session/title-llm-request"
    previous: "2026-11-25-latest-reminder-source"
    after: "e5f31e85c379d29b5d9ee66ef46aa9f49b6d8197ad8ed64ee0b47f3f1ae4a999"
    decision: same-version
  - root: "event:user/message"
    previous: "2026-11-25-latest-reminder-source"
    after: "e5976eac9aad84cf2fc94738a0df37ae6ca08268d87f59c9801fdd1f4c4311b5"
    decision: same-version
```

<a id="compatibility"></a>
## Compatibility

Owner and in-process prompts omit the optional principal, so existing Session logs and owner sources are unchanged. New records keep source kind 'user' and add a JSON principal containing the stable tenant user id, provider-scoped subject, and optional display name; no credential or authorization fact is added. Readers that do not know this optional principal kind keep it as metadata and render the message as ordinary user input. Crypto Harness readers authorize from the durable ownership registry rather than trusting a recorded principal, and current readers accept older logs without this variant as owner-origin input. SESSION_FORMAT_VERSION does not change.

<a id="verification"></a>
## Verification

Targeted Vitest suites for crypto-tenant, crypto-auth, llm-crypto-platform, connection, file-upload, session-log-export, session-controller, workspace-controller, workspace-files, terminal-controller, directory-picker, workspace, and the Web auth profile: 125 files and 2,289 tests passed. pnpm run typecheck passed all five gates; pnpm run build:check passed both aggregate checks.

<a id="dev-note"></a>
## Dev Note

None.
