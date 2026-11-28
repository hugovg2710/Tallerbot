---
name: blink-update-skills
description: Refresh this workspace's installed agent skills from their upstream sources, or install a new upstream skill, with the `skills` CLI (`npx skills`) and `skills-lock.json`. Use whenever the user asks to update, refresh, upgrade or sync skills, check skills for updates, install or add a skill from GitHub (for example `owner/repo/skills/<name>` or `owner/repo@skill`), or remove an installed upstream skill — including phrasings like "actualiza las skills", "instala la skill X", "¿hay versiones nuevas de las skills?".
---

# Update workspace skills

Upstream skills live as plain copied folders in `.claude/skills/<name>/` and are tracked in `skills-lock.json` at the `cloud_functions/` root. BlinkLearning skills (`blink-*`, `blinklab-*`) are local, are not in the lock, and are never touched by this procedure. Run every command from the `cloud_functions/` directory of the checkout or worktree the user named.

## Environment (Windows workstation)

Avast intercepts HTTPS, so git clones and Node fetches fail. Without these variables the CLI only prints a vague `Failed to update N skill(s)`; set both in the same PowerShell call as each command:

```powershell
$env:GIT_SSL_CAINFO="$HOME\.claude\win-ca-bundle.pem"; $env:NODE_EXTRA_CA_CERTS="$HOME\.claude\win-ca-bundle.pem"
```

`git ls-remote https://github.com/<owner>/<repo> HEAD` is the quickest connectivity check. If it fails with a certificate error even with the bundle, re-export the bundle (see the [development environment troubleshooting](../../../docs/development-environment.md#tls-trust-on-managed-windows)). Every command ends with `Assertion failed: !(handle->flags & UV_HANDLE_CLOSING) ... async.c`, exit code 9; that is a libuv shutdown crash after the work is done, not a failure. Read the printed result instead.

## Procedure

1. **Baseline.** Run `git status --short -- .claude/skills skills-lock.json`. Report pre-existing uncommitted skill edits before running anything, because the update overwrites them.
2. **Update tracked skills.** Run `npx -y skills check`. Its behaviour depends on the CLI version (`npx -y skills --version`):
   - In 1.7.x `check` *applies* updates for every lock entry that has a `skillPath`; treat it as the update command. `npx -y skills update` is equivalent.
   - From 1.8.1 (checked 2026-11-11) `check` only lists the skills that have an update. Install them with the step-3 command, grouped by the `source` in `skills-lock.json`; that writes real copies and avoids the junctions of step 6. The first 1.8 command also rewrites the lock to version 2 with empty `computedHash` values, so `check` reports every skill as having "local changes" until it is reinstalled. Compare with `git status` before treating that as real local edits.
3. **Refresh legacy entries by name.** `check` lists entries "installed before skillPath tracking" with a whole-repo `npx skills add <repo> -y` hint. Do not run that hint: it installs every skill in the repo. Refresh each named skill instead, grouped per repo:

   ```powershell
   npx -y skills add <owner>/<repo> -a claude-code --copy -y -s <skill-a> <skill-b>
   ```

   Reinstalling records the `skillPath`, so later runs of step 2 cover it.
4. **Install a new skill.** List the repo first with `npx -y skills add <owner>/<repo> -l` to confirm the exact name, then install it with the step-3 command. A path such as `gemini-skills/skills/gemini-live-api-dev` means repo `google-gemini/gemini-skills`, skill `gemini-live-api-dev`; confirm the owner when the user gives only part of it.
5. **Remove a skill.** Run `npx -y skills remove <name> ... -a claude-code -y`. It also clears lock entries whose folder no longer exists.
6. **Convert links, then clean up.** `check`/`update` have no `--copy` option: they write the skill into `.agents/skills/` and turn `.claude/skills/<name>` into a Windows *junction* pointing there. Find them with `Get-ChildItem .claude/skills -Directory -Force | Where-Object { $_.Attributes -match 'ReparsePoint' }` (do not rely on `LinkType` alone), then reinstall those names with the step-3 command so they become real copies. Only when that query returns nothing may `.agents/` be deleted (ask the user, or delete it if permitted); it must never be committed. Comparing files under `.agents` with `.claude/skills` proves nothing while a junction exists, because both paths read the same file. On 2026-10-14 deleting `.agents` first left 21 dangling skill folders.
7. **Verify.** Re-run `npx -y skills check` and expect `All project skills are up to date`. Review `git diff --stat -- .claude/skills skills-lock.json`. Call out large rewrites, new `references/` folders and any skill whose git history shows local edits beyond install commits, because the update replaced them. Update the [skills index](../README.md) for added, removed or renamed skills.
8. **Stop before committing.** Leave the changes uncommitted unless the user asks for a commit.

## Flags that matter

- `-a claude-code` installs only into `.claude/skills`; without it the CLI targets every detected agent.
- `--copy` writes real folders. The default symlinks into `.agents/skills/`, which left broken project links in July 2026.
- `-s <names>` limits the install to named skills; `-y` skips prompts (the CLI already runs non-interactively under an agent).

## Out of scope and do-not-reinstall

- **`google/adk-docs` (`adk-*`).** These are obsolete, replaced by the `google-agents-cli-*` suite. Never re-add them; remove any `adk-*` lock entry that reappears.
- **`google-agents-cli-*`.** These come from `uvx google-agents-cli setup` (pinned version in each `SKILL.md`), not from the lock. That CLI crashes on Windows with an OpenSSL error and runs in WSL; refresh it only when asked.
- **`openspec-*`.** These are generated by the OpenSpec CLI (`metadata.generatedBy`) and regenerated by `openspec update` together with the OpenSpec version bump, not by this CLI.
