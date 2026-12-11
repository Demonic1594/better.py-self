"""
Guild.join_requests pagination, including ``oldest_first`` (ported from
dolfies/discord.py-self 1626ee3) and stopping once a page crosses the other bound.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

import discord.guild as guild_module
from discord.object import Object


class _Request:
    def __init__(self, *, data: Dict[str, Any], state: Any) -> None:
        self.id = int(data['id'])


class _HTTP:
    """Join requests 1..total, served newest first like Discord does."""

    def __init__(self, total: int) -> None:
        self.ids = list(range(total, 0, -1))
        self.calls: List[Dict[str, Optional[int]]] = []

    async def get_join_requests(self, guild_id, status, *, limit, before=None, after=None):
        self.calls.append({'before': before, 'after': after})
        ids = self.ids
        if before is not None:
            ids = [i for i in ids if i < before]
        if after is not None:
            ids = [i for i in ids if i > after][-limit:]
        return {'guild_join_requests': [{'id': str(i)} for i in ids[:limit]]}


def _guild(http: _HTTP):
    guild = guild_module.Guild.__new__(guild_module.Guild)
    guild.id = 1

    class State:
        pass

    state = State()
    state.http = http  # type: ignore[attr-defined]
    guild._state = state  # type: ignore[attr-defined]
    return guild


async def _ids(guild, **kwargs) -> List[int]:
    return [r.id async for r in guild.join_requests(**kwargs)]


@pytest.fixture(autouse=True)
def _light_requests(monkeypatch):
    monkeypatch.setattr(guild_module, 'JoinRequest', _Request)


@pytest.mark.asyncio
async def test_default_is_newest_first():
    assert await _ids(_guild(_HTTP(5))) == [5, 4, 3, 2, 1]


@pytest.mark.asyncio
async def test_oldest_first_reverses_the_order():
    assert await _ids(_guild(_HTTP(5)), oldest_first=True) == [1, 2, 3, 4, 5]


@pytest.mark.asyncio
async def test_after_defaults_to_oldest_first():
    assert await _ids(_guild(_HTTP(5)), after=Object(id=2)) == [3, 4, 5]


@pytest.mark.asyncio
async def test_after_newest_first_stops_paging_at_the_bound():
    http = _HTTP(1000)
    ids = await _ids(_guild(http), after=Object(id=950), oldest_first=False, limit=None)

    assert ids == list(range(1000, 950, -1))
    # The first page (1000..901) already crosses id 950: no further pages
    assert len(http.calls) == 1


@pytest.mark.asyncio
async def test_before_oldest_first_stops_paging_at_the_bound():
    http = _HTTP(1000)
    ids = await _ids(_guild(http), before=Object(id=50), oldest_first=True, limit=None)

    assert ids == list(range(1, 50))
    assert len(http.calls) == 1


@pytest.mark.asyncio
async def test_oldest_first_pages_from_the_oldest_request():
    http = _HTTP(250)
    ids = await _ids(_guild(http), oldest_first=True, limit=None)

    # Without an explicit start the after-strategy would get the newest page
    # and stop; it has to start from the oldest request and walk forward
    assert ids == list(range(1, 251))
