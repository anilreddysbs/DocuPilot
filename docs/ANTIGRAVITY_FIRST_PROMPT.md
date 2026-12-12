# First Prompt for Antigravity

Paste this into a new Antigravity conversation with the DocuPilot folder open:

```text
You are working in the DocuPilot repository. First read the root AGENTS.md and inspect the docs/ folder and all relevant .agents/skills/SKILL.md files.

Do not implement application features yet. This is the repository foundation/setup session.

Tasks:
1. Inspect the folder structure, Git status, and current branch.
2. Confirm Antigravity has discovered the workspace skills under .agents/skills.
3. Summarize the product goal, chosen stack, hard architectural constraints, security requirements, and the six implementation phases.
4. Identify contradictions, missing setup prerequisites, or likely deployment blockers in the blueprint. Do not silently change the architecture.
5. Check whether Git, Python, Node.js, and npm are available. Do not install packages or modify machine-wide settings.
6. Do not create application code, call the Gemini API, deploy anything, create a GitHub repository, commit, push, or change remotes.
7. Return a concise readiness report and the exact next steps for Phase 1.

Wait for my approval before implementing Phase 1.
```
