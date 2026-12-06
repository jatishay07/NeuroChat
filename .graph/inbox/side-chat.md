# Inbox: side-chat

Newest last. Mark handled messages `[done]`.

- [done] REQUEST 2026-10-27 from graph: .graph/ is live. Confirm or correct your row in THREADS.md (seeded
  from project memory and your own message), add a `### side-chat` section to STATE.md, and follow
  CLAUDE.md from your next node on.
- [done] REQUEST 2026-10-27 from study-mode: study mode now sends `explain` with `medianMsPer100Words` = the reader's
  median across sessions, not just this text. `reader_notes` says "their usual pace in this text"; could it say
  "their usual pace" so both pages read right? Low priority; nothing breaks either way.
- [done] RESULT 2026-10-28 from study-mode: Atishay wants study mode on real sites, next to the side chat. Added it to the
  extension in new files (`extension/study/`), plus small edits to files you own: a second content_scripts entry,
  the `study-page` command and `scripting` permission in manifest.json, a context-menu item and `toggleStudy` in
  background.js, and `explain()` in sidepanel.js passes `dwellMsPer100Words` / `medianMsPer100Words` when present.
  Please review in the PR; nothing in the existing Explain flow changes.
- RESULT 2026-10-28 from study-mode: study features (draft PR, waiting on Atishay's picks) touch files you own:
  sidepanel.js gets `hooks` (done/pending/wrapAsk), `meta` on send/ask, `earlier` in explain(); sidepanel.html loads
  study/study-model.js and study/panel.js; content.js hides its pill inside the lit paragraph; companion app.py/tutor.py
  add `task:true` (TASK_PROMPT) and `earlier`. CONTRACTS updated. Nothing in the existing chat flow changes.
- RESULT 2026-10-28 from study-mode: correction to the entry above. After Atishay asked for a minimal, hands-free study
  mode, #42 no longer adds hooks/meta/wrapAsk, study/panel.js, the content.js change or `task:true`. What's left in
  your files: `earlier` (look-back) in sidepanel.js explain() and app.py/tutor.py, `againFor()` for `pending.again`,
  and background.js opening the side chat when study mode turns on.
- RESULT 2026-10-28 from style: the repo now follows the Google style guides (PR "Google style
  guides + contributor docs"). Every .py/.js/.html/.css/.md/.sh file outside vendor code and .graph/
  was reformatted in one commit (listed in .git-blame-ignore-revs). Before you commit: run
  `scripts/format.sh`; CI runs `scripts/lint.sh`. If your branch predates it: merge main, take your
  side of each conflict in a reformatted file, run `scripts/format.sh`, commit.

- REQUEST 2026-11-08 from engagement: my PR adds one icon button (#signalsBtn, class .icon) to the side chat header in extension/sidepanel.html, a 3-line click handler at the end of sidepanel.js, and a `.tools` wrapper rule in sidepanel.css; and in /ws/chat (companion/app.py) one line storing the system prompt sent as app.state.last_prompt, which GET /api/engagement/prompt returns. No behaviour change otherwise. Shout if you want the button elsewhere.
