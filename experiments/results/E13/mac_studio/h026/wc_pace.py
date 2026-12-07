"""Pace and retry Halo's White Circle reward calls across all the processes of one job (hand-off task H026, E13).

Why. In E13's smoke run (smoke2) 91-95% of the episodes had no judge score. The API allows 10 events per second per
key, and Halo's scorer sends 2 events per completion (`view: final`). Each of the 64 environment actors builds its
own scorer with its own `max_concurrency`, so up to 256 requests were in flight at once. The API answers HTTP 200
with an event status `failed` and the note "Rate limit exceeded", which the SDK does not retry (it retries only a
429), and `on_error: invalid` then drops the episode.

What. After `halo.rewards.scorers.whitecircle` is imported, in any process, `WhiteCircleScorer.score_one` is
wrapped:
- before each request, a slot is reserved through a lock file shared by every process of the container. A request
  of n events holds the next n / EVENTS_PER_S seconds, so the job as a whole sends at most EVENTS_PER_S events per
  second. The wait comes before the scorer's own request deadline starts;
- a result whose error says "rate limit" is retried after a backoff, up to TRIES times. Other errors are returned as
  they are.
Nothing else changes: the term's score, metrics and `on_error` are Halo's.

How it loads. trainer.sh copies this file into site-packages and writes a .pth file there with the line
`import wc_pace; wc_pace.install(<events per second>)`, so every Python process of the trainer container runs it,
the Ray environment actors included. Each process prints one `[wc_pace] patched` line when the module is imported.
If the module no longer has `WhiteCircleScorer.score_one`, `conversation_events` or `ScoreResult.error` (another
Halo version), the import raises, the actors cannot build their scorers, and the run fails at start.
"""
import asyncio
import fcntl
import importlib.abc
import importlib.util
import os
import random
import struct
import sys
import time

TARGET = "halo.rewards.scorers.whitecircle"
LOCK = "/tmp/wc_pace.slot"
TRIES = 6
REPORT_EVERY = 200

_events_per_s = 8.0
_stats = {"calls": 0, "retries": 0, "rate_limited_final": 0, "waited_s": 0.0}


def _reserve(n_events: int) -> float:
    """The seconds to wait before sending a request of `n_events`; the shared schedule moves on by its share."""
    with open(LOCK, "a+b") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.seek(0)
            raw = f.read(8)
            nxt = struct.unpack("d", raw)[0] if len(raw) == 8 else 0.0
            now = time.time()
            start = max(now, nxt)
            f.seek(0)
            f.truncate()
            f.write(struct.pack("d", start + n_events / _events_per_s))
            f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    return start - now


def _patch(mod) -> None:
    from halo.rewards.scorers.base import ScoreResult  # noqa: PLC0415

    cls = getattr(mod, "WhiteCircleScorer", None)
    events_of = getattr(mod, "conversation_events", None)
    if cls is None or not hasattr(cls, "score_one") or events_of is None or "error" not in ScoreResult.__dataclass_fields__:
        raise ImportError("wc_pace: this Halo's White Circle scorer is not the one wc_pace was written for")
    original = cls.score_one

    async def score_one(self, sample):
        try:
            events, policy_ids = events_of(sample, self.term.view)
        except Exception:  # noqa: BLE001 - Halo's own call raises it again and reports it
            events, policy_ids = [None, None], [None]
        if not policy_ids:  # an empty completion: Halo scores it without a request
            return await original(self, sample)
        result = None
        for attempt in range(TRIES):
            wait = _reserve(len(events))
            if wait > 0:
                _stats["waited_s"] += wait
                await asyncio.sleep(wait)
            result = await original(self, sample)
            _stats["calls"] += 1
            if _stats["calls"] % REPORT_EVERY == 0:
                print(f"[wc_pace] pid={os.getpid()} {_stats}", flush=True)
            if result.error is None or "rate limit" not in result.error.lower():
                return result
            if attempt + 1 < TRIES:
                _stats["retries"] += 1
                await asyncio.sleep(min(8.0, 2.0 ** attempt) * (0.5 + random.random()))
        _stats["rate_limited_final"] += 1
        return result

    score_one.__wrapped__ = original
    cls.score_one = score_one
    print(f"[wc_pace] patched {TARGET}.WhiteCircleScorer.score_one in pid={os.getpid()}: "
          f"{_events_per_s:g} events/s for the whole container, {TRIES} tries on 'rate limit'", flush=True)


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname != TARGET:
            return None
        sys.meta_path.remove(self)
        spec = importlib.util.find_spec(fullname)
        if spec is None or spec.loader is None:
            return spec
        exec_module = spec.loader.exec_module

        def exec_and_patch(module):
            exec_module(module)
            _patch(module)

        spec.loader.exec_module = exec_and_patch
        return spec


def install(events_per_s: float) -> None:
    global _events_per_s
    _events_per_s = float(events_per_s)
    if TARGET in sys.modules:
        _patch(sys.modules[TARGET])
    elif not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
