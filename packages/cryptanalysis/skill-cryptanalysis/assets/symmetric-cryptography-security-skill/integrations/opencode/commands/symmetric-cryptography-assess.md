---
description: Run the reproducible symmetric cryptography security assessment workflow
agent: symmetric-cryptography-security
---

Load `symmetric-cryptography-security-skill` and assess $ARGUMENTS.

Create the case in the active project, preserve raw logs and evidence, repeat each
claimed reproduction as required by the skill, and run `validate_manifest.py` before
presenting a final conclusion. Keep unavailable capabilities `BLOCKED`/`PENDING`.
