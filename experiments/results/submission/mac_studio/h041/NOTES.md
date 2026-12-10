# H041, phase A: the Mac's part of the trajectories (dry run, nothing uploaded)

Hand-off task H041 (`experiments/handoff/spark.md` on exp/spark, posted 10 Dec). Run on 10 Dec, 13:25-13:55 UTC, with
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

- Built part: 65 MB, 22.6 MB as a tar.gz.
- Redactions (`redactions.json`): 21,486 term replacements; 146 e-mail addresses; 524 + 545 account and organisation
  id fields, 15 ids in text; 2 URL parameters; 84 quoted global-instruction blocks and 42 attached global-instruction
  files (the two kit changes below); 2 tool outputs replaced whole (they had printed the global instructions while I
  checked the kit).
- Scan (`scan.json`), exit 0: no token pattern, 0 hits for the 6 literal secret values searched (the Hugging Face token
  file, `~/.modal.toml`, the White Circle key file, and the environment's messaging token and API base URL), 0 of the
  25 terms left.
- TruffleHog 3.100.1 (installed from Homebrew for this): 19 findings, each inspected with its value masked, all false
  positives. 11 are pieces of base64 image data (Box 3, TLy 6, Qase 2), and 8 are the logs' own record UUIDs
  (NpmToken 7, Dockerhub 1).
- The terms I added, by kind (25 lines):
  - the user's name, its parts and the e-mail's local part: 7;
  - the home path and its project-folder form: 2;
  - hostnames (the Mac, burrita, the PEANUT prefix): 3;
  - private IP addresses: 2;
  - the VPN's name: 2;
  - affiliation (university, town): 2;
  - Modal identifiers: 3, the token id plus the workspace and user ids. A `modal token info` on 6 Dec printed them; the
    token's secret half never appeared in a log;
  - phrases of the user's private global instructions that this session quoted while checking the kit: 3, plus 1
    marker that replaces tool outputs which printed them.
- Kept on purpose: the username, because it is the account name of every public repo of the entry (Hugging Face and
  GitHub). The home path and the project-folder names that contain it are redacted.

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
