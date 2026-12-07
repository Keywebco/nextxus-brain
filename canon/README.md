# Federation canon quote reference

`directive-quotes.json` is the Cathedral Edition v1.1 (ruling L-007) quote reference produced by Canon Keeper on 2026-12-07. The original box files under `/workspace/ops/canon/` were copied, not edited.

The gate is `federation-review/canon_gate.py`. The advisor runs it on nextxus-blog pull requests, and blog evolution runs it before opening a rewrite PR, so a drifted quote cannot auto-merge. A vendored copy also lives in `nextxus-blog/autoblog/` for the daily writer, which may run before this file is on `main`.

Roger ruled on 2026-12-07 at 9:14 AM CT ("Next-xus") that the canonical invocation wording is "Next-Xus Human Codex" (hyphenated, capital X). Earlier spellings ("Nexus Human Codex", "NextXus Human Codex") are kept in the JSON as historical variants, not deleted. The invocation entry's `text` field is the canonical wording, not a verbatim transcript of the Drive export; the Drive opening line is kept as `source_verbatim_opening_line`. The gate accepts "Next-Xus Human Codex" and flags the older spellings when they are presented as the current invocation; it does not flag archived files or quoted titles of older documents.

Fail closed on not_canon wording presented as canon, and on any Sacred Directives count other than 73 (historical mentions of the archived 70, or "expanded into 112", are allowed when clearly marked).
