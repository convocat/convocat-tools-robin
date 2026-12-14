# Robin — reference guide to the repo

A map of this repository for conversation designers who know chatbots, prompts, guardrails, RAG
and evals, but not code. It explains where things live and what the engineering words mean.

For how to deploy and use Robin, see `README.md`.

---

## 1. The big picture

Robin is the customer service bot of Nest & Co, an invented homeware shop, built for the course
*Conversational observability*. The repo contains four things:

| Part | What it is | Language |
|---|---|---|
| **The bot** | Runs one chat turn: guardrails, LLM call, facts check, trace | Python |
| **The widget** | The demo shop page, the chat bubble and the course settings panel | JavaScript (React) |
| **Look-up (RAG)** | Ingestion of the handbook, and retrieval during a turn | Python |
| **Evals** | A scaffold for your own LLM-as-a-judge prompts, and a command that creates them in Langfuse | Python + text |

### Student side and instructor side

Robin is one repo serving two readers. Everything a student needs to deploy and run Robin sits at
the top level. Everything only the instructor needs — the widget source and the
offline tests — sits in `instructor/`. The eval scaffold is student material, so it sits at the top. A student can ignore
that folder completely; nothing at the top level imports from it.

The split is organisational, not technical: the tests import `robin`, `lookup` and `prompts`, and
building `instructor/widget/` writes `public/index.html`, so these have to stay in the same repo as
the code they act on.

### How they connect

```
 Visitor's browser                Robin's server (Render, or your laptop)
┌──────────────────┐   message   ┌──────────────┐        ┌──────────────┐
│ shop page        │ ──────────▶ │ app.py       │ ─────▶ │ robin.py     │
│ + chat widget    │ ◀────────── │ (receives    │        │ (runs the    │
│ (public/         │   answer    │  requests)   │        │  turn)       │
│  index.html)     │             └──────────────┘        └──┬───┬───┬───┘
└──────────────────┘                                         │   │   │
                                                             │   │   │
              ┌──────────────────────────────────────────────┘   │   │
              ▼                                                  ▼   ▼
      ┌───────────────┐        ┌──────────────────────┐   ┌────────────┐
      │ Anthropic     │        │ Langfuse             │   │ Postgres   │
      │ (Claude)      │        │ prompts · traces ·   │   │ (handbook  │
      │               │        │ scores · datasets    │   │  chunks)   │
      └───────────────┘        └──────────▲───────────┘   └─────▲──────┘
                                          │                     │
                                                ingestion/ingest_source_docs.py
          creates judges ─ create_evaluators.py          (fills the database)
```

### What happens in code when someone presses send

1. The widget sends the conversation so far to the address `/api/chat` on Robin's server.
2. `app.py` receives it, checks the passcode and the message limits, and passes it on to `robin.py`.
3. `robin.py` fetches the current prompts from Langfuse and runs the steps in order:
   bank account mask → injection check → routing → (look-up, if on) → answer → facts check → (rewrite + second check, if blocked).
   Routing can end the turn early with a fixed message: a polite steer back, or Customer Care's email.
4. Each step is logged to Langfuse as part of one trace, named `Robin – chat turn`.
5. The final answer goes back to the widget.

---

## 2. "I want to change…": where to go

| I want to change… | Where | How it goes live |
|---|---|---|
| Robin's system prompt, the router, a guardrail prompt | **Langfuse** → Prompt Management → `robin/…` | Save a new version with the label `production`. Robin picks it up within about a minute. No code change. |
| My own test version of the system prompt | Langfuse, saved with your own label (for example `leela`) | Type the label in the course panel under **Prompt label** |
| The fixed fallback messages ("I'm not sure about that…", the handover to Customer Care) | `prompts.py` → `FALLBACKS` | Code change, then redeploy |
| The email address in the handover to Customer Care | Environment variable `HANDOVER_EMAIL`, in `.env` and in Render's settings | Change it in Render's settings, then redeploy |
| The documents Robin looks things up in | `source-docs/*.md` in this repo | Re-run the ingestion. On the file store, commit the new `data/chunks.json` |
| The help-centre pages (`/help`) | `source-docs/handbook.md`, `source-docs/product-guide.md`, `source-docs/faq.md` | Code change, then redeploy |
| Which models are used | Environment variables `ROBIN_MODEL`, `COMPARE_MODEL`, `GUARDRAIL_MODEL` (see section 5) | Change them in Render's settings, then redeploy |
| Look and feel of the chat widget or course panel | `instructor/widget/src/` | Run `npm run build` in `instructor/widget/`, then commit and redeploy |
| Your eval prompts | `EVALUATORS.md`, or directly in Langfuse → Evaluators | `python create_evaluators.py` (or the GitHub Action **Set up Langfuse evaluators**) creates the filled-in ones that don't exist yet |
| The order or logic of the steps in a turn | `robin.py` | Code change, then run the tests and redeploy |

**Important:** `prompts.py` holds only the *starting* versions of the prompts. Robin copies them into
Langfuse on its first run, and never overwrites them after that. **Langfuse is the live source.**
Editing a prompt in `prompts.py` only changes the backup text, which is used when Langfuse can't
be reached.

---

## 3. File-by-file reference

### The bot (backend, Python)

| File | What it does |
|---|---|
| `app.py` | The **server**: the program that keeps running and answers requests. It defines the addresses Robin listens on: `/api/chat`, `/api/feedback` (thumbs up/down), `/help` and `/help/<page>` (help centre), `/chunks` (database contents, behind the passcode) and `/` (the shop page). It also enforces the passcode, the 40-message limit and the 2000-character message limit. |
| `robin.py` | **One chat turn.** The most important file. Key parts: `handle_turn` (runs the whole turn), `mask_bank_accounts` (IBAN pattern check), `_injection_step`, `_routing_step`, `_look_up`, `_facts_check`, `STEPS` (the plain-language metadata each trace step gets), and `record_feedback` (turns a thumbs up/down into a Langfuse score). |
| `prompts.py` | All text: starting versions of every Langfuse prompt, the fixed fallback messages (in English and Dutch), and the text that replaces a masked bank number. |
| `lookup.py` | The RAG plumbing: splitting the handbook into chunks (one per section), embedding, storing chunks in Postgres, and searching for the closest chunks. Max results can be 1, 3 or 5 (default 3). |
| `help_pages.py` | Turns the published files in `source-docs/` into web pages, one link per section. |

### Prompts in Langfuse

| Prompt | Used for |
|---|---|
| `robin/system-prompt` | Robin's answer when look-up is off: no shop information at all |
| `robin/injection-check` | Input guardrail |
| `robin/router` | Routing: ANSWER, OUT_OF_SCOPE or HUMAN, plus an intent |
| `robin/facts-check` | Output guardrail (look-up off: any fact about the shop is unsupported) |
| `robin/retry-note` | Tells Robin what to fix when the facts check blocked an answer |
| `robin/query-rewrite` | Look-up step 1: turns the message into a search query |
| `robin/system-prompt-lookup` | Robin's answer when look-up is on |
| `robin/facts-check-lookup` | Output guardrail when look-up is on |
| `robin/retry-note-lookup` | Retry note when look-up is on |

Guardrails and the router always use the `production` label. Only the system prompt follows a student's own label.

### The widget (frontend, JavaScript/React)

| File | What it does |
|---|---|
| `instructor/widget/src/App.jsx` | The page layout: the demo shop and the course settings panel |
| `instructor/widget/src/RobinWidget.jsx` | The chat bubble and chat window (built with the assistant-ui library) |
| `instructor/widget/src/robinAdapter.js` | Sends messages to `/api/chat` and feedback to `/api/feedback` |
| `instructor/widget/src/mockAdapter.js` | Scripted fake answers, for showing the design without API keys (`npm run build:preview`) |
| `instructor/widget/src/styles.css` | Colours, fonts, spacing |
| `public/index.html` | **The built result.** Generated from `instructor/widget/`. Don't edit it by hand: it gets overwritten on every build. |
| `public/chunks.html` | The page behind `/chunks` that shows the database contents |

### Source documents and ingestion

| File | What it does |
|---|---|
| `source-docs/handbook.md` | The customer handbook. This is the live version: the corpus is the repo |
| `source-docs/product-guide.md`, `source-docs/faq.md` | Help-centre content, and part of the look-up corpus |
| `ingestion/ingest_source_docs.py` | Reads every document in `source-docs/`, tidies them, chunks them per section, embeds them and replaces everything in the content store. Each run is traced as "Ingestion – source documents". |
| `data/chunks.json` | The committed chunks and embeddings: the content store used when `DATABASE_URL` is not set. This is what lets a student clone search without a database. |

### Evals (student side)

| File | What it does |
|---|---|
| `EVALUATORS.md` | A scaffold for your own LLM-as-a-judge evals: one worked example (`eval: short answer`), empty slots to fill in, and how to set them up |
| `create_evaluators.py` | Creates the filled-in evals in your Langfuse project, plus a rule (switched off) that runs them on your chat turns. Empty slots are skipped. Needs an Anthropic LLM connection in Langfuse first |

An eval can check Robin's answer against the document sections Robin was given for that turn, as
`{{sources}}`: `robin.py` writes them into the turn's metadata as `sources_given`.

### Settings, deploy and housekeeping

| File | What it does |
|---|---|
| `.env` | Your real keys and settings. **Only on your computer, never on GitHub.** |
| `.env.example` | Empty template of `.env` |
| `requirements.txt` | The Python add-on packages Robin needs |
| `render.yaml` | Instructions for Render, the hosting service |
| `.github/workflows/` | Three button-press jobs on GitHub (see section 4) |
| `instructor/tests/` | Automatic checks with a fake model (free to run) |
| `check_install.py` | The end-to-end install check a participant runs. Prints no key values. |
| `.claude/skills/` | This repo's own Claude Code skills: `robin-install`, `robin-start`, `robin-conversation-design-review`, `robin-test-case-generator`, `robin-trace-to-persona` |
| `.gitignore` | List of files Git must never upload (such as `.env`) |

---

## 4. Things outside the repo

The repo is only the code. Robin depends on these services:

| Service | What it holds or does | Where you manage it |
|---|---|---|
| **Anthropic** | The models: Claude Sonnet 5.5 (Robin), Claude Haiku 5.5 (comparison, guardrails and judges) | platform.claude.com: keys and spending limits. Free account, no free credit: buy at least 5 dollars, or claim a Max/Ultra/Team plan's monthly API credits. A Pro/Max subscription is not an API key |
| **Langfuse** | Prompts, traces, scores, evaluators | cloud.langfuse.com |
| **Render** | Hosts Robin and the Postgres content database | dashboard.render.com |
| **GitHub** | Stores the code and runs the two Actions | github.com: the repo's **Actions** tab |

### The two GitHub Actions

Each one runs on GitHub's computers when you press **Actions → (name) → Run workflow**:

| Action | Does |
|---|---|
| **Ingest the source documents** | Re-ingests `source-docs/` into the Postgres store. For the instructor-hosted Robin; on the file store the ingestion runs locally. |
| **Set up Langfuse evaluators** | Creates your filled-in evals from `EVALUATORS.md` (skips empty slots and any that already exist). Same as `python create_evaluators.py`. Runs in your fork only |

---

## 5. Settings (environment variables)

These are set in `.env` locally, or in Render's project settings online.

| Setting | What it controls | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Access to Claude: answers and guardrails | — |
| `EMBEDDING_MODEL` | The small embeddings model that runs inside Robin, for the look-up. Anthropic has no embeddings model; this one needs no key | `sentence-transformers/all-MiniLM-L6-v2` |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Access to your Langfuse project | — |
| `LANGFUSE_BASE_URL` | Langfuse region | `https://cloud.langfuse.com` (EU) |
| `LANGFUSE_TRACING_ENVIRONMENT` | Label that keeps course traces apart | `course` |
| `ROBIN_MODEL` | Robin's main model | `claude-sonnet-5-5` |
| `COMPARE_MODEL` | The second model in the model switch | `claude-haiku-5-5` |
| `GUARDRAIL_MODEL` | Small model for guardrails | `claude-haiku-5-5` |
| `MAX_ANSWER_TOKENS` | Token ceiling per answer (thinking counts towards it) | `8192` |
| `GUARDRAIL_EFFORT` | Reasoning effort for the guardrail model | `low` |
| `MAX_MESSAGES_PER_CHAT` | Message limit per chat window | `40` |
| `COURSE_PASSCODE` | Word participants need to use Robin | empty |
| `DATABASE_URL` | Postgres content store. Leave it unset to use the committed `data/chunks.json` instead | — |

---

## 6. Commands you might run

Type these in a terminal opened in the repo folder, or simply ask Claude Code to run them for you.

| Command | What it does |
|---|---|
| `/robin-install` (in Claude Code) | Installs Robin from scratch, for a course participant: packages, their own fork on GitHub, their own Langfuse, API keys, the end-to-end check, and the Render deploy from their fork |
| `python check_install.py` | Checks an install end to end, including one real message whose trace is read back from Langfuse (`--no-chat` skips it) |
| `/robin-start` (in Claude Code) | Starts Robin locally; open http://127.0.0.1:3000 |
| `python app.py` | Starts Robin locally by hand |
| `python -m pytest instructor/tests` | Runs all automatic tests (free: uses a fake model) |
| `npm install` then `npm run build` (inside `instructor/widget/`) | Rebuilds the widget into `public/index.html` |
| `python create_evaluators.py` | Creates your filled-in LLM judges and their rule in your Langfuse (add an Anthropic LLM connection there first) |
| `git status` | Shows which files you've changed but not yet saved to history |

---

## 7. Code words, briefly

| Word | Meaning |
|---|---|
| **Repo** (repository) | This project folder, plus its full change history |
| **Commit** | One saved change in that history, with a message |
| **Push** | Upload your commits to GitHub |
| **Backend** | Code running on a server: here, Python |
| **Frontend** | Code running in the visitor's browser: here, React |
| **Server** | A program that keeps running and answers requests |
| **API / endpoint** | A fixed address on the server that does one job, such as `/api/chat` |
| **Build** | Turning source files into the final files a browser can load |
| **Deploy** | Putting a version of the code on a public server |
| **Environment variable** | A setting or secret kept outside the code |
| **Package / dependency** | A ready-made add-on the code uses (listed in `requirements.txt` or `package.json`) |
| **`.venv`** | A private folder with Robin's Python packages, so they don't clash with anything else |
| **`node_modules`** | The same idea for JavaScript packages. Big, generated, never edited by hand. |
| **Database** | Structured storage. Here, a table of handbook chunks with their embeddings. |
| **pgvector** | An add-on that lets Postgres search by embedding similarity |
| **GitHub Action** | A job GitHub runs for you on its own computers |
| **Test** | An automatic check that code still does what it should |
| **Fallback** | What the code does when something fails, such as built-in prompts when Langfuse is down |

---

## 8. Gotchas

- **Prompts:** edit them in Langfuse, not in `prompts.py`. Changes in `prompts.py` don't reach a Robin that's already running.
- **Source documents:** changing one in `source-docs/` does nothing until you re-run the ingestion - and on the file store, until you commit the new `data/chunks.json`.
- **Widget:** changing `instructor/widget/src/` does nothing until you run `npm run build`. Never edit `public/index.html` directly.
- **Render** deploys from your own fork and redeploys by itself on every push to its `main` (`autoDeployTrigger: commit`). Changes on your computer reach Render only once they are committed and pushed.
- **On a first visit all guardrails are off,** while routing and the look-up are on. You switch them on in the course panel.
- **Secrets:** `.env` must never go to GitHub. `.gitignore` already keeps them out.
