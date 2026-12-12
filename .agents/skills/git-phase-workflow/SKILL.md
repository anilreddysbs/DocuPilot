---
name: git-phase-workflow
description: Guides DocuPilot's phase-based Git workflow, clean diffs, Conventional Commits, and GitHub push execution. Use when preparing, verifying, committing, or pushing a completed phase. Do not use for destructive resets or force-pushing.
---

# Git Phase Workflow Skill

## Before changes

- Run `git status --short --branch` and verify the repository is on `main` (or the active phase branch).
- Never discard uncommitted user work.

## Phase verification, commit, and push

When the repository owner has authorized autonomous phase execution:

1. Review all changed and untracked files (`git status`).
2. Confirm no `.env`, API keys, secrets, uploaded user documents, databases, or build artifacts are staged (`git diff --cached --check`).
3. Ensure the phase's automated tests, linter, and build checks pass.
4. Stage intended files (`git add -A` only after verifying `.gitignore` excludes all ignored paths, or stage paths explicitly).
5. Inspect `git diff --cached --stat`.
6. Create one meaningful Conventional Commit (`chore:`, `feat:`, `fix:`, `test:`, `docs:`).
7. Push safely to `origin main` (`git push origin main`) without `--force`.
8. Verify the remote commit SHA (`git rev-parse HEAD` and `git ls-remote origin refs/heads/main`) and record it in `docs/DEVELOPMENT_PHASES.md`.

## Guardrails

- Never use `git push --force`, `git reset --hard`, or history-rewriting commands.
- Never commit failing or untested code.
- If a push fails due to authentication or remote changes, preserve the verified local commit, inspect the error, and report the exact blocker.
