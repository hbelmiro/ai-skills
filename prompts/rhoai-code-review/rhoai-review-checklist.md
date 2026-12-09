# RHOAI Review Checklist

RHOAI-specific checks. Layered on the shared review requirements — never duplicates them.

## Fork portability (repos with an RHDS mirror)

Mandatory for repos mirrored from `opendatahub-io/*` into `red-hat-data-services/*` (RHDS). Goal: every change stays fork-neutral — runs and syncs from `opendatahub-io/*` into `red-hat-data-services/*` without per-sync edits.

Report findings in two classes, hard breaks first:

- **Hard break**: the gate or workflow cannot run in the fork at all (e.g. asserted URL/branch never matches in RHDS).
- **Sync friction**: the fork works but every upstream→RHDS sync needs a manual edit of a literal.

Checks:

- **Upstream URL literals**: flag hardcoded `opendatahub-io/...` org/repo URLs asserted against repo config (`.tekton` CEL expressions, annotations). Derive the repo from the artifact under test or `GITHUB_REPOSITORY` instead.
- **Branch filters**: flag `on:` branch filters pinned to `main` where the fork uses `rhoai-*`/`release-*` branches. Note: GitHub context expressions are not allowed in `on:` filters — use patterns or repo data.
- **Registry literals**: flag registry/org literals. Validate digest/URL form only; keep the trusted registry prefix in a repo variable.
- **Pinned digests/tags**: flag image digests or tags that differ per fork. Resolve from repo-local data (params.env, component_metadata).
- **Per-fork values**: flag brand strings, namespaces, display titles, module paths, and Konflux tenant refs inlined in logic. Read from repo data or isolate as named per-fork constants.
- **Docs**: flag documentation stating fork-specific values (branches, registries, namespaces) as universal.
