---
name: no-resolve-threads
description: >-
  Never resolve GitHub review threads when replying to them. Only
  resolve a thread when the user explicitly asks.
metadata:
  type: feedback
---

When replying to a GitHub pull request review thread, never resolve
the thread. Only resolve a thread when the user explicitly asks for
it.

**Why:** The user owns the thread lifecycle. Resolving a thread can
hide feedback that is still open or under discussion.

**How to apply:** Reply inside the thread using the thread-reply
mechanism available to you (for example the GraphQL mutation
`addPullRequestReviewThreadReply` via `gh api graphql`), and leave
the thread unresolved. If resolving seems appropriate, ask the user
first and wait for explicit approval.
