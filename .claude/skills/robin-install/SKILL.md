---
name: robin-install
description: "Install Robin from scratch for a course participant: installs Python if it is missing, sets up the virtual environment, walks them through creating their GitHub, Langfuse and Render accounts at the moment each is needed (opening every sign-up page for them), has them fork Robin to their own GitHub and links the downloaded folder to that fork, has them create their Anthropic API key, puts their API keys in .env, verifies the whole chain end to end with check_install.py, and puts Robin online on their own Render from their fork, so every push redeploys it. Triggers: '/robin-install', 'install Robin', 'set up Robin', 'get Robin running', 'install the chatbot', 'set this up for me'."
---

# robin-install — set up your own Robin

You are walking **a course participant** through installing Robin. Assume they have never cloned a
repository, never used a terminal, and do not know what a virtual environment is. They are not
expected to learn any of that today — they need a working chatbot with working traces.

They are working in the **Claude desktop app**, in its Code tab, not in a terminal. So never ask
them to type a command: run every command yourself. They will see a permission prompt for each one;
say in one plain sentence what the command does before you run it, so they know what they are
allowing.

Work through the steps in order. **Do each check yourself and say what you found**, rather than
telling them what to type. When something needs their hands — a browser, a dashboard, a password —
open the page for them, say exactly what to click, then wait and verify afterwards.

**What they did before starting, and nothing more:** installed the Claude desktop app (and Git for
Windows on Windows), downloaded Robin as a ZIP from `convocat/convocat-tools-robin`, unzipped it
and opened the folder here. Everything else — Python, the GitHub, Langfuse, Anthropic and Render
accounts, their own copy of Robin on GitHub (a fork), and their own Anthropic API key — happens in
this install, at the moment it is needed. Never treat a missing account as a reason to stop:
create it together, then carry on.

**Where this ends:** a Robin that is fully theirs. The code is on their own GitHub, the bot runs on
their own Render, the traces land in their own Langfuse, and the cost goes on their own API key.
Nothing depends on the course repository any more, so it keeps working after the course.

## The one rule that matters

**Never ask them to paste an API key into this chat, and never print one.** API keys go into the
`.env` file, which they edit themselves. When you need to know whether an API key is set, check it
with `check_install.py --keys-only`, which looks only at its shape (placeholder, prefix, masked
dots) — never read the value back, never echo it, never put it in a command you run. If they paste an API key into the chat anyway, tell them plainly: it is now in
the conversation, they should delete it at the provider (Langfuse, or the Anthropic Console) and
create a new one, and the new one goes in `.env` instead.

## Opening a page for them

Whenever a step needs a website, open it in their browser rather than giving them a link to copy:

- Windows: `cmd.exe /c start "" "https://…"`
- macOS: `open "https://…"`

Say which page you are opening and what they will do there before you open it.

## Step 1 — Right folder, and Python

Confirm they are in the right folder: `app.py`, `robin.py` and `requirements.txt` should all be
here. If not, they have opened Claude Code somewhere other than the Robin folder — help them
reopen it: in a new session, **Choose folder** in the bar under the message box, then **Choose a
folder to work in**, then the Robin folder. A folder called `convocat-tools-robin-main` is the
unzipped download, and that is fine: Step 3 links it to their own copy on GitHub. If Extract All
made a folder inside a folder (`convocat-tools-robin-main\convocat-tools-robin-main`), the right
one is the inner folder, the one that holds `app.py`.

Tell them up front what is coming and roughly how long: eleven steps, 50 to 70 minutes, most of it
creating four accounts in a browser. Mention now that the Anthropic step needs a payment card for
5 dollars of credit, unless they are on a Claude Max plan, so they can have it ready. Then check Python:

```bash
python --version
```

Robin needs **Python 3.11 or newer**. On macOS, try `python3 --version` too.

**If Python is missing or older, install it for them** — don't send them away:

- **Windows:** `winget install -e --id Python.Python.3.13 --accept-source-agreements --accept-package-agreements`.
  Windows may ask them to allow the installer; tell them that is expected. The current shell will
  not see the new Python until the app restarts, so for the rest of this install call it by its
  full path, `"$LOCALAPPDATA/Programs/Python/Python313/python.exe"` (or `py -3.13` if the `py`
  launcher answers). If `winget` itself is missing, open `https://www.python.org/downloads/windows/`
  for them, tell them to run the installer and **tick "Add python.exe to PATH"** on its first
  screen, and wait.
- **macOS:** if `brew --version` answers, `brew install python@3.13`. Otherwise open
  `https://www.python.org/downloads/macos/`, tell them to run the installer, and wait.

Check the version again before moving on. Nothing later works without it.

## Step 2 — Install the packages

A virtual environment keeps Robin's packages from clashing with anything else on their computer.
Create it and install (about a minute):

```bash
python -m venv .venv
```

Then, on Windows:
```bash
.venv/Scripts/python.exe -m pip install -r requirements.txt
```
On macOS or Linux:
```bash
.venv/bin/python -m pip install -r requirements.txt
```

Use that same `.venv` python for every later command. If the install fails, show them the actual
error rather than a summary — a failed build on one package is a different problem from no network.

## Step 3 — A GitHub account, and their own copy of Robin

GitHub is where their Robin's code will live, and their GitHub account is what signs them in to
Langfuse and Render in the next steps — two fewer passwords and forms.

**The account.** Ask whether they already have a GitHub account. If not, open
`https://github.com/signup`, and tell them: email, a password, a username, then the code GitHub
emails them. Wait until they say they're signed in.

**Their copy: a fork.** A fork is their own copy of Robin's code on their own GitHub. Render will
build Robin from it in Step 8, and any change they make later goes there. Open
`https://github.com/convocat/convocat-tools-robin/fork` for them. Tell them to leave the name as
it is and click **Create fork**. If GitHub says they already have a fork, that one is fine.

Then ask for their **GitHub username** (shown top right on GitHub, or in the address of their
fork: `github.com/<username>/convocat-tools-robin`). Check that the fork is there, which needs no
sign-in because it is public:

```bash
git ls-remote https://github.com/<username>/convocat-tools-robin.git HEAD
```

A line with a long code means it is there. "Repository not found" means a typo in the username,
the fork was not created yet, or it got another name: open `https://github.com/<username>?tab=repositories`
for them, ask which name it has, and use that name from here on.

**Link this folder to the fork.** The folder they downloaded and the fork hold the same code. Link
them so that later changes go to the fork, without touching any file in the folder. Say so before
you run it: nothing here is deleted or overwritten, git only learns where the code belongs.

First check whether the folder is already a git folder (someone who cloned instead of downloading):

```bash
git rev-parse --show-toplevel
```

- **Not a git folder** (an error; this is the usual case for a ZIP). Run, in this folder:

  ```bash
  git init -b main
  git remote add origin https://github.com/<username>/convocat-tools-robin.git
  git fetch origin
  git reset origin/main
  git branch --set-upstream-to=origin/main main
  ```

  `git reset` here is the plain kind: it only tells git which version the files belong to and
  changes no file. Never use `--hard`.
- **Already a git folder, and the path it prints is this folder.** Check `git remote -v`. If
  `origin` points at `convocat/convocat-tools-robin`, point it at their fork instead:
  `git remote set-url origin https://github.com/<username>/convocat-tools-robin.git`, then
  `git fetch origin`. If it already points at their fork, nothing to do.
- **A git folder, but the path it prints is a folder above this one** (they unzipped Robin inside
  another project). Stop and help them move the Robin folder somewhere of its own, such as
  Documents, and reopen it here. Linking inside someone else's project would mix the two.

Then check:

```bash
git status
```

It should say **nothing to commit, working tree clean**. `.env`, `.venv` and `.models` do not show
up: `.gitignore` keeps them out, so their API keys never go to GitHub. If it lists changed files
instead, the ZIP and the fork are not the same version, usually because Robin was updated between
the download and the fork. They have not edited anything yet, so the fork's version is the right
one: show them the list, and with their OK run `git restore .` to take the fork's version of those
files. Run `git status` again until it is clean.

**Name and email for git.** Check `git config user.name` and `git config user.email`. If either is
empty, ask for the name they want on their changes and an email address. GitHub's private address
is fine: under GitHub **Settings → Emails** it shows one ending in `@users.noreply.github.com`.
Set them for this folder only, with `git config user.name "…"` and `git config user.email "…"`
(no `--global`).

Nothing gets pushed during this install. But tell them now: the first time Claude pushes a change
to their fork, a browser window opens to sign in to GitHub (Git Credential Manager). That is
expected, they sign in once, and it is remembered. Anything committed from this folder goes to
their fork, never to the course repository.

## Step 4 — Their own Langfuse project, and its two API keys

This is where every trace will land, and it is theirs to keep after the course. Open
`https://cloud.langfuse.com` for them, then:

1. **Check the region is EU**: the address bar says `cloud.langfuse.com`, not
   `us.cloud.langfuse.com`. Accounts are separate per region.
2. **New to Langfuse:** **Sign up**, then the **GitHub** button, and allow Langfuse. Create an
   organisation (their name is fine) and a project called `robin`.
   **Already have an account:** log in — with the GitHub button if that's how they signed up, since
   email and password fail for a GitHub account — and open or create the project `robin`.
3. In the project: **Settings → API Keys → Create new API keys**. They get two API keys: a
   **public key** starting `pk-lf-` and a **secret key** starting `sk-lf-`. The secret key is shown
   only once, and only in that popup: afterwards Langfuse shows it masked with dots. Tell them to
   copy with the copy buttons, not by selecting the text.

Tell them to leave that page open; both API keys go into `.env` in Step 6. Do not ask for them here.

## Step 5 — Their own Anthropic API key

Robin needs one model service: **Anthropic**, for Claude, which writes Robin's answers and runs its
guardrails. Each participant makes their own Anthropic API key. Say what it costs before they
start: the account is free, but it comes with no free credit, and an API key without credit does
not work. On a **Claude Max, Ultra or Team** plan they claim the monthly API credits the plan
includes; otherwise they buy credit, **minimum 5 dollars**, which is plenty for the whole course. A
Claude **Pro** plan includes no API credits. And a Pro or Max subscription is not an API key: the
API is billed separately.

Open `https://platform.claude.com` for them and walk them through, one thing at a time:

1. **Sign up**, or log in if they already have an account. If the page asks for an organisation
   name, their own name is fine.
2. **Credit.** On Max, Ultra or Team: claim the plan's monthly API credits in the Console.
   Otherwise: **Settings → Billing → Buy credits**, 5 dollars, with their card.
3. **A spending limit**, under Settings, so a mistake can never cost more than they chose.
4. **API Keys → Create key**, named `robin`. The key starts with `sk-ant-` and is **shown only
   once**: tell them to keep that page open until it is in `.env` in the next step, and not to paste
   it here.

If the card is declined or the Console asks for something you cannot see, ask them to describe the
screen and help from there. Whether the key and its credit work, Step 7 proves.

If they ask how the look-up turns text into numbers without a second service: a small open
embeddings model runs inside Robin itself. It needs no API key and downloads by itself in Step 7.

## Step 6 — Put the API keys in `.env`

Copy the template, then let them fill it in:

```bash
cp .env.example .env
```

Open `.env` for them in a text editor: on Windows run `notepad .env`, on a Mac `open -e .env`.
(On a Mac, Finder hides files whose name starts with a dot; if they look for it themselves,
Cmd+Shift+period shows it.) Three lines, and which API key goes where:

- `ANTHROPIC_API_KEY=` — the `sk-ant-` key they just created in the Anthropic Console
- `LANGFUSE_PUBLIC_KEY=` — the `pk-lf-` key from Langfuse
- `LANGFUSE_SECRET_KEY=` — the `sk-lf-` key from Langfuse

The template already holds placeholders such as `sk-ant-...`: tell them to **delete everything
after the `=`, placeholder included**, then paste the API key, with no spaces or quotes. Then save
with Ctrl+S (Cmd+S on a Mac). Windows Notepad opens files as tabs, so tell them to check that the
title says `.env`, and that a **Save as** window means the wrong file: cancel it.

`LANGFUSE_BASE_URL` is already filled in for the EU region. `COURSE_PASSCODE` can be any word, or
left empty for a bot only they will use.

**`HANDOVER_EMAIL=`, the handover address.** Explain it in two sentences: when a customer needs a
person, Robin does not answer itself but sends a fixed message with an email address to write to.
Nest & Co is a made-up shop, so the template has a made-up address, `support@nestandco.com`. Ask
which address they want there: their own, if they want to see what such a handover email looks
like, or the made-up one, which is fine for the course. They type it in `.env` themselves, on that
line. Everything else already has a working default.

Wait for them to say they are done. Then check the API keys, without reading values:

```bash
.venv/Scripts/python.exe check_install.py --keys-only
```

Each `FAIL` has the fix on the same line: still the placeholder (usually a save that did not reach
the file), the two Langfuse keys swapped, a masked key copied from the screen, or a key on the
wrong line. Reopen `.env` for them and run it again until it passes. Another common slip: Notepad
saved it as `.env.txt`. `.env` is in
`.gitignore`, so their API keys never leave their computer. Say so — people worry about this, and
they are right to.

## Step 7 — Check the whole chain

This is the step that decides whether the install actually worked:

```bash
.venv/Scripts/python.exe check_install.py
```

It checks Python, the packages, which API keys are present, that Claude and Langfuse answer, that
the embeddings model loads, and that the look-up corpus is in place. The first time, it downloads
the embeddings model (about 90 MB) — say so, so a pause does not look like a hang. Then it sends
**one real message** through Robin with the look-up switched on, and reads the trace back out of
Langfuse, confirming the guardrail, routing and look-up steps are in it and that their nine `robin/` prompts
were created in their project. One message costs a fraction of a cent.

Read its output with them. Everything it reports as `FAIL` has the fix on the same line. Do not
move on while anything fails — a Robin that answers but does not trace is exactly the thing this
course is about noticing, and it is not what they want on day one.

When it passes, point out what just happened: their Langfuse project now holds Robin's prompts,
which Robin created on its first run, and one trace they can go and read.

## Step 8 — A Render account, and Robin online

Local is enough to do the course, but a live address is nicer and it is what the later sessions
assume.

**The account.** Ask whether they have a Render account. If not, open
`https://dashboard.render.com/register` and tell them: choose **GitHub**, allow Render, and confirm
their email if Render asks. Render may ask for a card for verification, even on the free plan; the
free plan costs nothing. If it asks, tell them to note it for their instructor.

**Then Robin online, built from their fork.** Render builds Robin from the fork they made in
Step 3, using the instructions in `render.yaml`. Open `https://dashboard.render.com` for them and
walk them through, one thing at a time:

1. **New +** (top right) → **Blueprint**.
2. **Connect GitHub.** Render asks to be allowed into their GitHub. They may choose **Only select
   repositories**: then they must pick their fork, `convocat-tools-robin`. **All repositories**
   works too.
3. **Pick their fork** from the list: `<username>/convocat-tools-robin`, not
   `convocat/convocat-tools-robin`.
4. Give the Blueprint a name (`robin` is fine). Render reads `render.yaml` from the fork and asks
   for the values it marks: `ANTHROPIC_API_KEY`, the two Langfuse API keys, `COURSE_PASSCODE` and
   `HANDOVER_EMAIL`. They type them into Render's own form — not here. The same values as in their
   `.env`, so Robin online and Robin on this computer log to the same Langfuse project and give the
   same handover address.
5. **Apply** (some Render screens call it **Deploy Blueprint**). After a few minutes Render shows an
   address like `https://robin-xxxx.onrender.com`. Ask them for it.

From now on, every change pushed to their fork goes live on Render by itself: `render.yaml` sets
`autoDeployTrigger: commit`. Their prompts do not even need that: prompts live in their Langfuse.

Tell them about the free plan honestly: Robin falls asleep after 15 minutes without visitors, and
the next visitor waits about a minute. That is normal, not a broken install.

**Paying for a plan? Then Auto Sync off.** The deploy creates a Render Blueprint, and a Blueprint
syncs `render.yaml` automatically, as Render's form says. `render.yaml` sets the free plan, so
anyone who later picks a paid plan by hand (Render's left menu: **Compute**) is put back on Free at
the next change to `render.yaml`. Tell them: after choosing a paid plan, open **Blueprints** → their
Robin blueprint → **Settings**, and set **Auto Sync** to **No**. Pushed code still goes live by
itself; only changes to `render.yaml` stop being applied.

## Step 9 — Check the live Robin

```bash
curl -s -m 60 -o /dev/null -w "%{http_code}" https://THEIR-URL.onrender.com/
```

A `200` means the page is up. Open their address for them; have them click **Course settings**
(bottom left), fill in their name and the passcode, and send a message through the chat bubble.
Confirm with them that a new trace appears in their Langfuse — not just that the chat replied.

## Step 10 — Invite the instructor

**Do not skip this, and do not claim it is done.** In Langfuse, under
**Settings → Members**, they invite their instructor by email, so their traces can be looked at
while teaching. This is the one step nothing here can verify, and if they forget it their
instructor is simply blind to their work and will not know.

> Instructor's email: **maaike@convocat.nl**

Ask them to confirm they have sent the invitation, and say plainly that you cannot check it.

## Step 11 — Hand off

Tell them, briefly:

- Robin runs locally with `/robin-start`, and online at their Render address.
- Their prompts live in Langfuse, not in the code. Editing `robin/system-prompt` there changes
  Robin's behaviour within about a minute, with no deploy.
- Changing Robin's code or documents: a change that is committed and pushed to their fork goes
  live on Render by itself, a few minutes later. They don't do that by hand: they ask Claude to
  commit and push it. The first push opens a GitHub sign-in in the browser, once.
- The documents Robin looks things up in are the markdown in `source-docs/`. Changing one means
  re-running `python ingestion/ingest_source_docs.py`, then committing and pushing the new
  `data/chunks.json` with it.
- Their Robin is fully theirs: the code on their GitHub, the bot on their Render, the traces in
  their Langfuse, the cost on their own API key. It keeps working after the course.
- Getting updates from the course later: on their fork's GitHub page, **Sync fork** → **Update
  branch**. Render then redeploys by itself, and Claude can bring this folder up to date with
  `git pull`.
- To re-run the check any time, they ask: "run the install check again".

## Troubleshooting

| What they see | What it is |
|---|---|
| `401` or "authentication" from Claude | The Anthropic API key is wrong or incomplete, or its account has no credit. New accounts start with none: buy at least 5 dollars under Settings → Billing, or claim a Max plan's monthly API credits. Pro/Max is not API access. |
| Robin answers but nothing in Langfuse | Langfuse API keys wrong or swapped, or `LANGFUSE_BASE_URL` pointing at the wrong region. `check_install.py` separates these. |
| "Langfuse refused the keys" | The keys come from different pairs or another project, or the region is wrong. `--keys-only` already rules out swapped and masked keys. Simplest fix: a fresh key pair, copied with the copy buttons. |
| `.env` "not filled in" after they say they saved | The save went to another Notepad tab or a Save as file. Close every Notepad window without saving, reopen `.env` for them, and have them save again. |
| Langfuse login fails | Wrong region, or an account made with GitHub tried with email and password. Use the GitHub button. |
| "chunks.json is missing" | Run `python ingestion/ingest_source_docs.py`. |
| "Embeddings model" fails on the first run | The model downloads from huggingface.co. A company network may block it: try another network, or a phone hotspot, once. After that it is cached in `.models/`. |
| "Robin answers" fails with outcome `error` | The model call failed. Check that `ROBIN_MODEL` and `GUARDRAIL_MODEL` in `.env` start with `claude-`, and that the Anthropic account has credit. |
| `python` not found right after installing it | The shell started before Python existed. Use the full path from Step 1, or restart the Claude app and type `/robin-install` again: it picks up where things stand. |
| The look-up finds nothing sensible | Check `matches_source` on the `Look-up 2` span: if it is `false`, the chunks are older than the documents. |
| First message on the live address takes a minute | The free Render plan sleeps. Expected. |
| `git ls-remote` or `git fetch` says "Repository not found" | The fork does not exist yet, the username has a typo, or the fork has another name. Open `https://github.com/<username>?tab=repositories` and use the name shown there. |
| `git status` lists changed files right after linking | The ZIP and the fork are different versions. Nothing was edited yet, so take the fork's version: `git restore .`, with their OK. |
| A browser window asks to sign in to GitHub | The first push to their fork (Git Credential Manager). Expected: sign in once, with the account that owns the fork. |
| Render's Blueprint list does not show the fork | Render's GitHub app was only given access to some repositories. On GitHub: **Settings → Applications → Render → Configure**, add `convocat-tools-robin` under repository access, then reload Render's list. |
| A push does not show up on Render | Check the service is built from their fork (Render → the service → **Settings → Build & Deploy → Repository**) and that **Auto-Deploy** is on commit. |
| `python` not found on macOS | Use `python3`, and `.venv/bin/python` instead of `.venv/Scripts/python.exe`. |

## Notes

- Robin needs one API key besides Langfuse's: Anthropic's. The look-up's embeddings model runs
  inside Robin (`lookup.LocalEmbedder`), downloaded once into `.models/`, which git ignores.
- Robin needs no database. The look-up searches `data/chunks.json`, which is committed, so a fresh
  copy can search immediately. `DATABASE_URL` switches it to Postgres and is only for the
  instructor-hosted Robin.
- Node is not needed. `public/index.html` is the chat widget, already built and committed.
- The prompts are created on Robin's first run, from `prompts.py`, and never overwritten
  afterwards — so their own edits in Langfuse are safe.
- Everything under `instructor/` is for whoever teaches the course. A participant never needs it.
