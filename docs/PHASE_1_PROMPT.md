# Phase 1 Prompt — Runnable Application Foundation

Use this only after the repository foundation has been reviewed and accepted.

```text
Implement Phase 1 only, as defined in docs/DEVELOPMENT_PHASES.md. Follow AGENTS.md and activate the relevant skills: /project-coordination, /fastapi-backend, /react-pwa-frontend, /quality-and-testing.

Before coding:
1. Inspect git status and do not overwrite uncommitted work.
2. Present a short plan and list the files you will create or modify.
3. Confirm the scope is limited to the Phase 1 acceptance criteria.

Build:
- A minimal FastAPI backend under backend/app with GET /api/v1/health.
- A minimal React + Vite + TypeScript frontend under frontend with a polished, mobile-first DocuPilot shell.
- A typed frontend API client and safe API base URL configuration.
- CORS configured from backend settings for the local frontend origin only.
- Basic backend and frontend tests and exact local run instructions.

Do not build document upload, PDF/DOCX processing, Gemini integration, edit agents, database, authentication, cloud storage, or deployment in this phase. Do not install global tools or use paid services. Do not commit, push, or change Git remotes.

After coding, run the tests, lint/type checks that are configured, and a local smoke test. Report exact commands/results, known gaps, and whether every Phase 1 acceptance criterion passed. Stop and wait for my review before Phase 2.
```
