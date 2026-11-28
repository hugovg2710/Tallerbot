---
name: blink-pre-pr-review
description: Review a concrete service in this cloud_functions workspace before opening or merging a PR. Use whenever the user asks to review code, audit a service, inspect a diff, or check whether a specific service is ready for PR. This skill is specifically for service-scoped reviews in a multi-service repository where most folders are decoupled, so use it to avoid inventing cross-service impact and to produce findings-first review output. Use for local pre-merge review; for reviewing an already-open GitHub PR, use /code-review instead.
---

# Service Pre-PR Review

## Purpose

Run a strict pre-PR review for one concrete service inside `cloud_functions/`.

This skill exists because this repository contains many independent services. The review must stay scoped to the target service and its real dependencies. Do not assume that sibling folders are related unless imports, shared packages, configs, or documented contracts prove it.

## Language

Always write findings and output in English.

## When to Use

Use this skill when the user asks for any of the following on a specific service:

- Review the code before creating or merging a PR
- Audit a diff, branch, or set of changed files
- Look for bugs, regressions, bad practices, or code smells
- Check missing docstrings, poor comments, dead code, or maintainability issues
- Evaluate whether the service is ready to merge

If the request is a general code review not tied to one service, this skill can still be used, but first identify the active service from the changed files or user context.

## Review Boundaries

1. Determine the target service first.
2. Gather service context from (in this order):
   - Repository-level `CLAUDE.md` and `AGENTS.md` at `cloud_functions/`
   - Service-local `CLAUDE.md` and `AGENTS.md` inside `<service-dir>/`
   - Any documentation files inside `<service-dir>/docs/` (architecture, design, API contracts, ADRs)
3. Limit review scope to:
   - Changed files in that service
   - Tests for that service
   - Shared code actually imported or referenced by the change
   - Workspace-level files the branch changes (`.claude/`, `docs/`, root instructions), reviewed as their own area
4. Do not infer impact on other services without hard evidence.

If the target service cannot be determined safely, ask the user to confirm it before reviewing.

## Review Priorities

Review for real defects and meaningful risks, not style trivia.

### 1. Correctness

- Logic bugs
- Broken edge cases
- Invalid assumptions
- Error handling gaps
- Regressions against the stated behavior

### 2. Maintainability

- Overly long or multi-purpose functions
- Confusing naming
- Unnecessary abstractions
- Duplicated logic
- Dead or orphaned code
- Tight coupling that makes future changes risky

### 3. Documentation and Comments

For Python code in this workspace:

- Flag missing module, class, or function docstrings when they should exist
- Flag docstrings that are materially misleading or outdated
- Check that docstrings follow Google style where applicable
- Flag complex logic that lacks concise English comments
- Do not ask for comments on obvious code

### 4. Performance

- Repeated work inside loops
- Unbounded scans or queries
- Avoidable I/O or network chatter
- Wasteful serialization or object creation
- Missing batching, caching, pagination, or short-circuiting where clearly needed

### 5. Security and Robustness

- Missing validation at boundaries
- Unsafe handling of external input
- Secrets or sensitive data in code or logs
- Risky auth or permission assumptions
- Fragile retry, timeout, or fallback behavior
- Environment variables accessed via `os.environ` without defaults at system boundaries
- Secrets hardcoded or logged (API keys, tokens, PROJECT_ID leaking into logs)
- Missing timeout or deadline configuration on GCP client calls
- `Dockerfile` or `cloudbuild.yaml` affected by the change without explicit review

### 6. Dependencies

- If `requirements.txt` changed: check for unpinned versions or packages with known vulnerabilities
- New dependencies that duplicate existing ones or pull in heavy transitive packages unnecessarily

### 7. Tests and Verification

- Missing regression tests for bug fixes
- Missing coverage for critical paths or edge cases
- Tests that assert implementation details instead of behavior
- Verification gaps that make the PR risky

## Review Workflow

The session orchestrates and verifies; a fresh-context subagent does the review, following the [adversarial review](../../../docs/adversarial-review.md) protocol. The session wrote or has been reading the work, so its own review shares the author's blind spots.

1. Identify the service under review, the checkout or worktree that holds the work (absolute path) and the base, as the guide's Input section says. When the branch changes several services, list them: each changed service and the workspace-level work is an area, split as the guide's Splitting section says, and the report names any changed service left out.
2. Collect the pre-PR input the guide lists, scoped to the service, and the workspace-level work. If all of it is empty, say there is nothing to review and stop.
3. Record the guide's read-only baseline, then start the reviewer as the guide describes. For a service area, paste into the brief the service name, items 3 (without its workspace-level bullet) and 4 of this skill's Review Boundaries and its Review Priorities; the workspace-level area gets the guide's areas for instructions and docs instead. Never paste this workflow or the Output Format. Give the reviewer the contract the guide lists, and these steps to do itself in the reviewed checkout, reading skills from that checkout's `cloud_functions/.claude/skills/`:
   - Read `cloud_functions/CLAUDE.md`, `<service-dir>/CLAUDE.md` and the `AGENTS.md` files if present, `<service-dir>/docs/README.md` and the guides there that the diff touches or depends on.
   - Read `code-review-and-quality` for the review axes. If the diff handles auth, tokens, origins, secrets or untrusted input, also read `security-and-hardening`; if it adds hot-path calls, queries or model usage, read `performance-optimization`; for other signals, use the [engineering skill map](../README.md#engineering-skill-map). This skill's scope boundaries and the brief's output shape take precedence over theirs: no verdict or approval.
   - Review tests first, then the implementation, against the contract, without running them.
4. Compare with the baseline, as the guide says. Run the service's documented checks yourself (tests, lint, build) and report their result; a check you did not run is a verification gap.
5. Verify each finding by reading the code it points to, and classify it as the guide's reconciliation does. Report a finding only once verified, with how it was verified; a valid trade-off goes under non-blocking improvements with its trade-off. A finding that cannot be reproduced goes under open questions with the reason; noise goes in the review record with the reason it does not apply.
6. Findings the session adds itself are allowed and labelled as the session's; no independent reviewer has checked them.
7. Separate blocking findings from non-blocking improvements and call out assumptions and open questions.

This skill reports; it does not fix the code unless the user asked. When the user asks for the fixes, the guide's rounds rule decides whether a second round is called for, and the session asks the user before running it.

If the client cannot start a subagent, including when this skill itself runs inside one, tell the user or the calling session; when they accept, or cannot be asked, do the three reviewer steps of step 3 yourself and label the whole output as a review by the session that ran the skill, without independent verification. Only the caller knows whether that session wrote the work, so the label does not claim independence; the skill still answers whether the PR is ready.

## Output Format

Always present findings first. Keep the output direct and decision-oriented.

Use this structure:

```text
Findings

[CRITICAL|HIGH|MEDIUM|LOW] path/to/file.py:line-or-symbol
Problem: ...
Impact: ...
Recommendation: ...

Open questions
- ...

Non-blocking improvements
- ...

Summary
- ...
```

Rules:

- End each finding's Recommendation with who found it (reviewer or session) and how it was verified
- End the Summary with the review record, one bullet per item of the guide's Report section that the findings above do not already show, or, without a reviewer, a review by the session and why
- Order findings by severity
- Prefer concrete file and symbol references
- Report only real or highly probable issues
- If no findings are found, say so explicitly
- Keep the summary short apart from the review record
- Do not pad with praise or generic review language

## Service-Specific Reminders For This Repository

- Many folders in `cloud_functions/` are decoupled
- Do not assume a repo-wide architectural rule if the service has its own local pattern
- Prefer reviewing the service in isolation unless a shared dependency is genuinely part of the change
- Before suggesting broad refactors, check whether the issue matters within this service boundary

## Anti-Patterns

Do not:

- Invent cross-service regressions without evidence
- Raise low-value style nits as blockers
- Ask for comments everywhere
- Approve code just because tests pass
- Treat generated or legacy code the same as actively maintained hand-written core logic without noting the distinction

## Done Criteria

The review is complete when:

- Blocking findings are clearly listed
- Non-blocking improvements are separated
- Missing tests or verification gaps are called out
- The output makes it obvious whether the PR is ready or not
- The output names the reviewer's model, or labels itself a review by the session that ran the skill and says why the reviewer did not run
- Every reported finding says how it was verified, and every discarded one says why
