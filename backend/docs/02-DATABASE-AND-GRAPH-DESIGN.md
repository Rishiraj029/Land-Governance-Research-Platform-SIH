# 07 · How to Build This With AI, Like a Senior Developer

**The main rule:** the AI writes, you decide. If you cannot explain a change, do not commit it.

## 1. What each tool is
| Tool | Think of it as | Job |
|---|---|---|
| `AGENTS.md` (repo root) | Office rules | Read by the AI at the start of work |
| `backend/docs/` | Project handbook | What you are building |
| Agent skill (FastAPI, Supabase) | Training course | How to use a library well |
| MCP server | Hands | Lets the AI reach a real system, such as your database |

A skill only gives advice. An MCP server can **do things**, so limit it.

## 2. One-time setup
1. Put `AGENTS.md` in the top folder of the project. Many AI tools read it automatically. If yours does not, start each chat with: `Read AGENTS.md first.` If you use Claude Code and also have a `CLAUDE.md`, add the line `@AGENTS.md` inside it.
2. Finish Phase 0 in doc 06, including `env/` in `.gitignore`.
3. Ask the AI: `Which skills and MCP tools can you see? What did you read from AGENTS.md?` Fix this before going on if the answer is wrong.
4. If you use the **Supabase MCP server**, connect it to one project and make it read-only ([Supabase guide](https://supabase.com/docs/guides/ai-tools/mcp)):
   ```
   https://mcp.supabase.com/mcp?project_ref=YOUR_PROJECT_REF&read_only=true
   ```
   Keep "approve each tool call" on. Text stored in your database can trick an AI into following it, so read what it asks to run.

## 3. The loop (use it for every step)
```mermaid
flowchart LR
  A[New branch] --> B[Plan] --> C[Question the plan] --> D[Code + tests] --> E[You run it] --> F[Read the diff] --> G[Fresh-chat review] --> H[Commit]
  E -- fails --> D
  G -- problems --> D
  H --> A
```
One loop = one step from the roadmap. Start a **new chat** for each step.

**A. Branch**
```
git checkout -b phase-2-health
```
**B. Plan**
```
We are on Phase 2, step 1. Read the docs and the current files in backend/.
Do not write code yet. Give me: the goal, files you will change, how we
will test it, and anything you are unsure about.
```
**C. Question it** (this is the senior part)
```
Why this design? What is the simpler option? What can go wrong?
Remove anything this step does not need.
```
**D. Build**
```
Go ahead with that plan only. Write the tests too, run them, and show the output.
```
**E. Run it yourself.** From `backend/`, with your environment active (`env\Scripts\activate` on Windows, `source env/bin/activate` on Mac or Linux):
```
uvicorn app.main:app --reload --port 8000
pytest
```
Open `http://localhost:8000/docs` and try the endpoint. Try a wrong input too. If a command is not found, ask the AI to check the requirements files.

**F. Read every changed line**
```
git status
git diff
```
`git diff` does not show new files, so open those too. Ask: `Explain this line to me.`

**G. Review in a new chat**, so the reviewer has not seen the reasoning
```
Review the changes on this branch against backend/docs. Do not change code.
Look for security holes, broken layer rules, missing tests and needless code.
List problems from most to least serious.
```
**H. Commit, and update section 6 of doc 00**
```
git add <the files you checked>
git commit -m "Add health endpoint"
```

## 4. When something breaks
```
Here is the full error and what I did. Do not fix it yet.
Tell me the most likely cause and how to prove it.
```
If two fixes fail, stop. Undo to your last commit, start a new chat, and describe the problem again.

## 5. Senior habits
- Keep changes small enough to review in 15 minutes.
- Read the error before pasting it.
- Test the refusals: wrong role, bad token, missing record.
- Check library facts in official docs when the AI sounds unsure.
- Never paste `.env` contents or keys into a chat.
- After each step, explain it aloud in two minutes. That is your interview practice.

## 6. Your first session
After Phase 0, open your AI tool in the project folder and send:
```
Read AGENTS.md. We are starting Phase 2, step 1: settings, app start,
GET /health, error handler and response shape. First show me the files that
exist in backend/app, then give me a plan. Do not write code yet.
```
