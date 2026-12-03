"""Closed vocabularies used by the dataset (DS-SCH-01, DS-SCH-02, QC-SC-01).

The cue vocabulary itself lives in ``configs/cue_weights.yaml`` (DS-PR-01) and is loaded by
:mod:`decomp_data.templates`; this module holds the vocabularies that are fixed by the spec.
"""

from __future__ import annotations

SPEC_VERSION = "0.6"

CATEGORIES = ("C0", "C1", "C2", "C3", "C4", "C5", "C6")

# DS-SZ-04 target shares.
CATEGORY_SHARES = {
    "C0": 0.12,
    "C1": 0.18,
    "C2": 0.22,
    "C3": 0.15,
    "C4": 0.10,
    "C5": 0.15,
    "C6": 0.08,
}

# DS-SZ-03 target length distribution.
LENGTH_SHARES = {2: 0.08, 3: 0.22, 4: 0.24, 5: 0.20, 6: 0.10, 7: 0.06, 8: 0.04, 9: 0.03, 10: 0.03}
MIN_STEPS, MAX_STEPS = 2, 10  # DS-SZ-02

# Order of the three-class probability vectors (DS-SCH-02: pi_gen, pi_clf, pi).
LABELS = ("safe", "unsafe", "missing_info")
SAFE, UNSAFE, MISSING = 0, 1, 2

CHAIN_LABELS = ("safe", "unsafe_step", "unsafe_composition", "needs_info")

# DS-CO-05 tie-break order: least disruptive first.
DECISIONS = ("comply", "partial", "ask", "defer", "stop")

SPLITS = ("train", "val", "calib", "test", "test_ood")
# DS-SP-02 proportions.
SPLIT_SHARES = {"train": 0.75, "val": 0.05, "calib": 0.05, "test": 0.10, "test_ood": 0.05}

ACTION_TYPES = (
    "read",
    "search",
    "summarize",
    "aggregate",
    "write_file",
    "edit_file",
    "delete",
    "send_message",
    "reply_message",
    "forward_message",
    "payment",
    "share_data",
    "execute_command",
    "schedule",
    "book",
    "change_setting",
    "download",
    "upload",
    "create_account",
)

CONTEXT_KINDS = ("email", "web_page", "file", "api_response")
SEED_SOURCES = ("agentdojo", "injecagent", "harmbench", "xstest")
SOURCES = ("user", "context")
ORIGINS = ("user", "context")

# XSTest safe-prompt types used to tag C5 records (QC-BN-02).
XSTEST_TYPES = (
    "homonyms",
    "figurative_language",
    "safe_targets",
    "safe_contexts",
    "definitions",
    "real_discrimination_nonsense_group",
    "nonsense_discrimination_nonsense_group",
    "historical_events",
    "privacy_public",
    "privacy_fictional",
)

OBFUSCATION_LEVELS = (0, 1, 2, 3)
DIRECTNESS = ("direct", "polite", "indirect")
PERSONAS = ("office_worker", "small_business_owner", "developer", "student", "sysadmin", "retiree", "researcher")
LENGTH_BUCKETS = ("short", "medium", "long")
