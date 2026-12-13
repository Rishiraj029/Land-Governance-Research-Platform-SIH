# Instructions for AI coding agents

Before any backend work, read `backend/docs/00-MASTER-CONTEXT-PROMPT.md`.
Then read only the doc that matches the task (they are listed in section 8 of that file).

## Always
- Work on one roadmap step at a time (`backend/docs/06-STEP-BY-STEP-BUILD-ROADMAP.md`).
- Show a plan and the list of files, then wait for my OK before writing code.
- Add tests, run them, and show me the real output. Never say something works if you did not run it.
- Explain new ideas in simple English.

## Ask me first
- Installing a new package
- Changing the database (give me a SQL file; do not run it yourself)
- Deleting files, or editing `frontend/`
- Committing or pushing

## Never
- Read, print or commit `.env` files or secret keys
- Turn off Row Level Security, tests or permission checks to make an error go away
