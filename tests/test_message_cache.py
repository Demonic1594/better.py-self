"""
The message cache keyed by id.

Deleting a message scanned the cache deque with ``Message.__eq__`` on every
older entry, and a message added twice (THREAD_LIST_SYNC's
``most_recent_messages``, ``Call.fetch_message``) left a second copy behind
that a delete didn't remove, so the deleted message stayed in
``Client.cached_messages``.
"""

from __future__ import annotations

import pytest

import discord

from test_optimizations_pipeline import env, msg_payload  # noqa: F401 (fixture)


@pytest.mark.asyncio
async def test_a_message_cached_twice_is_gone_after_its_delete(env):  # noqa: F811
    client, state, guild, channel = await env()
    state.parse_message_create(msg_payload(1000, 7001))
    # The same message again, as THREAD_LIST_SYNC or Call.fetch_message add it
    state._add_message_to_cache(discord.Message(channel=channel, data=msg_payload(1000, 7001), state=state))
    assert [m.id for m in client.cached_messages] == [1000], 'one entry per message id'

    state.parse_message_delete({'id': '1000', 'channel_id': '500', 'guild_id': '100'})

    assert state._get_message(1000) is None
    assert [m.id for m in client.cached_messages] == [], 'the deleted message is still cached'


@pytest.mark.asyncio
async def test_deleting_a_message_does_not_compare_every_cached_message(env, monkeypatch):  # noqa: F811
    client, state, guild, channel = await env()
    for i in range(200):
        state.parse_message_create(msg_payload(2000 + i, 7001))

    compared = []
    original_eq = discord.Message.__eq__

    def counting_eq(self, other):
        compared.append(self.id)
        return original_eq(self, other)

    monkeypatch.setattr(discord.Message, '__eq__', counting_eq)
    state.parse_message_delete({'id': str(2000 + 150), 'channel_id': '500', 'guild_id': '100'})

    assert compared == [], f'the delete compared {len(compared)} cached messages'
    assert state._get_message(2150) is None
    assert len(client.cached_messages) == 199


@pytest.mark.asyncio
async def test_forwarded_snapshot_finds_its_cached_message(env):  # noqa: F811
    client, state, guild, channel = await env()
    state.parse_message_create(msg_payload(3000, 7001))
    original = state._get_message(3000)
    snapshot = discord.message.MessageSnapshot.__new__(discord.message.MessageSnapshot)
    snapshot._state = state
    snapshot.id = 3000
    assert snapshot.cached_message is original


class _M:
    def __init__(self, id: int) -> None:
        self.id = id


def test_cache_keeps_order_cap_and_one_entry_per_id():
    # Imported here so the regression tests above fail on the old code by
    # their assertions, not at collection
    from discord.state import _MessageCache

    cache = _MessageCache(maxlen=3)
    first, second, third, fourth = (_M(i) for i in range(4))
    for message in (first, second, third):
        cache.append(message)  # type: ignore[arg-type]
    assert [m.id for m in cache] == [0, 1, 2]
    assert [m.id for m in reversed(cache)] == [2, 1, 0]

    newer_first = _M(0)
    cache.append(newer_first)  # type: ignore[arg-type]
    assert [m.id for m in cache] == [1, 2, 0], 're-adding an id makes the new copy the newest entry'
    assert cache.get(0) is newer_first

    cache.append(fourth)  # type: ignore[arg-type]
    assert [m.id for m in cache] == [2, 0, 3], 'the oldest entry is evicted at the cap'
    assert len(cache) == 3 and cache.get(1) is None

    cache.discard(first)  # type: ignore[arg-type]  # a stale copy of id 0
    assert cache.get(0) is newer_first, 'a stale copy must not delete the entry that replaced it'
    cache.discard(newer_first)  # type: ignore[arg-type]
    assert [m.id for m in cache] == [2, 3]
    cache.clear()
    assert not cache and len(cache) == 0
