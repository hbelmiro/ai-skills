---
name: rhoai-code-review
description: RHOAI-specific review ruleset — fork-portability checks for repos mirrored from opendatahub-io into red-hat-data-services, plus future RHOAI domain rules.
---
# RHOAI Code Review

## Scope

RHOAI-specific rules layered on the shared review requirements. Each section carries its own applicability gate — currently the fork-portability section requires an RHDS mirror.

Mirror detection signals — any fires means the fork-portability section applies:
- Git remote or `GITHUB_REPOSITORY` under the `opendatahub-io` or `red-hat-data-services` org.
- `.tekton/` PipelineRuns with RHDS/Konflux annotations.
- Repo config (params.env, component_metadata, sync annotations) naming an RHDS mirror.

Apply [`../review-policy/PROMPT.md`](../review-policy/PROMPT.md).

## Review Workflow

1. Read [`../review-shared/general-review-requirements.md`](../review-shared/general-review-requirements.md) and apply all requirements.
2. Apply RHOAI checks from [`rhoai-review-checklist.md`](rhoai-review-checklist.md). Run the fork-portability section only when an RHDS mirror exists.
3. Present results using [`../review-shared/output-template.md`](../review-shared/output-template.md). Report fork-portability hard breaks before sync-friction findings.
