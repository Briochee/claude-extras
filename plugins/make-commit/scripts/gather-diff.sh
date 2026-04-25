#!/usr/bin/env bash
# gather-diff.sh — collects git state and writes a ready-to-pipe ollama prompt
# to /tmp/make-commit-prompt.txt, then prints READY or NO_CHANGES.
# Claude never reads the diff content — it just runs this script and pipes the output.

set -euo pipefail

PROMPT_FILE="/tmp/make-commit-prompt.txt"
SIZE_THRESHOLD=12000

# --- Repository state ---
GIT_STATUS=$(git status --short 2>&1 || true)
if [[ -z "$GIT_STATUS" ]]; then
  echo "NO_CHANGES"
  exit 0
fi

# --- Split tracked vs untracked files ---
TRACKED_FILES=()
UNTRACKED_FILES=()
while IFS= read -r line; do
  xy="${line:0:2}"
  raw_path="${line:3}"
  if [[ "$xy" == "??" ]]; then
    UNTRACKED_FILES+=("$raw_path")
  else
    # Renamed files appear as "old -> new"; keep the destination
    if [[ "$raw_path" == *" -> "* ]]; then
      raw_path="${raw_path##* -> }"
    fi
    TRACKED_FILES+=("$raw_path")
  fi
done <<< "$GIT_STATUS"

# --- Collect diffs ---
FULL_DIFF=$(git diff HEAD 2>&1 || true)
STAGED_DIFF=$(git diff --staged 2>&1 || true)
COMBINED_LEN=$(( ${#FULL_DIFF} + ${#STAGED_DIFF} ))

DIFF_CONTENT=""

if [[ $COMBINED_LEN -le $SIZE_THRESHOLD ]]; then
  # Full diff fits — use it as-is
  DIFF_CONTENT="$FULL_DIFF"
  if [[ -n "$STAGED_DIFF" ]]; then
    DIFF_CONTENT+=$'\n'"$STAGED_DIFF"
  fi
else
  # Too large — fall back to one diff per tracked file
  if [[ ${#TRACKED_FILES[@]} -gt 0 ]]; then
    for f in "${TRACKED_FILES[@]}"; do
      FILE_DIFF=$(git diff HEAD -- "$f" 2>&1 || true)
      if [[ -n "$FILE_DIFF" ]]; then
        DIFF_CONTENT+=$'\n'"--- $f ---"$'\n'"$FILE_DIFF"
      fi
    done
  fi
fi

# --- New untracked files (always via --no-index; invisible to git diff HEAD) ---
if [[ ${#UNTRACKED_FILES[@]} -gt 0 ]]; then
  for f in "${UNTRACKED_FILES[@]}"; do
    # git diff --no-index exits 1 when content differs, which is always true here
    NO_IDX=$(git diff --no-index /dev/null "$f" 2>&1 || true)
    if [[ -n "$NO_IDX" ]]; then
      DIFF_CONTENT+=$'\n'"--- $f (new file) ---"$'\n'"$NO_IDX"
    fi
  done
fi

# --- Write prompt file ---
cat > "$PROMPT_FILE" <<PROMPT
You are a source control assistant. Analyze the repository changes below. OUTPUT MUST BE IN JSON

Return ONLY a valid JSON array — no markdown, no explanation, no code fences, no commentary.
The response must start with [ and end with ].

Each element must be an object with exactly two string keys:
  "add"    — the full staging command  (e.g. "git add src/foo.ts src/bar.ts")
  "commit" — the full versioning command with message (e.g. "git commit -m \"feat: add foo feature\"")

Rules:
- Group related file changes into separate logical commits
- New untracked files (marked "new file") must appear in a git add command — they are not staged by git add -u
- Use conventional format: feat / fix / refactor / docs / chore / perf / ci
- Messages must be concise and descriptive
- NEVER include push, pull, fetch, or any remote commands
- Return raw JSON array only — nothing else

Example Output:
``` JSON
[
{
  "add":"git add src/foo.ts src/bar.ts",
  "commit":"git commit -m \"feat: add foo feature\""
},
{
  "add":"git add index.ts",
  "commit":"git commit -m \"edit: edited the inital contact layer\""
}
]
```

Git Status:
$GIT_STATUS

Diffs:
$DIFF_CONTENT
PROMPT

echo "READY"
