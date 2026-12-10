# H041: the Mac's part of the trajectories (phase A, then uploaded on 10 Dec)

Hand-off task H041 (`experiments/handoff/spark.md` on exp/spark, posted 10 Dec). Run on 10 Dec, 13:25-14:10 UTC, and again at 16:05-16:35 UTC after the user's answer (below), with
the kit `submission/trajectories/` from exp/spark at 33ffe43 (merged into exp/mac_studio). Everything private stays in
`~/halo_trajectories/` on the Mac, outside every repository: the terms file (`private_terms.txt`, mode 600), the built
part (`dry/mac/`, `dry/mac.tar.gz`), TruffleHog's raw findings (`dry/mac.scan.trufflehog.jsonl`), and the session
descriptions and notes that the build copies into the part. This folder holds only counts, the sessions table, the
proposed kit fixes and the two checks.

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

## The user's decision (10 Dec, about 16:05 UTC)

Asked whether to keep the username (the account name of the entry's public repos), the user answered: "Redact
everything that compromises my personal data." So the second pass also removes:

- **the username**, everywhere: `[user]` in its place (repo names read `[user]/postrain-runs`), 0 left, nor any
  cut-off form of it;
- **the department's acronym on its own**, not only in the phrasings this session used, 0 left outside image data;
- **the names of the user's other projects**: other repositories and libraries, the CV folder, and the user's other
  Hugging Face repos, which two storage listings on 7 Dec printed. Terms give `[other project]`; markers replace the
  two listings and one listing of the GitHub folder whole. 0 left;
- a sweep for anything else personal (`residue.py`, in this folder) outside image data: profile fields, hardware
  serials, Wi-Fi names, phone numbers, ORCID ids, addresses, titles with names, personal-life words, affiliation
  words, other repositories and folders, and every prompt the user typed. Nothing personal was found beyond the
  above. The e-mail addresses left are the dataset's fictional ones (example and test domains) and code that looks
  like an address (`n@app.function`). The IP addresses left are documentation and version numbers.

Left as they are: the word "university" (no name), the name of a skill in Claude Code's skill list, the platform's
session and channel ids, and the names of this entry's own repos.

## Result

- Built part: 74 MB, 28.0 MB as a tar.gz. This session's own log grows until the final build.
- Redactions (`redactions.json`): 29,669 term replacements; 151 e-mail addresses; 528 + 549 account and organisation
  id fields, 16 ids in text; 2 URL parameters; 98 quoted global-instruction blocks and 44 attached global-instruction
  files (the kit fixes below); 21 tool outputs replaced whole (the markers below). 2,272 base64 payloads (images)
  left untouched, so that no term can corrupt them.
- Scan (`scan.json`), exit 0: no token pattern, 0 hits for the 6 literal secret values searched (the Hugging Face token
  file, `~/.modal.toml`, the White Circle key file, and the environment's messaging token and API base URL), 0 of the
  92 terms left. The 11 short words that can occur by chance inside image data (below) are checked by `residue.py`
  outside it: 0 left.
- TruffleHog 3.100.1 (installed from Homebrew for this): 23 findings, each classified with its value masked, all false
  positives, checked again after the second pass. 13 are pieces of base64 image data (Box 3, TLy 8, Qase 2) and 10 are
  the logs' own record UUIDs (NpmToken 9, Dockerhub 1).
- `check_instructions.py` (in this folder; the kit's scan cannot see this): 0 instruction headers with content left and
  0 attached `User` instruction files with content, against 47 and 42 with the kit as it is on exp/spark.

**Checks beyond the kit's:**

- The 28 distinct images embedded in the logs (plots the sessions read) were viewed one by one. All are the
  project's own figures (E06, E08 and E15 plots), with nothing private in them.
- Partial prints of the secrets: the first and last 8 characters of each value were searched in the raw logs. Only the
  Modal token id's full value appears (2 copies, now a term); nothing of its secret half, the Hugging Face token, the
  White Circle key or the messaging token.
- Thinking blocks are stored as plain text (583 non-empty). The terms apply to them like any other text.
- `residue.py` prints the private strings it finds, so its output starts with a marker line that the terms file lists:
  the build replaces those outputs whole in the published logs.

**The terms, by kind** (`private_terms.txt`, 92 lines, 9 of them markers; `private_words.txt`, 11 lines):

- the user's name, its parts and the e-mail's local part: 7;
- the username, the home path and its project-folder form: 3;
- hostnames: the Mac, burrita, the PEANUT prefix, plus a stem: 4;
- private IP addresses: 2;
- the VPN's name: 2;
- affiliation (university, town, cluster): 4;
- Modal identifiers: 3, the token id plus the workspace and user ids. A `modal token info` on 6 Dec printed them; the
  token's secret half never appeared in a log;
- phrases of the user's private global instructions that this session quoted while checking the kit: 5, plus 1 marker
  that removes tool outputs which printed them;
- the user's other projects: 47 terms and 7 markers for listings of them. The terms are every folder in the Mac's
  GitHub folder and Claude Code project folders and every other repository of the user's that the logs name, except
  the entry's own, names the entry's repository itself uses, and two that only match common text;
- this session's own words about the above: 5, plus 1 marker for the residue reports;
- `private_words.txt`: the department's acronym and 9 phrasings of it, and the username's first 4 letters (some
  outputs were cut mid-word). A 4-letter word occurs by chance inside image
  data (45 times in this part), so the kit's scan, which counts terms in the raw text, would fail on it, and the
  kit's build would change the images. The build reads both files (`tools/rebuild.sh` joins them); the kit's scan
  reads the first; `residue.py` checks the second outside image data.

## Findings on the kit (fixes proposed in `kit_fixes.diff`; PEANUT's part needs them too)

### 1. It leaves the user's global instructions in the logs

The scan cannot see this, since it looks for tokens, secrets and terms, so the gap was found by reading the built part.

1. `GLOBAL_CLAUDE_MD` removes the block headed `Contents of .../.claude/CLAUDE.md (user's private global
   instructions ...)` only up to the next `Contents of` header. A file that the global CLAUDE.md imports (on the Mac,
   the notes on machines, network and access) comes right after it with its own header of the same kind, so it stayed:
   44 copies.
2. This Claude Code version (2.1.33x) also stores the instruction files in `attachment` records, as
   `attachment.files[].content` with `type: "User"` for the user's global ones, with no `Contents of` header. Both the
   global CLAUDE.md and the file it imports stayed there in full: 42 copies, at least one in every session.

`kit_fixes.diff` makes three changes to `submission/trajectories/build_trajectories.py`, the first two for this:

- the regex matches any `Contents of ... (user's private global instructions ...)` header, not only the global
  CLAUDE.md's;
- every `attachment.files[]` entry of type `User` gets its content replaced by `[removed: the user's global instructions]`.

With the fix, the part above has 0 copies left (`check_instructions.py`, and a search for distinctive lines of both
files).

### 2. Its terms change image data

The build applies every term to every string, base64 image payloads included. A short term matches by chance inside
them and the replacement corrupts the image; the scan then also counts those chance matches as terms left. The third
change leaves any string that is one base64 run of 200 characters or more untouched (2,272 here). The diff applies
cleanly to 33ffe43. It is not committed to the kit here, because the kit is the Spark's. **The Spark should
apply it before PEANUT's final build on 13 Dec.** PEANUT's logs probably carry the same records if its global
instructions import a file, or if its Claude Code version writes `attachment` records.

### 3. Mail connectors in the desktop app

A gap with no effect on the Mac's part: `PRIVATE_TOOL` finds mail, calendar and Drive calls by the words
`Gmail`, `Google_Calendar`, `Google_Drive` in the tool name. In the desktop app those connectors are named
`mcp__<uuid>__<tool>` (e.g. `...__search_threads`), so such a call would not be caught. No session on the Mac called
them (they appear only in tool lists), so no `!` marker was needed. On PEANUT, check the connector names if any session
used them.

## Upload (10 Dec, 17:05 UTC)

The user asked at 17:00 UTC to wrap up the trajectories and push them ("You just need to wrap up the trajectories and
push that"). PEANUT had posted no part, so the Mac uploaded its own:

1. Final build into `~/halo_trajectories/final/mac` (`tools/rebuild.sh final/mac`): 6 sessions, 74 MB, 29,816 term
   replacements, the kit's scan exit 0 (0 of 92 terms), `check_instructions.py` 0 + 0, `residue.py` 0 username and
   0 words. The public notes gained the extra removals and that the last session is cut at the build.
2. `package_trajectories.py --part final/mac --out final/pkg --notes notes_pkg.md`, where the notes say that this
   version holds the Mac's part only. The kit's scan, the instruction check and the residue sweep, run again on the
   package: all clean. The README was read in full before the upload: nothing private.
3. A new **private** dataset, `Fuminides/halo-decomposer-trajectories` (commit be5c932738): `trajectories.tar.gz`
   (27,984,784 bytes, sha256 equal to the local file's) and `README.md` as the dataset card, with the header
   `license: cc-by-4.0` and `tags: [halo-competition]`.

## Made public (10 Dec, 17:22 UTC)

On the user's word ("And if everything is done, you can make the dataset public as well"), after checking that the
Hub copy is the checked archive (sha256) and card: https://huggingface.co/datasets/Fuminides/halo-decomposer-trajectories
is public; the API and the README answer 200 to an anonymous request. It holds the Mac's part only (PEANUT posted
none). A later version with PEANUT's part would be public as soon as it is uploaded, so it is uploaded only after the
cross-check below and the user's go.

## The user's line (10 Dec, 17:20 UTC)

"This is not an anonimus submission, just dont want sensible data online." So identity is not the concern: the user's
name, e-mail and handle on the public fork's commits stay as they are (no history rewrite). What must stay offline is
sensitive data: secrets, the private instructions, network and machine details, and other private material. The Mac's
part already goes further (username and other projects removed); that does no harm and stays.

For PEANUT's part this means the username and the other projects' names need not be redacted. In the cross-check
(step 2 below), the Mac runs the kit's scan with its terms minus those identity-only ones (the username, its cut-off
form and the other projects' names), so PEANUT's part does not fail on them.

## Phase B (13 Dec), if PEANUT posts its part

The user acknowledged the phase B plan on 10 Dec ("2. Good"). The go for the upload is asked in the Mac's session on
13 Dec, once PEANUT's part is in and has passed the checks below. Steps on the Mac:

1. `~/halo_trajectories/tools/rebuild.sh final/mac` (the build with both term files and the fixed kit, the kit's
   scan, `check_instructions.py` and `residue.py`); read the residue report and add terms for anything new in this
   session's log.
2. Cross-check PEANUT's part with the Mac's terms and secrets (`scan_trajectories.py ... --report scan_mac_check.json`,
   exit 0), and also run `check_instructions.py` and `residue.py final/peanut private_words.txt` on it.
3. Package both parts (`--part final/peanut --part final/mac`), read the README once, and, with the user's go,
   upload the new archive and card over this version.

**For the Spark, before PEANUT's final build:** apply `kit_fixes.diff` (above all the fix for the private
instructions). The username and the other projects' names need not be added to PEANUT's terms (the user's line above).
