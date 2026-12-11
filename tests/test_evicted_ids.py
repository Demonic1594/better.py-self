"""
_EvictedIds merging.

Every ninth eviction batch merged all runs into one, rewriting the whole set
(quadratic overall, pauses of up to 0.3 s at a million ids). Runs are now
merged size-tiered: a small batch rewrites only the small runs, and the
largest run is rewritten only once the set has grown by about half.
"""

from __future__ import annotations

import random

from discord.guild import _EvictedIds


def test_small_batches_do_not_rewrite_the_large_run():
    ids = _EvictedIds()
    ids.add_many(range(1 << 40, (1 << 40) + 100_000))
    large = ids._runs[0]

    for batch in range(20):  # more than MAX_RUNS + 1 small batches
        ids.add_many(range(batch * 100, batch * 100 + 100))

    assert ids._runs[0] is large, 'a 100-id batch rewrote the 100,000-id run'
    assert len(ids) == 102_000
    assert len(ids._runs) <= _EvictedIds.MAX_RUNS


def _assert_tiered(ids: _EvictedIds) -> None:
    sizes = [len(run) for run in ids._runs]
    assert len(sizes) <= _EvictedIds.MAX_RUNS
    for larger, smaller in zip(sizes, sizes[1:]):
        assert larger > smaller * _EvictedIds.MERGE_RATIO, sizes
    for run in ids._runs:
        assert list(run) == sorted(run)


def test_runs_stay_size_tiered():
    ids = _EvictedIds()
    for batch in range(300):
        ids.add_many(range(batch * 500, batch * 500 + 500))
    assert len(ids) == 150_000
    _assert_tiered(ids)


def test_shrinking_batches_stay_tiered_and_cheap(monkeypatch):
    # Batches that shrink over time (the global rebalancer's excess drops):
    # folding the two newest runs at the run cap without re-checking left a
    # large newest run that every later small batch rewrote again
    rewritten = []
    merge = _EvictedIds._merge

    def counting_merge(self, first, second):
        rewritten.append(len(first) + len(second))
        return merge(self, first, second)

    monkeypatch.setattr(_EvictedIds, '_merge', counting_merge)
    ids = _EvictedIds()
    start = 0
    for size in [2**k * 200 for k in range(9, 1, -1)] + [50] * 2000:
        ids.add_many(range(start, start + size))
        start += size
        _assert_tiered(ids)

    assert len(ids) == start
    # Quadratic behaviour rewrote ~100x the set; size-tiered stays a few times it
    assert sum(rewritten) < 20 * start, f'{sum(rewritten) / start:.0f} rewrites per id'


def test_large_merges_stream_and_stay_exact():
    # Past SORTED_MERGE_LIMIT the merge goes through heapq.merge
    ids = _EvictedIds()
    half = _EvictedIds.SORTED_MERGE_LIMIT
    ids.add_many(range(0, 2 * half, 2))
    ids.add_many(range(1, 2 * half, 2))
    assert len(ids._runs) == 1
    assert list(ids._runs[0]) == list(range(2 * half))


def test_matches_a_set_under_random_adds_and_discards():
    rng = random.Random(1594)
    ids = _EvictedIds()
    model = set()
    for _ in range(200):
        if model and rng.random() < 0.3:
            for value in rng.sample(sorted(model), min(len(model), rng.randint(1, 20))):
                ids.discard(value)
                model.discard(value)
        else:
            batch = [rng.randrange(1 << 64) for _ in range(rng.randint(1, 200))]
            batch += rng.sample(sorted(model), min(len(model), 5))  # some already present
            ids.add_many(batch)
            model.update(batch)
        assert len(ids) == len(model)
    for value in rng.sample(sorted(model), 500):
        assert value in ids
    for _ in range(500):
        value = rng.randrange(1 << 64)
        assert (value in ids) == (value in model)
    assert len(ids._runs) <= _EvictedIds.MAX_RUNS
