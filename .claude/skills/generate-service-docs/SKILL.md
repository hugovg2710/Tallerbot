---
name: blink-generate-service-docs
description: Create, review or reorganize a service's technical documentation and agent reading routes. Use for a first documentation pass, a service documentation overhaul, or an update to an existing guide; reuse current guides and choose additions according to the service's content.
---

# Service documentation

Create accurate, maintainable documentation for the requested service, with enough orientation to locate task-specific detail. Use the [shared documentation convention](../../../docs/documentation.md) for document responsibilities, writing, comments, decisions and maintenance. Follow the root's artifact and conversation language rules.

## Resolve scope

Identify the target service from the user's request and current work. Service docs belong inside that service; do not create root guides for an ordinary service task. An explicitly authorized shared-convention change can work at monorepo scope. Ask only when the scope or a material decision cannot be inferred from existing authorization.

Distinguish a full service review from an update to one guide. A full review covers all maintained documentation, including READMEs, instructions, runbooks, guides outside `docs/` and code comments/docstrings. A narrow update investigates the relevant owner, behavior and dependencies. Runtime prompt files, fixtures and knowledge-base datasets are application inputs, not prose to rewrite incidentally.

## Investigate and choose owners

Read the applicable instructions, existing index and documents within scope. Trace the entrypoints, configuration, important execution/data contracts and representative checks needed to verify them. Record actual source paths and distinguish current behavior from stale descriptions, historical plans and provisional observations.

For a full review, map what to retain, rewrite, consolidate, move or retire. Include detail currently embedded in `CLAUDE.md` and unique guidance in `AGENTS.md`; verify before removing it. If the task includes a memory review, treat relevant project notes as leads and promote only verified team knowledge. Keep personal preferences and temporary personal context private.

Reuse a guide that already owns the topic. Choose new guides only for substantive content with a useful reading boundary. The docs index is required; an architecture guide, code tour or runbook is warranted by the service rather than by a fixed three-file template. Proceed with guides needed by the authorized task; surface a material scope expansion before doing it.

## Write and connect

Rewrite or redistribute the existing material as needed to match current code and the shared convention. Give each technical explanation one owner and preserve reasons/invariants that prevent known mistakes. Keep established filenames when useful; avoid parallel configuration or contract catalogues.

Keep the guide set small enough to maintain. Prefer an existing section and source links over a new file or copied volatile values. Before finishing, reconcile every affected existing guide with the final behavior and remove superseded rollout claims; updating only CLAUDE.md or the newest guide leaves the review incomplete.

Apply the same ownership review to comments and docstrings. Correct stale behavior claims, remove obvious restatements and relocate extended history or procedures into existing guides. Keep non-obvious contracts, failure modes and causal reasons beside the code, with a short route to detail when useful. Do not shorten by quota or alter runtime prompt strings. Preserve executable behavior and check consumers of docstrings such as CLI help when modifying them.

After the semantic review, translate the retained service technical documentation, instructions and code comments/docstrings into English. First decide what to keep, correct, shorten, remove or relocate; then check language in a separate pass. Do not retain unnecessary commentary merely to translate it. Preserve language-dependent application content, including prompts, user-facing copy, protocol/schema identifiers and fixture data. Historical evidence and quoted application text keep their original language; nontechnical Confluence summaries follow their separate Spanish convention. Treat docstrings consumed by OpenAPI/schema generation or help as documentation interfaces and verify their intended changes.

Maintain `docs/README.md` as the complete guide index, including guides kept outside that folder, with a task trigger and owned subject for each entry. Keep any service README's useful quick start and link it to that index. Keep derivative business summaries distinct from technical authority and preserve their metadata.

Finish the service's `CLAUDE.md` with a brief execution overview, real commands, essential constraints and selected direct reading triggers. Add or reduce its `AGENTS.md` to the pointer only after preserving unique valid knowledge. Use ordinary links for conditional reading; do not replace large instructions with eager imports of equally large guides.

## Verify the result

Check the relevant code-backed claims, file paths, anchors, complete index and maintained incoming references. Preserve and adapt existing consistency checks when their document owner moves; do not create tests that merely match prose. Exercise representative task routes, including a fresh session with no private project knowledge when reviewing startup guidance.

Report which documentation was reviewed, meaningful moves or corrections, validation performed and remaining uncertainty. Completion means useful coverage and working routes for the authorized scope, not the presence of three particular filenames. Do not publish to Confluence or create a ticket merely because documentation was updated.
