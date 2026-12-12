---
name: project-coordination
description: Coordinates DocuPilot development by reading the roadmap, planning one phase at a time, defining acceptance criteria, and avoiding scope creep. Use when starting a phase, clarifying scope, or reviewing the architecture. Do not use for implementing a specific backend, document, or frontend component alone.
---

# Project Coordination Skill

## Procedure

1. Read `AGENTS.md`, `docs/PRODUCT_REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, and `docs/DEVELOPMENT_PHASES.md`.
2. Inspect `git status`, current branch, recent commits, and the existing code before proposing or making changes.
3. Work sequentially through the current phase's acceptance criteria before advancing to the next phase.
4. Choose simple, reversible implementations aligned with the stateless server + IndexedDB browser architecture and Render Free constraints.
5. After implementation, run the checks required by the phase and report exact outcomes.
6. Update `docs/DEVELOPMENT_PHASES.md` when a phase completes, including its verified commit SHA.

## Guardrails

- Do not skip tests or claim an unverified feature is complete.
- Do not use force-push or destructive Git commands; follow `git-phase-workflow` for authorized phase commits and pushes.
- Do not add paid services, credit-card-required infrastructure, or unnecessary microservices.
