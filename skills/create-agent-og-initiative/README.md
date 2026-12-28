# create-agent-og-initiative

Creates an Initiative in the RHAISTRAT project for the RHAI Agent
Observability & Governance board: sets the team custom field
(`6fe39bd9-ae43-44eb-80ee-56964a734457`) and the `tier-2` label so the item
appears in the board's quick-filter list. Delegates to the
[create-jira-issue](../create-jira-issue/README.md) skill.

## Contents

- [SKILL.md](SKILL.md) — entrypoint with instructions for Claude
- [README.md](README.md) — this file

## Prerequisites

- [striatum](https://github.com/hbelmiro/striatum) (to install the skill)
- The [create-jira-issue](../create-jira-issue/README.md) skill installed,
  as this skill invokes it with fixed presets
- [`acli`](https://developer.atlassian.com/cloud/acli/guides/install-acli/)
  installed and authenticated with an
  [API token](https://id.atlassian.com/manage-profile/security/api-tokens)
- Python 3.x (stdlib only, no pip/uv needed)

## Install

```
striatum install --target claude|cursor|codex quay.io/hbelmiro/create-agent-og-initiative:<version>
```
