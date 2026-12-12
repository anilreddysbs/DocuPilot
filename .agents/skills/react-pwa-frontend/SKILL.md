---
name: react-pwa-frontend
description: Builds DocuPilot's accessible, responsive React and TypeScript interface, including upload, prompt entry, edit-plan approval, document preview, revision comparison, and PWA behavior. Use for frontend pages, components, state, API integration, and mobile layout. Do not use for backend implementation.
---

# React PWA Frontend Skill

## UX principles

- Design mobile-first. The primary user may upload and edit a lab manual from a phone.
- Keep the primary flow obvious: Upload → Prompt → Review plan → Apply → Preview → Download.
- Use touch-friendly controls, clear progress states, visible errors, and accessible labels/focus states.
- On wide screens, show original and updated previews side by side. On narrow screens, use tabs or a stacked layout.
- Never show a fake preview as if it were the final document. Render the actual backend-produced PDF revision using PDF.js.
- Provide a change list with page references when available.
- Keep the original revision accessible and make undo/revert understandable.

## Technical conventions

- React + Vite + TypeScript.
- Use typed API request/response models in one API client module.
- Do not call Gemini directly from browser code.
- Keep API base URL in a public frontend config variable; no secrets in `VITE_*` variables.
- Represent upload, planning, approval, editing, preview generation, export, and failure as explicit UI states.
- Avoid large client-side document manipulation; backend owns document processing.
- Handle long-running tasks with polling or server events only when the backend workflow supports it.

## Responsive verification

Check at least 360px, 390px, 768px, and desktop widths. Test upload selection from mobile, plan review, preview navigation, download, and keyboard accessibility.
