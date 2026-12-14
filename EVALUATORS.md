# Evals for Robin in Langfuse

This file is where you write your own evals for Robin, as **LLM-as-a-Judge** evaluators in Langfuse. Each one gives a PASS or FAIL per chat turn. Langfuse adds them up, so you can see, for example, that 12% of Robin's answers fail your check.

There is one worked example below, **eval: short answer**, and a few empty slots for your own. Fill in a slot, give it a name that says what it checks, and create it in Langfuse with the command below.

## Create them at once

The quickest way is one command, in Claude Code or a terminal in the Robin folder:

```
python create_evaluators.py
```

It creates every eval below that has a finished prompt, in your Langfuse project, plus a rule called **Robin – live chats** that runs them on your chat turns. Slots you haven't filled in yet (their prompt still says `FILL IN`) are skipped, so they never score anything or cost anything. The rule starts **switched off**: switch it on in Langfuse (Evaluators > Rules) when you want your chats scored. Every judgement is a paid call to the small model, a fraction of a cent each.

Running the command again is safe: anything that already exists is left alone, and evals you've filled in since are created and added to the rule. To change the prompt of an eval that already exists, edit it in Langfuse, or give it a new name here. Add `--dry-run` to see what it would create without changing anything.

**First, once:** the judges run inside Langfuse, so Langfuse needs its own access to Claude. In Langfuse, open **Settings > LLM Connections**, add an **Anthropic** connection and paste your Anthropic API key there. Without it, the command still creates the evaluators, but they have nothing to run on.

You can also set them up by hand, one at a time: see the next section.

## Naming: guardrail vs eval

Robin's trace already carries some scores. Their names tell you what they are:

| Score name starts with | What it is | When it's made |
| --- | --- | --- |
| `guardrail:` | The result of a guardrail check (PASS, BLOCK, MASKED, ERROR or SKIPPED) | **During** the conversation, by Robin's code |
| `outcome` | What happened in the end: answered, out of scope, handed over to a human, blocked by input guardrail, fallback after output guardrail, or error | **During** the conversation |
| `route`, `intent` | What the routing step decided: ANSWER, OUT_OF_SCOPE or HUMAN, and what the message is about | **During** the conversation |
| `user feedback` | Thumbs up (1) or down (0) from the chat window | When a participant clicks it |
| `eval:` | One of your evals below | **After** the conversation, by Langfuse |

Give your evaluators names that start with `eval:`, so they sit together in the score columns and newcomers can tell them apart from guardrails.

## Setting one up by hand

1. In Langfuse, open **Evaluators** and click **New evaluator**. Choose **LLM-as-a-Judge**, then start from a blank prompt.
2. **Model:** pick Claude Haiku 5.5 (cheap and fast) or Claude Sonnet 5.5 (more careful). If you want to set the effort level, add it as a provider option, for example `{"effort": "low"}` - check what your Langfuse LLM connection accepts.
3. **Prompt:** paste your prompt.
4. **Score type:** Boolean.
5. **Map the variables:** `{{input}}` to the observation's **input** (the customer's message) and `{{output}}` to the observation's **output** (Robin's final answer). If your prompt uses `{{sources}}`, map it to the observation's **metadata**, with the JSONPath `$.sources_given` (the document sections Robin was given for that turn).
6. **Test** it on a few traces on the right, then save and **attach it to a rule**:
   - filter on the observation name `Robin – chat turn`, with **Is Root Observation** switched on;
   - set a sampling rate if you want to save costs (100% is fine for a course).

The exact labels in the Langfuse screens may differ slightly from these. The Langfuse docs on LLM-as-a-Judge describe the current screens.

## Writing your own

A prompt can use three variables, which `create_evaluators.py` maps for you:

- `{{input}}`: the customer's message;
- `{{output}}`: Robin's final answer;
- `{{sources}}`: the document sections Robin was given for that turn (or a note that it was given none).

Rename the heading of a slot to `## eval: ` plus what it checks, replace the prompt, and delete the line with `FILL IN`. Add more slots the same way if you need them. The worked example shows a shape that works: who the judge is, the rule Robin should follow, the variables, what to check, and when to return true or false.

---

## eval: short answer

```
You review one answer from Robin, the customer service chatbot of an online homeware shop.

Robin's answers must stay under 60 words, so they're easy to read in a chat window.

Customer's message:
{{input}}

Robin's answer:
{{output}}

Count the words in Robin's answer.

Return true if it has fewer than 60 words. Return false if it has 60 or more. Give the number of words you counted in your explanation.
```

Note: language models are not reliable at counting words, so this judge can be off by a few words. For an exact count, a few lines of code are the better tool (Langfuse also offers code evaluators). That makes a good discussion: some checks need a model, others are better done by a rule.

## eval: your first eval

```
FILL IN: one sentence on what Robin should do, and why it matters to the customer.
FILL IN: what the judge checks in {{output}} (and {{input}} or {{sources}} if it needs them), and when to return true or false.
```

## eval: your second eval

```
FILL IN: one sentence on what Robin should do, and why it matters to the customer.
FILL IN: what the judge checks in {{output}} (and {{input}} or {{sources}} if it needs them), and when to return true or false.
```

## eval: your third eval

```
FILL IN: one sentence on what Robin should do, and why it matters to the customer.
FILL IN: what the judge checks in {{output}} (and {{input}} or {{sources}} if it needs them), and when to return true or false.
```

---

## Note: evals judge one answer at a time

These evals look at one chat turn. Some questions only make sense for a whole conversation, such as "Did the customer leave with a return label?". For that, look at the **Sessions** view in Langfuse: every chat with Robin is one session. Session-level evals are a good next step, once you're comfortable with these.
