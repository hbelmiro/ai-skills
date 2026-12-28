# AI Agents Directory

This file tracks AI agents and skills within the monorepo.

## Maintenance Rule

- Keep this file up to date whenever a skill, prompt, or memory is added,
  removed, renamed, moved, or when any `skills/*/artifact.json`,
  `prompts/*/artifact.json`, or `memories/*/artifact.json` dependency
  metadata changes.

## Agent Registry

- `review-policy` (Code Review, Active) in `prompts/review-policy/`
  Shared evidence-based independent-review policy.
- `review-operations` (Code Review, Active) in `prompts/review-operations/`
  Shared read-only Git and no-remote-mutation rules.
- `go-code-review` (Code Review, Active) in `prompts/go-code-review/`
  Go code review workflow for correctness, reliability, security, and tests.
- `python-code-review` (Code Review, Active) in
  `prompts/python-code-review/`
  Python code review workflow for correctness, security, type safety,
  and tests.
- `kubeflow-pipelines-code-review` (Code Review, Active) in
  `prompts/kubeflow-pipelines-code-review/`
  KFP review workflow layered on Go and Python baseline checks plus
  control-plane rules.
- `rhoai-code-review` (Code Review, Active) in
  `prompts/rhoai-code-review/`
  RHOAI-specific ruleset; fork-portability checks for repos mirrored
  from `opendatahub-io/*` into `red-hat-data-services/*`; applied
  conditionally via `generic-review` routing.
- `plan` (Development, Active) in `prompts/plan/`
  Implementation planning prompt: outline steps before acting and get
  explicit user approval before proceeding.
- `diff-acquisition` (Code Review, Active) in `prompts/diff-acquisition/`
  Reusable diff-acquisition instructions for git-based reviews; ensures
  read-only git usage and complete diff coverage.
- `fan-out-review` (Code Review, Active) in `prompts/fan-out-review/`
  Reusable fan-out instructions for reviews: fresh-eyes subagent reviewer
  count scaled to diff size, split by chunk and review type, plus an
  adversarial verification pass.
- `generic-review` (Code Review, Active) in `skills/generic-review/`
  Full-diff review without a PR URL, with shared requirements, routing,
  output template, and review-of-review validation.
- `pr-review` (Code Review, Active) in `skills/pr-review/`
  PR URL review with gh context and comment validation, then delegation
  to generic review.
- `tdd` (Development, Active) in `skills/tdd/`
  Test-first workflow with scenario gates, overlap checks, and final
  review/fix loop.
- `fix-pr-comments` (Development, Active) in
  `skills/fix-pr-comments/`
  Implement PR review feedback from a PR URL (including bot nitpicks),
  using TDD where applicable, then a fresh `generic-review` fix loop before
  the closing per-comment summary; does not commit or push.
- `review-and-fix` (Development, Active) in `skills/review-and-fix/`
  Review-and-fix loop: run `generic-review` with fresh eyes, fix issues
  using TDD where applicable, repeat until clean; does not commit or push.
- `pr-review-to-file` (Code Review, Active) in
  `skills/pr-review-to-file/`
  Run `pr-review` for a PR URL and save the review output to
  `<project>/.hbelmiro/reviews/`; does not commit or push.
- `create-jira-issue` (Automation, Active) in
  `skills/create-jira-issue/`
  Creates Jira issues (default project RHAI) with required team, and
  optional component, priority, labels, and type; invokes bundled Python
  CLI script.
- `create-agent-og-initiative` (Automation, Active) in
  `skills/create-agent-og-initiative/`
  Creates an Initiative in the RHAISTRAT project for the RHAI Agent
  Observability & Governance board (team custom field plus `tier-2`
  label); invokes the `create-jira-issue` skill with fixed presets.
- `ask-dont-assume` (Feedback, Active) in `memories/ask-dont-assume/`
  Memory artifact encouraging the agent to ask the user for clarification
  instead of making assumptions when facing ambiguity.
- `no-coauthored-by` (Feedback, Active) in `memories/no-coauthored-by/`
  Memory artifact forbidding AI attribution (Co-Authored-By trailers,
  "Generated with" lines) in commit messages and pull requests.
- `ask-before-commit-push` (Feedback, Active) in
  `memories/ask-before-commit-push/`
  Memory artifact requiring the agent to ask the user before committing,
  pushing, or opening a pull request.
- `no-resolve-threads` (Feedback, Active) in
  `memories/no-resolve-threads/`
  Memory artifact forbidding resolving GitHub review threads when
  replying; only resolve a thread when the user explicitly asks.

## Skill Dependency Graph (`artifact.json`)

Dependency source: `skills/*/artifact.json`, `prompts/*/artifact.json`,
`workflows/*/artifact.json`, and `memories/*/artifact.json`
(`dependencies` field).

- `review-policy` (base; no dependencies)
- `review-operations` (base; no dependencies)
- `review-shared` (base; depends on review-policy)
- `diff-acquisition` (base; no dependencies)
- `plan` (base; no dependencies)
- `fan-out-review` -> `review-policy`, `review-operations`
- `go-code-review` -> `review-shared`
- `python-code-review` -> `review-shared`
- `kubeflow-pipelines-code-review` ->
  `go-code-review`, `python-code-review`
- `rhoai-code-review` -> `review-shared`
- `generic-review` ->
  `diff-acquisition`, `review-shared`, `fan-out-review`,
  `rhoai-code-review`,
  `kubeflow-pipelines-code-review`,
  `go-code-review`, `python-code-review`
- `pr-review` -> `generic-review`
- `tdd` -> `generic-review`, `plan`
- `fix-pr-comments` -> `tdd`, `pr-review`, `plan`
- `review-and-fix` -> `tdd`, `generic-review`, `plan`
- `pr-review-to-file` -> `pr-review`
- `create-jira-issue` (standalone; no dependencies)
- `create-agent-og-initiative` -> `create-jira-issue`
- `ask-dont-assume` (standalone; no dependencies)
- `no-coauthored-by` (standalone; no dependencies)
- `ask-before-commit-push` (standalone; no dependencies)
- `no-resolve-threads` (standalone; no dependencies)

### Dependency Layers

- **Layer 0 (foundation):** `review-policy`, `review-operations`,
  `review-shared`, `diff-acquisition`, `plan`, `fan-out-review`
- **Layer 1 (language):** `go-code-review`, `python-code-review`
- **Layer 2 (domain orchestration):**
  `kubeflow-pipelines-code-review`,
  `rhoai-code-review`, `generic-review`
- **Layer 3 (entry workflows):** `pr-review`, `tdd`
- **Layer 4 (fix workflows):** `fix-pr-comments`, `review-and-fix`,
  `pr-review-to-file`
- **Layer 5 (automation entry points):** `create-jira-issue`,
  `create-agent-og-initiative` (the edge between them is same-layer:
  `create-agent-og-initiative` invokes the `create-jira-issue` skill
  but they are independent entry points)
- **Standalone (memory):** `ask-dont-assume`, `no-coauthored-by`,
  `ask-before-commit-push`, `no-resolve-threads`

### Deduplication Guidance

- Keep global review rules and output conventions in `review-shared`.
- Keep independent-review rules in `review-policy` and operational constraints
  in `review-operations`.
- Keep language-specific checks in
  `go-code-review` and `python-code-review`.
- Keep RHOAI-specific checks in `rhoai-code-review`.
- Keep diff-acquisition steps in `diff-acquisition`.
- Keep fan-out sizing, splitting, and verification steps in
  `fan-out-review`.
- Keep routing/orchestration logic in `generic-review`.
- Keep implementation planning and approval gate in `plan`.
- Keep PR-context collection in `pr-review` and TDD phase flow in `tdd`.
- In downstream skills, reference dependency skills
  instead of duplicating shared instructions.

### Single Source of Truth Rules

- This is a **strict policy**. PRs must fix violations before merge.
- `diff-acquisition` owns:
  diff acquisition instructions for git-based reviews (read-only git, scope
  agreement, complete diff); other artifacts reference it instead of
  inlining these steps.
- `fan-out-review` owns:
  reviewer sizing, chunk and review-type splitting, subagent spawn rules,
  and the adversarial verification pass; the invoking skill keeps ownership
  of diff acquisition, routing, and output formatting; other artifacts
  reference it instead of inlining fan-out steps.
- `review-shared` owns:
  independent reviewer mode, output template, and review-the-review
  criteria.
- `generic-review` owns:
  full-diff local-review flow, routing rules, and shared risk/test checks.
- `go-code-review` and `python-code-review` own:
  language-specific checks only.
- `kubeflow-pipelines-code-review` owns:
  KFP-specific checks only; rely on Go/Python skills for language baseline.
- `rhoai-code-review` owns:
  RHOAI-specific rules only (currently fork-portability checks for repos
  with an RHDS mirror); rely on `review-shared` for general requirements
  and output template; `generic-review` routes to it conditionally.
- `pr-review` owns:
  PR metadata/thread collection only; rely on `generic-review` for findings.
- `plan` owns:
  the implementation planning workflow and user-approval gate; other artifacts
  reference it instead of inlining planning steps.
- `tdd` owns:
  phase sequencing only; rely on `generic-review` for final review behavior
  and `plan` for the pre-Phase-A planning gate.
- `fix-pr-comments` owns:
  triage and implement review feedback for a PR URL; rely on `pr-review`
  for thread collection, `plan` for the user-approved implementation plan
  after triage, and `tdd` for test-first work when it applies; require a
  fresh-eyes `generic-review` fix loop on the current git diff before
  presenting the PR-comment summary; **never** commit or push (user owns
  git history and remotes).
- `review-and-fix` owns:
  the standalone review-fix loop on the current change set; rely on
  `generic-review` for the full-diff review workflow, `plan` for the
  user-approved fix plan before implementing, and `tdd` for test-first
  fixes when behavior or coverage is in play; **never** commit or push
  (user owns git history and remotes).
- `pr-review-to-file` owns:
  the PR-review-to-file workflow; rely on `pr-review` for full PR review
  (gh context, comment validation, generic-review pipeline); save the
  review to `<project>/.hbelmiro/reviews/`; **never** commit or push (user
  owns git history and remotes).
- `create-jira-issue` owns:
  the Jira issue-creation CLI behavior (acli create, team/component/
  priority/label updates via REST, auth and keychain handling); other
  artifacts reference its script instead of duplicating Jira API steps.
- `create-agent-og-initiative` owns:
  the RHAISTRAT Initiative presets for the RHAI Agent Observability &
  Governance board (project, type, team id, `tier-2` label) and the
  RHAISTRAT-4482-style description section structure; rely on
  `create-jira-issue` for the issue-creation workflow and error handling.
- `ask-dont-assume` owns:
  the "ask, don't assume" feedback guidance; loaded via Claude's memory
  system independently of skill dependencies.
- `no-coauthored-by` owns:
  the no-AI-attribution feedback guidance (no Co-Authored-By trailers or
  "Generated with" lines in commits and PRs); loaded via Claude's memory
  system independently of skill dependencies.
- `ask-before-commit-push` owns:
  the ask-before-git-mutation feedback guidance; loaded via Claude's memory
  system independently of skill dependencies.
- `no-resolve-threads` owns:
  the never-resolve-review-threads feedback guidance (do not resolve
  GitHub review threads when replying; only resolve when the user
  explicitly asks); loaded via Claude's memory system independently of
  skill dependencies.
- If a rule already exists in an upstream dependency,
  link/reference it instead of repeating the same prose.

## Adding New Agents

1. Create a new directory under `skills/` (for kind: Skill), `prompts/` (for kind: Prompt), `workflows/` (for kind: Workflow), or `memories/` (for kind: Memory)
2. Follow the structure outlined in the [root README](README.md#skill-structure)
3. Add your agent to the registry section above
4. Include a clear description and usage instructions

## Code Quality Rules

- **Never suppress `ty` diagnostics.** Do not use `# ty: ignore[...]` or
  `# type: ignore[...]` comments to silence type-checking errors. Fix the
  underlying type issue instead (e.g. use explicit narrowing helpers like
  `_as_json_object` to convert untyped data to properly-typed structures).
- **Use markdown links for cross-file references.** In skill and prompt
  `.md` files, always use markdown link syntax
  `` [`path`](path) `` for references to other files — never bare backtick
  paths (`` `path` ``). The `lint-links` CI job (lychee) validates that all
  links resolve; bare backtick paths are invisible to it.

## Agent Guidelines

- **Self-contained**: Each agent should be modular and portable, and may
  depend on upstream shared skills without duplicating their instructions
- **Documented**: Include clear README with usage instructions
- **Configurable**: Use config files for customizable parameters
- **Testable**: Include tests where applicable
- **Categorized**: Assign to appropriate category for discoverability

## Integration Patterns

- Use `shared/utils/` for common functionality
- Follow consistent naming conventions
- Implement standard interfaces where possible
- Document API endpoints and data formats
