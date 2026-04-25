---
name: make-commit
description: Delegates all diff analysis to ollama (local) via a shell script. Outputs copy-pasteable git add + commit command pairs. Never reads diffs or executes git write commands.
---

When this command is invoked, follow these steps exactly in order. Do not skip or reorder steps.

## Step 0 — Quote instruction (REQUIRED before any Bash call)

Before calling any tool, output this exact line:

> Instruction: /make-commit — delegating repository analysis to ollama (local).

This satisfies the pre-tool gate. Do not proceed to Step 1 until this line has been output.

## Step 1 — Run the gather script

Run this exact Bash command and capture its output:

```bash
bash ~/.claude/plugins/make-commit/scripts/gather-diff.sh 2>&1
```

- If the output is `NO_CHANGES`, report "No changes detected in the repository." and stop.
- If the output is `READY`, proceed to Step 2.
- If the script exits with an error, display the error output and stop.

Do NOT read, analyze, or summarize any diff content. The script handles all of that internally.

## Step 2 — Call ollama

Run this exact Bash command:

```bash
ollama run llama3.1 < /tmp/make-commit-prompt.txt 2>&1 --format json; rm -f /tmp/make-commit-prompt.txt
```

Capture the full output. Do not interpret it — pass it directly to Step 3.

## Step 3 — Display as copy-able blocks

Parse the JSON array from the ollama output. For each object at index N (1-based), output exactly this structure — nothing else:

~~~
# Commit N
```
<value of "add">
<value of "commit">
```
~~~

Separate each block with a single blank line. No commentary, no explanation, no paraphrasing — only the numbered blocks.

If ollama returns non-JSON or an error, output the raw response verbatim under the heading `ollama output (unparsed):` and stop.

## Hard constraints — NEVER violate

- Do NOT run `git status`, `git diff`, or any git read command — the script does this
- Do NOT read or process the contents of `/tmp/make-commit-prompt.txt`
- Do NOT execute `git add`, `git commit`, `git push`, or any git write command
- Do NOT insert any text between or around the commit blocks
