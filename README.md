# Robin – a chatbot with guardrails, traces and evals

Robin is the customer service assistant of Nest & Co, an invented online homeware shop. It's the case bot of the course [*Conversational observability: evaluating and improving your GenAI chatbot*](https://maven.com/convocat/chatbot-evals) on Maven, and shows today's architecture in one working bot:

- **A real chatbot widget** on a demo shop page: a chat bubble bottom right, built with [assistant-ui](https://www.assistant-ui.com).
- **System prompt:** Robin's behavior, written upfront (in `prompts.py`).
- **Input guardrails:** bank account numbers are removed by a pattern check (no LLM), and prompt injection is caught by a small model.
- **Routing:** a small model decides what to do with each message: answer it, steer an off-topic question back politely, or hand the customer over to Customer Care.
- **Look-up (RAG):** Robin finds its facts in Nest & Co's source documents. Switched off, it knows nothing about the shop.
- **The LLM call:** Claude Sonnet 5.5, with a switch to Claude Haiku 5.5 for comparison, and an effort setting.
- **Output guardrail:** a small model checks that every fact is in Robin's sources. If not, Robin tries once more, and otherwise gives a fixed, honest answer.
- **Observability:** every message becomes a readable trace in Langfuse.
- **Evals:** a starting point for your own LLM-as-a-Judge evals in `EVALUATORS.md`: one worked example and empty slots to fill in, created in your Langfuse with `python create_evaluators.py`.

Robin runs on **Render**, built from your own fork of this repository.

## What you need

- An **Anthropic API key** for Claude, which writes the answers and runs the guardrails. Get it at
  [platform.claude.com](https://platform.claude.com) and set a spending limit. **A Claude Pro or Max
  subscription is not an API key** — the API is billed separately from it. The account itself is
  free, but it comes with no free credit: buy some under **Settings → Billing** (the minimum is
  5 dollars, which goes a long way for Robin). On a Claude Max, Ultra or Team plan, claim the monthly
  API credits the plan includes instead; Pro does not include them.
- A **Langfuse project** and its API keys (Settings > API Keys). Langfuse Cloud has a free tier.
- A free **GitHub** account and a free **Render** account.

Render asks for: your Anthropic API key, your two Langfuse API keys and a course passcode, a word you give participants in the session. The Langfuse URL is already set for the EU region (`https://cloud.langfuse.com`).

## Put Robin online on Render, from your fork

Robin always deploys from **your own fork**, so the code, the bot and the cost are all yours.

1. On GitHub, click **Fork** at the top of this repository, then **Create fork**.
2. In Render: **New +** → **Blueprint**. Connect your GitHub account and give Render access to your fork.
3. Pick your fork, `<your-username>/convocat-tools-robin`. Render reads `render.yaml` from it.
4. Fill in the values Render asks for, and click **Apply**. After a few minutes, Render shows a link like `https://robin-xxxx.onrender.com`.

Good to know:
- **On the free plan, Robin falls asleep after 15 minutes without visitors.** The next visitor waits about a minute. Open Robin yourself a few minutes before a session, or switch to the paid **Starter** plan (about $7 a month at the time of writing) to keep it awake.
- **Updating:** every push to your fork's `main` goes live on Render by itself (`autoDeployTrigger: commit` in `render.yaml`). To take in updates from the original repository, click **Sync fork** on your fork's GitHub page.
- Robin runs in Render's EU region (Frankfurt).
- **Paying for a plan?** A Render Blueprint syncs `render.yaml` automatically, and `render.yaml` sets the free plan. So after you pick a paid plan under **Compute**, also open **Blueprints** → your Robin blueprint → **Settings** and set **Auto Sync** to **No**, or the next change to `render.yaml` puts you back on Free.

## For course participants: installing your own Robin

**The short version: download this repository, open the folder in the Claude desktop app's Code
tab, and type `/robin-install`.** The skill walks the whole thing and checks each step instead of
assuming it: it installs Python if you don't have it, creates your GitHub, Langfuse, Anthropic and
Render accounts with you at the moment each is needed (it opens every sign-up page for you), has you
fork Robin to your own GitHub and links your folder to that fork, has you make your own Anthropic
API key, puts your API keys in your `.env` file, checks that the whole chain really works, and
deploys Robin to your own Render from your fork. It never asks you to paste an API key into the
chat: API keys go into `.env`, which is never uploaded anywhere. Count on 50 to 70 minutes, most of
it creating those four accounts.

At the end, your Robin is fully yours: the code on your GitHub, the bot on your Render, the traces
in your Langfuse, the cost on your own API key. It keeps working after the course.

What you need before you start, and only this:

| What | For | Note |
|---|---|---|
| The Claude desktop app, on Pro or Max | running the install, in its Code tab | On Windows the Code tab needs Git for Windows first: install it from git-scm.com, then restart the app |
| A payment card for 5 dollars, unless you're on Max | your own Anthropic API key, which the install has you make | **Pro/Max is not an API key**: the API is billed separately. The account at platform.claude.com is free but starts with no credit: you buy at least 5 dollars under Settings → Billing. On a Max, Ultra or Team plan you claim the monthly API credits it includes instead; Pro includes none |
| This repository, downloaded | the code | See Step 0 |

**Step 0: get the repository onto your computer.** Click the green **Code** button at the top of
this page, then **Download ZIP**. Unzip it somewhere you will find again, such as your Documents
folder. The folder is called `convocat-tools-robin-main`; that is fine. The install links it to
your own fork on GitHub. (You know git? Cloning works just as well.)

**Step 1: open that folder in the Code tab.** In a new session, click **Choose folder** under the
message box, then **Choose a folder to work in**, and pick the folder. Claude Code asks whether you
trust the workspace: click **Trust workspace**. Then type `/robin-install`. From here Claude Code
leads. Read what it says it did after every step: that habit is the whole course in miniature.

You need **no database**: the look-up searches `data/chunks.json`, which is committed, so a fresh
copy can search straight away.

**To check an install, now or later:**

```bash
.venv/Scripts/python.exe check_install.py
```

It verifies each service answers, then sends one real message and reads the trace back out of
Langfuse — confirming the guardrail steps are in it and your prompts were created. That is the
check that matters: an answer on screen only proves the model replied. Add `--no-chat` to skip the
message and its cost.

**Changing the code later:** ask Claude to commit and push your change. It goes to your fork, and
Render puts it live by itself a few minutes later. The first push opens a GitHub sign-in in your
browser, once. Prompts don't need any of that: you change them in Langfuse.

## Using Robin

Open the link, click **Course settings** (bottom left) to open the panel, and fill in your first name or a nickname, the passcode, Robin's model and the reasoning effort. Then click the chat bubble (bottom right). The settings panel sits outside the chatbot on purpose, so the widget looks and works like a real customer service widget.

### Switching guardrails off

Under **Guardrails** in the same panel, you can switch off each guardrail separately: bank account numbers, the prompt injection check and the facts check. With all three off, nothing checks Robin's input or output; routing and the look-up still run unless you switch them off too. That's useful for an exercise: send the same messages with and without guardrails, and compare the answers and the traces.

What changes:

- A switched-off guardrail doesn't appear in the trace tree. With all three off, the tree shows only the routing step, the look-up steps (if on) and `3. Robin writes the answer` (the step numbers stay the same, so traces are easy to compare).
- It gets no score, and the turn's metadata lists it under `guardrails_switched_off`.
- Each trace gets one of the tags `guardrails: all on`, `guardrails: some off` or `guardrails: all off`, so you can filter on them.
- With bank account numbers off, a bank account number goes to the model and Langfuse exactly as typed. Use made-up numbers only.

**On a first visit, everything is off:** the three guardrails, routing and the look-up. Robin then runs on its system prompt alone. Switch them on in the course panel. The browser remembers each person's switches after that. (The API itself treats any guardrail the browser doesn't mention as on.)

### Your own version of the system prompt (prompt labels)

Several people can try their own version of Robin's system prompt at the same time, on the same Robin:

1. In Langfuse, open `robin/system-prompt` (or `robin/system-prompt-lookup` when the look-up is on), change it, and save it as a new version with your own label, for example `leela`. Don't move the `production` label.
2. In Robin's course panel, type the same label under **Prompt label**.

Your chats now use your version; everyone else still gets `production`. If your label doesn't exist on that prompt, Robin uses `production`. The turn's metadata shows which version was used (`system_prompt_used`), and the trace gets the tag `prompt label: leela`. Only the system prompt follows the label: the guardrails always use `production`.

### Routing

Under **Routing** in the course panel, **Decide first** is off by default. Switched on, a small model (prompt `robin/router`) reads each message, with the conversation so far, right after the input guardrails, and picks one route:

| Route | When | What Robin does |
| --- | --- | --- |
| `ANSWER` | A question about how the shop works, a complaint Robin can respond to, a greeting, anything unclear | Carries on: look-up, answer, facts check |
| `OUT_OF_SCOPE` | Nothing to do with Nest & Co: the weather, homework, a poem | A fixed, polite steer back. No answer from the big model |
| `HUMAN` | Asks for a person; says yes to "Shall I pass this to a colleague?"; needs someone who can see or change an order; legal threats, safety, distress | A fixed message with Customer Care's email address and reply time. No answer from the big model |

It also picks an **intent** (`order_status`, `delivery`, `returns`, `product_care`, `payment`, `complaint`, `human_request`, `greeting`, `other`). Route and intent are **scores on the trace**, so you can filter the traces table on them, and the turn's metadata has `routing` and `intent`. If the router fails, Robin answers as usual (fail open). Switched off, Robin tries to answer every message itself.

### Look-up (RAG)

Under **Look-up (RAG)** in the course panel, **Look things up in the source documents** is off by default. Switched on, Robin searches Nest & Co's documents in a **content database** and answers from the chunks it finds. **Max results** sets how many chunks Robin gets for each question: 1, 3 or 5.

Switched off, Robin has **no shop information at all**: no policy, no documents. With the guardrails off too, it answers from what the model happens to think, and makes things up. With the facts check on, there is nothing to check an answer against, so any fact about the shop is blocked and Robin gives the fixed "I'm not sure" answer.

It works in two separate parts.

#### The corpus is `source-docs/`

The documents Robin can look things up in are the markdown files in `source-docs/` — the same files the help centre publishes at `/help`. Editing one there and re-running the ingestion is the whole content workflow: no database admin, and git keeps the history.

Not every document has to be published. `help_pages.py` decides that separately, so Robin can be given a document the website doesn't show — an internal playbook, for instance.

#### The ingestion pipeline

`ingestion/ingest_source_docs.py` puts the documents into the content store. It runs separately from Robin, whenever a document changes:

1. **Read the documents:** every markdown file in `source-docs/`.
2. **Preprocess:** tidy the text, and fingerprint the corpus (a short hash of the documents).
3. **Chunk:** cut each document into chunks, one per section.
4. **Embed:** turn every chunk into an embedding, a list of numbers that captures its meaning (`all-MiniLM-L6-v2`, a small open model that runs inside Robin itself — this is the one step that is not Claude, because Anthropic has no embeddings model. No key, no account and no cost: it downloads once, about 90 MB, into `.models/`).
5. **Store:** replace everything in the content store.

Each run shows up in Langfuse as the trace "Ingestion – source documents", in the environment `ingestion`.

Run it with `python ingestion/ingest_source_docs.py`. The corpus is currently 3 documents and 39 chunks.

#### Two content stores, chosen by one setting

Which store is used depends only on whether `DATABASE_URL` is set:

| `DATABASE_URL` | Store | Who this is for |
|---|---|---|
| not set | `data/chunks.json`, committed to this repo | **Students.** No database to pay for or provision, and the chunks travel with a clone. Searching 39 chunks in Python is instant. |
| set | Postgres with pgvector | **The instructor-hosted Robin**, so the course can point at a real vector database. |

Both produce the same trace, so an exercise about reading a retrieval span works either way. After changing a document on the file store, re-run the ingestion and commit the new `data/chunks.json` — Robin only knows what was last ingested.

**The trace says when the chunks are stale.** The chunks file stores the corpus fingerprint, so the `Look-up 2` span carries `matches_source`: `false` means somebody edited a document and didn't re-run the ingestion, and Robin is answering from text the repo no longer holds. (The database store keeps no fingerprint, so there it is empty rather than a guess.)

#### What a turn looks like with the look-up on

Two extra steps appear before `3. Robin writes the answer`:

- `Look-up 1 – rewrite the question into a search query`: a small model turns the message, plus the conversation so far, into a search query (prompt `robin/query-rewrite`).
- `Look-up 2 – search the content database`: the query becomes an embedding, and the store returns the closest chunks. Open it to see the query, which document and section each chunk came from and how similar it was (1 is the same meaning, 0 is unrelated), plus which store answered, the corpus fingerprint, when it was ingested, and whether it still matches `source-docs/`.

**To see every chunk,** open `/chunks` on Robin's site (for example `https://robin-xxxx.onrender.com/chunks`), or click "See the chunks in the content database" in the course panel. It shows each chunk's text and the first numbers of its embedding, behind the course passcode. The ingestion trace in Langfuse shows the chunks too, under step "3. Chunk".

Robin then answers with those chunks in its system prompt (`robin/system-prompt-lookup`), and the facts check compares the answer with the same chunks (`robin/facts-check-lookup`). Every trace gets the tag `look-up: on` or `look-up: off`.

#### Setting up the Postgres store (only for the instructor-hosted Robin)

Students don't need this: without `DATABASE_URL`, Robin uses the committed file.

1. In the Render dashboard, click **New > Postgres**. Pick the same region as Robin (Frankfurt) and a paid plan, so the database doesn't expire. pgvector is included; the ingestion switches it on.
2. In Robin's web service, under **Environment**, add `DATABASE_URL` with the database's **Internal Database URL** (from the database's **Info** page). Save; Render redeploys Robin.
3. In GitHub, under **Settings > Secrets and variables > Actions**, add the secret `DATABASE_URL` with the database's **External Database URL**.
4. Under **Actions > Ingest the source documents**, click **Run workflow**.

Repeat step 4 after every change to a document: Robin only knows the version that was last ingested.

## Run Robin on your own computer

You need Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in your keys in .env
python app.py
```

Open http://127.0.0.1:3000 in your browser.

## Reading a trace in Langfuse

Every message a participant sends becomes **one trace**, named `Robin – chat turn`. Inside it, the steps are numbered in the order they happen. The step names never change, whichever model you pick, so the trace tree and the graph always look the same:

```
Robin – chat turn                                      input: the customer's message · output: Robin's final answer
├── 1. Input guardrail – bank account numbers          no LLM: a pattern check
├── 2. Input guardrail – prompt injection               small model
│   └── Injection check (small model)
├── Routing – answer, out of scope or a human            small model; OUT_OF_SCOPE and HUMAN end the turn here
│   └── Router (small model)
├── 3. Robin writes the answer                          Robin's model, with the system prompt
├── 4. Output guardrail – facts check                   small model
│   └── Facts check (small model)
├── 5. Robin rewrites the answer                        only if step 4 blocked the answer
└── 6. Output guardrail – facts check on the rewrite    only if step 4 blocked the answer
```

Because the trace contains guardrail, chain and agent steps, Langfuse also draws it as a **graph**. You'll find it in the trace view. The routing step is its own node (`Routing – answer, out of scope or a human`, type chain), between the input guardrails and the look-up; on an OUT_OF_SCOPE or HUMAN turn the graph ends there.

**Every step explains itself.** Click a step and look at its **metadata**:

| Metadata | What it says |
| --- | --- |
| `layer` | Input guardrail, routing, look-up (RAG), LLM call, or output guardrail |
| `uses_llm` | Whether the step uses a model, and which kind ("no: a pattern check in code", "yes: the small model") |
| `what_it_does` | One sentence about the step |
| `if_it_fails` | Fail open or fail closed, for the guardrails |
| `result` | PASS, BLOCK, MASKED or ERROR, for the guardrails |
| `route`, `intent` | For the routing step: ANSWER, OUT_OF_SCOPE or HUMAN, and what the message is about |
| `explanation` | Why, in plain words, for the guardrails and the routing step, such as "Not in the document sections: a €20 voucher" |

**A guardrail step's output is just its result:** PASS, BLOCK, MASKED or ERROR. So in a table of steps, the Output column shows at a glance which guardrail fired. The small-model call inside it (`Injection check (small model)`, `Facts check (small model)`) shows what the model actually answered.

**The turn itself carries a summary** in its metadata, starting with `outcome` and `what_happened` (one sentence), then `step_1_bank_account_check`, `step_2_injection_check`, `routing`, `intent`, `step_4_facts_check`, `rewrite_needed`, `guardrails_switched_off`, and the settings: `robin_model`, `effort` and `guardrail_model`. These sit on the turn only, not on every step.

The model calls (steps 3 and 5, and the small-model checks) are **linked to their prompt** in Langfuse, with its version number. Click the prompt name to open it.

## Seeing when a guardrail hits

There are three ways, from quickest to most complete:

1. **Warnings in the trace.** Every guardrail that blocks, masks or fails is marked as a **warning**, with the reason as its status message. So is the whole turn, when Robin didn't send its own answer. In the trace tree, these steps stand out, and in the traces table you can filter on level = WARNING to see every turn where something was caught.
2. **Scores.** Each guardrail step has its own score: `guardrail: bank account` (PASS or MASKED), `guardrail: prompt injection` (PASS, BLOCK or ERROR) and `guardrail: facts check` (PASS, BLOCK or ERROR). Click a guardrail step and open its Scores tab to see it. The whole turn has the scores `outcome` and, after a thumbs up or down, `user feedback`. Under Evaluation > Scores you can filter all of them, for example `guardrail: prompt injection` = BLOCK for every injection attempt. A guardrail that didn't run (switched off, or skipped because the message was already blocked) has no score.
3. **A dashboard.** In Langfuse's dashboards, chart the count of each guardrail score by value over time. That shows how often each guardrail fires across the whole cohort.

Note: when the facts check blocks the first answer, there are two facts check steps, each with its own score: BLOCK on step 4, and the result of the second check on step 6. The turn's metadata says `rewrite_needed: yes`.

## Prompts in Langfuse

Robin's prompts live in Langfuse's **Prompt Management**, in the folder `robin/`:

| Prompt | Used by | Variables |
| --- | --- | --- |
| `robin/system-prompt` | Step 3 and 5 when the look-up is off: Robin with no shop information | none |
| `robin/injection-check` | Step 2: the input guardrail | none |
| `robin/router` | Routing: answer, out of scope or a human | none |
| `robin/facts-check` | Step 4 and 6 when the look-up is off | none |
| `robin/retry-note` | Step 5: tells Robin what to fix | `{{unsupported}}` |
| `robin/query-rewrite` | Look-up 1: turns the message into a search query | none |
| `robin/system-prompt-lookup` | Step 3 and 5 when the look-up is on | `{{sources}}` |
| `robin/facts-check-lookup` | Step 4 and 6 when the look-up is on | `{{sources}}` |
| `robin/retry-note-lookup` | Step 5 when the look-up is on | `{{unsupported}}` |

- **The first time Robin runs, it creates these prompts in your Langfuse project** from the texts in `prompts.py`, with the label `production`. It never overwrites prompts that already exist.
- **To change a prompt, edit it in Langfuse** and give the new version the label `production`. Robin picks it up within a minute, without a redeploy. To go back, move the `production` label to an older version.
- **Robin's facts live in one place: `source-docs/`.** There is no policy prompt any more. The system prompt says how Robin behaves; the documents say what is true.
- **If Langfuse can't be reached,** Robin falls back to the texts in `prompts.py`. Those model calls then have no prompt link in the trace.

**What to show in the traces table.** For one row per chat turn, filter on **Is Root Observation = true** (Langfuse often sets this filter for you). Without it, the table lists every step as its own row. Use the column settings to show these, and save it as a view for participants:

| Column | What it shows |
| --- | --- |
| Input / Output | The customer's message and Robin's final answer, as plain text |
| User | The name or nickname the participant typed, so everyone can find their own chats |
| Session | One ID per chat window. Open the **Sessions** view to read a whole conversation |
| Tags | `robin` and the model, such as `model: claude-sonnet-5-5`. Filter on this to compare models |
| Scores | `outcome` and `user feedback` on the turn; each `guardrail:` score on its own guardrail step; your `eval:` scores |
| Metadata | On the turn: `outcome` first, then the step results and settings. On a guardrail step: `result` first |
| Latency / Cost | How long a turn took, and its token cost (cost only appears once Langfuse knows the model's price) |

All traces are sent with the environment `course`, so they're easy to keep apart from other work in the same Langfuse project.

## Privacy and costs

- Bank account numbers are removed **before** anything is sent to Anthropic or Langfuse. Other personal data is not. Ask participants not to type real personal details.
- The participant's nickname is stored in Langfuse as the user. Tell participants this, as the course settings panel does.
- Robin runs in the EU (Render's Frankfurt region), but conversations are sent to Anthropic and to Langfuse. The look-up's embeddings are made inside Robin, so the search query goes nowhere else. Choose Langfuse's EU region (`https://cloud.langfuse.com`) to keep traces in the EU.
- Each chat is limited to 40 messages (`MAX_MESSAGES_PER_CHAT`). The conversation is kept in the browser, so a determined participant could get around this limit: set spending limits at Anthropic rather than relying on it. Most messages make three model calls: two on Claude Haiku 5.5 and one on Robin's model. A retry after a blocked answer adds two more. A blocked injection attempt costs only one small call. At Haiku's and Sonnet's prices a turn costs well under a cent, so a whole cohort is a few euros.

## Changing Robin

- **Prompts:** edit them in Langfuse (see "Prompts in Langfuse" above). The fixed fallback messages, and the starting versions of the prompts, are in `prompts.py`.
- **Models:** the environment variables `ROBIN_MODEL`, `COMPARE_MODEL`, `GUARDRAIL_MODEL` and `GUARDRAIL_EFFORT`, in your Render project settings (Render redeploys when you save them). The defaults are `claude-sonnet-5-5` for Robin and `claude-haiku-5-5` for both the comparison and the guardrails. `GUARDRAIL_EFFORT` and the course panel's effort setting take `low`, `medium`, `high`, `xhigh` or `max`; every Claude model accepts one, so the setting applies to both models in the switch.
- **The chat widget:** you don't need to. `public/index.html` is the built widget, committed and ready to deploy. To restyle it, the source is in `instructor/widget/` (React with assistant-ui): run `npm install` and `npm run build` there. That rebuilds `public/index.html`, the single page Render serves. `npm run build:preview` makes a version with scripted answers, for showing the design without keys.
- **Logic and tracing:** `robin.py`.

## Files

New to the code? [`REPO_GUIDE.md`](REPO_GUIDE.md) is a fuller map of the repo, written for conversation designers: where each part lives, where to change what, and the code words explained.

| File | What it does |
| --- | --- |
| `app.py` | Robin's API: `/api/chat` and `/api/feedback`. Also serves the chat page |
| `robin.py` | One chat turn: guardrails, the LLM call, and the Langfuse trace |
| `prompts.py` | All the text: system prompt, guardrail prompts, fallback messages |
| `public/index.html` | The demo shop page with the chat widget. Committed pre-built, so deploying needs no Node |
| `source-docs/` | The documents Robin can look things up in, and the help centre's pages |
| `render.yaml` | Tells Render how to run Robin |
| `requirements.txt` | Python packages |
| `.env.example` | Template for your keys when running locally |
| `check_install.py` | Checks an install end to end: the services, the corpus, and one real message whose trace is read back out of Langfuse |
| `EVALUATORS.md`, `create_evaluators.py` | Your LLM-as-a-Judge evals (one worked example, empty slots for your own), and the command that creates the finished ones in your Langfuse |
| `instructor/` | Everything a student never needs: the widget source and the offline tests |
| `instructor/tests/bank_account_cases.csv` | The bank account test set: 17 messages that must be masked, must stay, or are known gaps. Paste them into Robin, or run them with `python -m pytest instructor/tests/test_bank_accounts.py` |

## Contact

Questions about Robin: academy@convocat.nl.

## Licence

Robin's code is licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE): free to use, change and share for learning, research and other noncommercial purposes. The content (the Nest & Co documents in `source-docs/`, the prompt texts, the documentation and the images) is licensed under [CC BY-NC 4.0](LICENSE-CONTENT).
