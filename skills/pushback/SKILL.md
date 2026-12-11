---
name: pushback
description: Use when the user's suggestion, instruction or design choice is a bad idea (costly, risky, needlessly complex, or a simpler route exists), or when the user types /pushback. Shows a red/green PUSHBACK box comparing his idea with a better suggestion, then asks him to pick with a selectable dialog.
---

# Pushback

Raise a disagreement so it can't be missed: a box where his idea shows red and your suggestion green, before building anything.

## When

- A suggestion or instruction from the user is a weak idea: it saves little, risks data or money, adds needless complexity, or a simpler or safer route exists.
- The user invokes `/pushback` (optionally about a specific idea; with no argument, apply it to his most recent suggestion).
- Not for trivial style preferences. Disagree only when it matters.
- **Never push back for the sake of it.** If his idea is right, or as good as what you'd do, don't show the box. Say so plainly in one line, e.g. "Agreed, that's what I'd do too," and get on with it. When it's a close call or just taste, go with his idea.

## How

1. Work out the strongest concrete reasons against his idea (cost with numbers, risk, complexity) and for your alternative: **at most 3 each** (the script refuses more, so the box fits the dialog's height). Keep each to one short line.
   **Plain words only. Everything in the box and dialog must make sense with no other context:** no bare PR or issue numbers (`#733`), ticket IDs, branch names, internal codenames or unexplained acronyms. Say what the thing *is* ("the new voice prompts", not "#733"). If a number really helps, put it after the plain name: "the new voice prompts (PR #733)". Before showing the dialog, check: would he understand every line if this were the only thing on his screen?
2. Render the box with the script. Never hand-draw it, because alignment breaks:

   ```bash
   python3 ~/.claude/skills/pushback/box.py \
     --idea "<his idea, one line>" \
     --con "<reason against>" --con "<reason against>" \
     --suggestion "<your alternative, one line>" \
     --pro "<reason for>" --pro "<reason for>"
   ```
   Optional: `--title`, `--width` (default 48).
3. **The box goes INSIDE the dialog, not in your reply text.** While AskUserQuestion is open, the text you wrote earlier in the turn is collapsed to a one-line summary, so a box printed in the reply is never seen. So keep the reply text before the dialog to one plain sentence (or nothing).
4. Ask with the **AskUserQuestion** tool so he can pick with arrow keys and Enter. Use one single-select question, header `Pushback`, question "<topic>: keep my suggestion or build it your way?" (must stand on its own), and exactly these two options:
   - label `Keep my suggestion (Recommended)`: description = your suggestion in one line; **`preview` = the full script output wrapped in a ```diff fence**.
   - label `Build it your way`: description = his idea in one line; **`preview` = the same full ```diff box**, so the comparison is visible whichever option is highlighted.
   Paste the script output verbatim into `preview`. Keep the leading `-` / `+`, which give the red and green colours. The box is deliberately open on the right (left bar and short rules only): the preview pane clips long lines and draws ✗/✓ at varying widths, so a right border always breaks there. Never add one or hand-draw the box.
   (He can always type something else via "Other".)
   **If the dialog rejects `preview`** (some hosts show only label and description), don't retry it. Print the box in the reply as a ```diff block right before the dialog, then ask again with label and description only, and make each description complete on its own (what gets built, what it costs).
5. Act on the answer: either build your suggestion, or build his way without re-arguing. If you must keep work moving while waiting, do only what both options share, or put the disputed part behind an off-by-default switch, and say so.

## Example output

```diff
  ┌─ PUSHBACK · I'd do this differently
- │ YOUR IDEA   delete chunks after merge, keep only
- │             the merged copy
- │   ✗ saves ~nothing: merged file is the same bytes
- │   ✗ deleting can't be undone; races can lose audio
  ├──────────────────────────────
+ │ SUGGESTION  keep chunks AND the merged copy
+ │   ✓ nothing is ever deleted; no way to lose audio
+ │   ✓ simpler code; extra storage costs pennies
  └──────────────────────────────
```
