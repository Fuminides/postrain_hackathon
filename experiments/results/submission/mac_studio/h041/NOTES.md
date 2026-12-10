# H041, phase A: the Mac's part of the trajectories (dry run, nothing uploaded)

Hand-off task H041 (`experiments/handoff/spark.md` on exp/spark, posted 10 Dec). Run on 10 Dec, 13:25-14:10 UTC, with
the kit `submission/trajectories/` from exp/spark at 33ffe43 (merged into exp/mac_studio). Everything private stays in
`~/halo_trajectories/` on the Mac, outside every repository: the terms file (`private_terms.txt`, mode 600), the built
part (`dry/mac/`, `dry/mac.tar.gz`), TruffleHog's raw findings (`dry/mac.scan.trufflehog.jsonl`), and the session
descriptions and notes that the build copies into the part. This folder holds only counts, the sessions table and the
proposed kit fix.

## Sessions

The Mac's Claude Code project folders for the entry are the ones for `postrain_hackathon` (10 sessions) and
`halo-private` (1 session). No burrita logs were copied to the Mac. Sessions in the Mac's other project folders only
list these folders in a directory listing; they worked on other things and are left out.

- **In (6):** ddd40b28 (halo-private, 2 Dec: installing Halo on the Mac), fa14e6f5 (3 Dec: E00, E03/E06/E08 scripts),
  5fe121bf (5-10 Dec: the hourly hand-off runner), f254cc94 (6-10 Dec: the cloud runs and this task), c9e315e3
  (6 Dec: H021), 4885c94a (8 Dec: a status check). Details in `sessions.tsv`.
- **Out (4, no work):** 1833a0a4 ("Hola"), 45d7e221 and e865d689 (one-word tests), b6aa8958 (a question
  interrupted before any answer), all on 7 Dec 23:13-23:35 UTC.
- No subagent transcripts on the Mac.

## Result

- Built part: 71 MB, 27.5 MB as a tar.gz. This session's own log grows until the final build.
- Redactions (`redactions.json`): 22,007 term replacements; 146 e-mail addresses; 524 + 545 account and organisation
  id fields, 15 ids in text; 2 URL parameters; 89 quoted global-instruction blocks and 42 attached global-instruction
  files (the two kit changes below); 9 tool outputs replaced whole (the markers below).
- Scan (`scan.json`), exit 0: no token pattern, 0 hits for the 6 literal secret values searched (the Hugging Face token
  file, `~/.modal.toml`, the White Circle key file, and the environment's messaging token and API base URL), 0 of the
  49 terms left.
- TruffleHog 3.100.1 (installed from Homebrew for this): 23 findings, each classified with its value masked, all false
  positives. 13 are pieces of base64 image data (Box 3, TLy 8, Qase 2) and 10 are the logs' own record UUIDs
  (NpmToken 9, Dockerhub 1).
- `check_instructions.py` (in this folder; the kit's scan cannot see this): 0 instruction headers with content left and
  0 attached `User` instruction files with content, against 47 and 42 with the kit as it is on exp/spark.

**Checks beyond the kit's:**

- The 28 distinct images embedded in the logs (plots the sessions read) were viewed one by one. All are the
  project's own figures (E06, E08 and E15 plots), with nothing private in them.
- Partial prints of the secrets: the first and last 8 characters of each value were searched in the raw logs. Only the
  Modal token id's full value appears (2 copies, now a term); nothing of its secret half, the Hugging Face token, the
  White Circle key or the messaging token.
- Private stems (hostnames, department, cluster, IP prefixes, home paths, name parts) were searched outside base64 runs.
  What is left is generic words in this session's own search commands ("university", the scheduler's acronym, the
  department's 4-letter acronym without the university's name). That acronym is not a term on its own, because 33
  copies of those letters sit inside base64 image data; it is a term only in the phrasings this session used.
- Thinking blocks are stored as plain text (583 non-empty). The terms apply to them like any other text.
- Two tool outputs listed the user's other projects by name: a directory listing on 2 Dec, and this session's listing
  of the Mac's project folders, which also quoted the first prompts of unrelated sessions. Markers remove them whole
  (9 tool outputs replaced in all).

**The terms, by kind (49 lines, 6 of them markers):**

- the user's name, its parts and the e-mail's local part: 7;
- the home path and its project-folder form: 2;
- hostnames: the Mac, burrita, the PEANUT prefix, plus a stem: 4;
- private IP addresses: 2;
- the VPN's name: 2;
- affiliation (university, town, cluster): 4, with the department acronym in the phrasings this session used (7);
- Modal identifiers: 3, the token id plus the workspace and user ids. A `modal token info` on 6 Dec printed them; the
  token's secret half never appeared in a log;
- phrases of the user's private global instructions that this session quoted while checking the kit: 5, plus 1 marker
  that removes tool outputs which printed them;
- this session's own words and regexes about the above: 8;
- markers for tool outputs that listed the user's other projects or unrelated sessions: 5.

**Kept on purpose, pending the user's decision:** the username, because it is the account name of every public repo of
the entry on Hugging Face and GitHub. It stays where it is the repo owner and as the file owner in `ls -l` listings; the
home path and the project-folder names that contain it are redacted. The task's list says to redact the username.
Doing that would also turn every `Fuminides/...` repo name into a placeholder.

## Finding: the kit leaves the user's global instructions in the logs (fix proposed, PEANUT's part needs it too)

The scan cannot see this, since it looks for tokens, secrets and terms, so the gap was found by reading the built part.

1. `GLOBAL_CLAUDE_MD` removes the block headed `Contents of .../.claude/CLAUDE.md (user's private global
   instructions ...)` only up to the next `Contents of` header. A file that the global CLAUDE.md imports (on the Mac,
   the notes on machines, network and access) comes right after it with its own header of the same kind, so it stayed:
   44 copies.
2. This Claude Code version (2.1.33x) also stores the instruction files in `attachment` records, as
   `attachment.files[].content` with `type: "User"` for the user's global ones, with no `Contents of` header. Both the
   global CLAUDE.md and the file it imports stayed there in full: 42 copies, at least one in every session.

`kit_global_instructions.diff` makes two changes to `submission/trajectories/build_trajectories.py`:

- the regex matches any `Contents of ... (user's private global instructions ...)` header, not only the global
  CLAUDE.md's;
- every `attachment.files[]` entry of type `User` gets its content replaced by `[removed: the user's global instructions]`.

With the fix, the part above has 0 copies left (checked by searching for distinctive lines of both files). The diff
applies cleanly to 33ffe43. It is not committed to the kit here, because the kit is the Spark's. **The Spark should
apply it before PEANUT's final build on 13 Dec.** PEANUT's logs probably carry the same records if its global
instructions import a file, or if its Claude Code version writes `attachment` records.

A second gap, with no effect on the Mac's part: `PRIVATE_TOOL` finds mail, calendar and Drive calls by the words
`Gmail`, `Google_Calendar`, `Google_Drive` in the tool name. In the desktop app those connectors are named
`mcp__<uuid>__<tool>` (e.g. `...__search_threads`), so such a call would not be caught. No session on the Mac called
them (they appear only in tool lists), so no `!` marker was needed. On PEANUT, check the connector names if any session
used them.

## Phase B (13 Dec)

Phase B needs the user's go in the Mac's session. Rebuild with the fixed kit into `final/mac` (this session's log
grows until then), with the same terms and the same 4 sessions left out. Then cross-check PEANUT's part with the Mac's
terms and secrets, package, and upload to the new private dataset. The Mac's terms must not be in PEANUT's part either:
PEANUT's terms should cover the name, the hostnames, the VPN and the affiliation as well.
