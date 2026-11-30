---
name: track-review
description: The re-underwrite of a position (built in stages; Task 23 completes this file).
---

# /track-review

```bash
SK="<this skill's base directory>/scripts"
SKILL="<this skill's base directory>"
MANUAL="$(cd "<this skill's base directory>" && pwd -P)/../../manual"   # resolves a symlinked install
```
The thesis reviewer's assignment (`references/assignment.md`) is filled with `{MANUAL}` = `$MANUAL`.
