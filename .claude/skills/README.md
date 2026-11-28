# Agent skills index

Use this index to locate the skill relevant to a task or maintain its installation. It does not itself control discovery. Read a skill's current `SKILL.md` and the active client's catalogue rather than assuming a folder's old alias is still valid. The [documentation convention](../../docs/documentation.md) owns placement and writing rules.

## BlinkLearning workflows

These folders and their current frontmatter names match. Links open the maintained skill; invoke the name exposed by the active client.

| Skill | Use for |
| --- | --- |
| [blink-generate-service-docs](blink-generate-service-docs/SKILL.md) | Create, review or reorganize service documentation |
| [blink-sync-service-docs-to-confluence](blink-sync-service-docs-to-confluence/SKILL.md) | Review and publish the nontechnical service summary |
| [blink-ticket-to-openspec-change](blink-ticket-to-openspec-change/SKILL.md) | Draft, ticket, worktree/branch and proposal workflow, with an adversarial review of the proposal when the developer agrees |
| [blink-jira-ticket-manager](blink-jira-ticket-manager/SKILL.md) | Jira templates, fields, difficulty-based Story Points and issue operations |
| [blink-pre-pr-review](blink-pre-pr-review/SKILL.md) | Review a concrete service before a PR/merge through a fresh-context subagent, verified by the session |
| [blink-deployment-structure](blink-deployment-structure/SKILL.md) | Cloud Run build and deployment structure |
| [blink-bigquery-naming](blink-bigquery-naming/SKILL.md) | BigQuery naming conventions |
| [blinklab-embed-app](blinklab-embed-app/SKILL.md) | BlinkLab-hosted application integration |
| [blink-update-skills](blink-update-skills/SKILL.md) | Refresh, install or remove upstream skills |

## OpenSpec

Use the skill corresponding to the current phase; [shared OpenSpec guidance](../../docs/openspec-workflow.md) explains scope and delta/archive details.

- [openspec-propose](openspec-propose/SKILL.md), [openspec-apply-change](openspec-apply-change/SKILL.md), [openspec-verify-change](openspec-verify-change/SKILL.md), [openspec-archive-change](openspec-archive-change/SKILL.md).
- Other workflows: `openspec-explore`, `openspec-new-change`, `openspec-continue-change`, `openspec-ff-change`, `openspec-sync-specs`, `openspec-bulk-archive-change`, `openspec-onboard`.

## Google agents tooling

The installed Google ADK/agents-cli suite includes `google-agents-cli-workflow`, `google-agents-cli-scaffold`, `google-agents-cli-adk-code`, `google-agents-cli-deploy`, `google-agents-cli-eval`, `google-agents-cli-observability` and `google-agents-cli-publish`. Read the relevant `SKILL.md` for the API and workflow in use; old `adk-*` names in historical guidance are not a reliable catalogue of this installation.

## Engineering skill map

The [Addy Osmani engineering suite](https://github.com/addyosmani/agent-skills) is grouped by origin rather than renamed; `using-agent-skills` is its own phase router. Their generic descriptions rarely trigger on their own, so this map is the trigger. The main route is the OpenSpec task: when a `tasks.md` line names `(skill: <name>)`, read that skill when you reach the task. Outside OpenSpec, read a skill when the work shows its signal below, once per session, and apply only the parts that fit the task. Workspace instructions, service guides and `blink-*` skills take precedence where they conflict, for example on commit format, OpenSpec task state or publication approval.

| Signal in the task | Read |
| --- | --- |
| The request is underspecified, or you are filling in requirements yourself | `interview-me`; `idea-refine` for a still-vague idea |
| Writing a proposal, design or delta specs | `spec-driven-development` |
| Breaking accepted scope into `tasks.md` or another ordered plan | `planning-and-task-breakdown` |
| A claim or code depends on an external SDK or API (Gemini, ADK, Jira, Firebase, Blink platform) | `source-driven-development` |
| An irreversible, production-affecting or security-sensitive decision, or unfamiliar code | `doubt-driven-development` |
| A new or changed endpoint, cross-service contract, widget/`postMessage` protocol or stored data shape | `api-and-interface-design` |
| A bug report, failing test, production error or behaviour that contradicts expectations | `debugging-and-error-recovery`, then `test-driven-development` for the regression test |
| Changing behaviour that existing tests already cover | `test-driven-development` |
| A change with many tasks, or one that spans several services | `incremental-implementation` |
| JWTs, Firebase tokens, allowed origins, IAM, secrets, or any untrusted input | `security-and-hardening` |
| Structured logs, BigQuery telemetry, OpenTelemetry spans, alerts or dashboards | `observability-and-instrumentation` |
| Latency, model token cost, BigQuery scan size, N+1 calls or memory growth | `performance-optimization` |
| BlinkLab or other browser UI | `frontend-ui-engineering`; `browser-testing-with-devtools` to verify in a real browser (the [local bridge guide](../scripts/devtools-mcp/README.md) owns its setup) |
| Retiring a service, endpoint, field, prompt or model | `deprecation-and-migration` |
| Recording a decision or updating guides | `documentation-and-adrs`, with the [documentation convention](../../docs/documentation.md) owning placement |
| Working code that is harder to read than it needs to be | `code-simplification` |
| Reviewing a diff before a PR or merge | `code-review-and-quality`, inside `blink-pre-pr-review` for a service, whose reviewer follows the [adversarial review](../../docs/adversarial-review.md) protocol |
| A finished OpenSpec proposal, before presenting it | The [adversarial review](../../docs/adversarial-review.md) protocol, offered to the developer with a recommendation, as the [OpenSpec workflow](../../docs/openspec-workflow.md#scope-and-phases) says |
| `cloudbuild_*.yaml`, deployment scripts or other automation | `ci-cd-and-automation` |
| A production deploy, staged rollout or rollback plan | `shipping-and-launch` |
| Branching, conflicts or splitting work into commits | `git-workflow-and-versioning` |
| Agent instructions, `CLAUDE.md` files or session context | `context-engineering` |
## Other focused skills

`gemini-api-dev`, `gemini-live-api-dev`, `get-api-docs`, `mastering-typescript`, `frontend-design`, `vercel-react-best-practices`, `web-design-guidelines`, `skill-creator` and `find-skills` are installed for their respective API, language, frontend or skill-authoring tasks. Use their own metadata to decide relevance.

[security-audit](security-audit/SKILL.md) (from `cloudflare/security-audit-skill`) is a defensive, source-first vulnerability review with independently verified findings. Read it for a requested security audit, pen test or comprehensive security review, or to triage a reported vulnerability; `security-and-hardening` stays the map entry for ordinary changes that touch auth, IAM or untrusted input. It runs as guidance unless the user explicitly asks for a full audit, which writes its artifacts outside the repository.

[clarity](clarity/SKILL.md) (from `addyosmani/clarity`) drafts, rewrites, reviews or lints reader-facing prose: stakeholder reports, emails, Jira and Confluence text for other departments. Read it before writing or reviewing such a piece. Only `SKILL.md`, `LICENSE`, `references/` and `scripts/` are versioned; a reinstall also copies the project's website, evals and samples, which `cloud_functions/.gitignore` keeps out of commits.

## Discovery and service procedures

The [current Claude Code documentation](https://code.claude.com/docs/en/skills#load-skills-in-monorepos-and-subdirectories) describes ancestor project-skill loading and nested skills becoming available when files in their directory are read or edited. Some directory-switching features depend on newer client versions. The workspace's 2026-08-04 observation that a nested help-agent skill was unavailable was specific to that client/session; it does not establish that service-scoped skills never work.

Check the active CLI/editor version and its actual skill list before relying on automatic discovery. If a needed skill is not exposed, read its `SKILL.md` directly when the tool supports doing so and follow its procedure within the existing task authorization; this is an explicit-read fallback, not proof the native skill loader works. Record unresolved client behavior rather than inventing invocation aliases.

A service-specific procedure can live in its owning guide or a suitable service skill, linked from that service's `CLAUDE.md` with a task trigger. A shared reusable skill belongs here. Keep critical orientation in the service entrypoint, but do not inline an entire procedure merely to compensate for uncertain discovery. Plain links preserve on-demand reading; eager imports do not.

## Installation maintenance

Upstream installers can recreate original folder names after an update. Keep provider grouping in this index rather than renaming upstream folders solely for grouping, and review local adaptations before refreshing them. [blink-update-skills](blink-update-skills/SKILL.md) owns the refresh, install and removal procedure for skills tracked in `skills-lock.json`; do not run an installer as a side effect of reading this index.

Inspect each skill's actual metadata after an update and correct affected references. The old table listing BlinkLearning skills under unprefixed names was stale. Broken project-level symlinks into a nonexistent `.agents/skills/` were removed in July 2026; verify targets before restoring links or reinstall from the correct upstream source. A user-level skill that works on one machine is not automatically available to every teammate.
