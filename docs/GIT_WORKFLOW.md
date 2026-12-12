# Git Workflow

## Branches

- `main`: stable, reviewed baseline.
- `phase/NN-short-name`: one branch per implementation phase.
- Optional `fix/short-name`: small bug fixes after a phase is accepted.

## Typical phase workflow (PowerShell)

```powershell
# Confirm the working tree is clean before starting a phase
git status

# Start a phase branch from the current accepted main branch
git switch main
git pull --ff-only
git switch -c phase/01-foundation

# Work with Antigravity, review its changes, then run tests
# Inspect exactly what will be committed
git diff --check
git diff --stat
git status

# Stage and commit only reviewed files
git add README.md AGENTS.md backend frontend docs
git diff --cached
git commit -m "feat: add application foundation"

# Push the branch when the GitHub remote is configured
git push -u origin phase/01-foundation
```

After review, merge the branch through a GitHub Pull Request or a deliberate local merge. Do not force-push `main`.

## Conventional Commit examples

- `chore: initialize DocuPilot repository`
- `feat: add FastAPI and React foundation`
- `feat: add document upload and preview`
- `feat: add Gemini edit planning`
- `test: cover DOCX text replacement`
- `fix: prevent source document overwrite`
- `docs: update phase acceptance criteria`

## First-time setup (after extracting the project)

```powershell
# Run from the DocuPilot folder
git status

# Set the author identity for this repository (use your real preferred Git identity)
git config user.name "YOUR NAME"
git config user.email "YOUR_GITHUB_NOREPLY_OR_EMAIL"

# Make the first commit after reviewing the scaffold
git add -A
git diff --cached
git commit -m "chore: initialize DocuPilot repository"
```

## Create a private GitHub remote (optional, when ready)

Install GitHub CLI and authenticate with `gh auth login`, then run:

```powershell
gh repo create DocuPilot --private --source . --remote origin --push
```

If the repository already exists on GitHub, add the correct remote instead:

```powershell
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/DocuPilot.git
git push -u origin main
```

Do not publish sample college documents, generated PDFs, `.env`, local databases, or real API keys to GitHub. Keep the repository private while product security and document retention controls are being built.
