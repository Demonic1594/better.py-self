"""
A global rate limit cooldown from before a client restart must not reopen
the new global gate.

_startup() replaces the global gate and resets its holder count. A request
that was sleeping out a global 429 across the restart still decremented the
new count and set the new gate when it woke, so a cooldown that began after
the restart ended early and requests went out while Discord still had the
account globally rate limited. The scheduled release used by
_engage_global_cooldown already checked the generation; the in-request
release did not.

Requests already waiting on the old gate when it was replaced were never
woken: nothing sets a gate once _startup() has replaced it.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

import discord.http as http_module
from discord.http import Route
from discord.utils import MISSING

from test_rate_limit_behavior import FakeResponse, FakeSession, make_http


def _global_429(retry_after: float) -> FakeResponse:
    body = ('{"retry_after": %s, "global": true}' % retry_after).encode()
    return FakeResponse(429, body, headers={'content-type': 'application/json', 'Via': '1.1 google'})


def _restart(http) -> None:
    # The global gate part of _startup() (the rest replaces the fake session)
    http._reset_global_gate()


@pytest.mark.asyncio
async def test_a_cooldown_from_before_a_restart_does_not_reopen_the_new_gate():
    http = make_http([(_global_429(0.3), 0), (_global_429(2.0), 0), (FakeResponse(200), 0), (FakeResponse(200), 0)])
    old = asyncio.create_task(http.request(Route('GET', '/old')))
    new = None
    try:
        await asyncio.sleep(0.05)  # /old is sleeping out its global 429
        _restart(http)
        new = asyncio.create_task(http.request(Route('GET', '/new')))
        await asyncio.sleep(0.05)  # /new hit a 2 s global 429 after the restart
        assert not http._global_over.is_set()

        await asyncio.sleep(0.5)  # /old's own cooldown is over

        assert not http._global_over.is_set(), "the old request's cooldown reopened the new global gate"
        assert http._global_holders == 1
        sent = [url.rsplit('/', 1)[-1] for _, url, _ in http._HTTPClient__session.requests]
        assert sent == ['old', 'new'], 'a request went out during the global cooldown'
        assert not old.done(), '/old waits for the new cooldown to end'
    finally:
        for task in (old, new):
            if task is not None:
                task.cancel()
        await asyncio.gather(old, *([new] if new else []), return_exceptions=True)


@pytest.mark.asyncio
async def test_a_cancelled_global_wait_still_reopens_the_gate():
    http = make_http([(_global_429(5.0), 0)])
    task = asyncio.create_task(http.request(Route('GET', '/a')))
    await asyncio.sleep(0.05)
    assert not http._global_over.is_set()

    task.cancel()
    await asyncio.gather(task, return_exceptions=True)

    assert http._global_over.is_set(), 'a cancelled request left the global gate closed'
    assert http._global_holders == 0


@pytest.mark.asyncio
async def test_overlapping_global_cooldowns_reopen_only_after_the_longest():
    http = make_http([(_global_429(0.2), 0), (_global_429(0.6), 0), (FakeResponse(200), 0), (FakeResponse(200), 0)])
    first = asyncio.create_task(http.request(Route('GET', '/a')))
    await asyncio.sleep(0.02)
    second = asyncio.create_task(http.request(Route('GET', '/b')))
    try:
        await asyncio.sleep(0.4)  # the 0.2 s cooldown is over, the 0.6 s one is not
        assert not http._global_over.is_set()
        await asyncio.wait_for(asyncio.gather(first, second), 2)
        assert http._global_over.is_set()
        assert http._global_holders == 0
    finally:
        for task in (first, second):
            task.cancel()
        await asyncio.gather(first, second, return_exceptions=True)


@pytest.mark.asyncio
async def test_requests_waiting_on_the_gate_across_a_restart_are_not_stranded(monkeypatch):
    http = make_http([])
    http._hold_global_cooldown(60.0)  # a global cooldown from before the restart
    waiting = asyncio.create_task(http.request(Route('GET', '/waiting')))
    try:
        await asyncio.sleep(0.05)
        assert not waiting.done()  # parked on the closed gate

        # Client.close() + clear(): no session until the next startup
        http._HTTPClient__session = MISSING
        http._started = False
        new_session = FakeSession([(FakeResponse(200), 0)])
        monkeypatch.setattr(http_module.requests, 'AsyncSession', lambda **kwargs: new_session)

        async def headers_context():
            await asyncio.sleep(0.05)  # fetches from the info API
            return http.headers

        http.client = SimpleNamespace(headers_context=headers_context)
        http.headers.impersonate = 'chrome'
        await http.startup()

        await asyncio.wait_for(waiting, 2)
        assert [url.rsplit('/', 1)[-1] for _, url, _ in new_session.requests] == ['waiting']
    finally:
        if not waiting.done():
            waiting.cancel()
        await asyncio.gather(waiting, return_exceptions=True)


@pytest.mark.asyncio
async def test_requests_woken_by_a_failed_restart_start_the_client_themselves(monkeypatch):
    http = make_http([])
    http._hold_global_cooldown(60.0)  # a global cooldown from before the restart
    waiting = asyncio.create_task(http.request(Route('GET', '/waiting')))
    try:
        await asyncio.sleep(0.05)
        assert not waiting.done()  # parked on the closed gate

        http._HTTPClient__session = MISSING
        http._started = False
        new_session = FakeSession([(FakeResponse(200), 0)])
        monkeypatch.setattr(http_module.requests, 'AsyncSession', lambda **kwargs: new_session)

        calls = 0

        async def headers_context():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0)
            if calls == 1:
                raise RuntimeError('info API unavailable')
            return http.headers

        http.client = SimpleNamespace(headers_context=headers_context)
        http.headers.impersonate = 'chrome'
        with pytest.raises(RuntimeError):
            await http.startup()  # the restart fails, but still wakes the waiter

        # The waiter must not touch the missing session: it starts the client again
        await asyncio.wait_for(waiting, 2)
        assert calls == 2
        assert [url.rsplit('/', 1)[-1] for _, url, _ in new_session.requests] == ['waiting']
    finally:
        if not waiting.done():
            waiting.cancel()
        await asyncio.gather(waiting, return_exceptions=True)


@pytest.mark.asyncio
async def test_a_retry_woken_by_a_failed_restart_starts_the_client_itself(monkeypatch):
    # The same, for the gate wait before each retry (inside the bucket lock)
    http = make_http([(_global_429(0.2), 0)])
    request = asyncio.create_task(http.request(Route('GET', '/retried')))
    try:
        await asyncio.sleep(0.05)  # /retried is sleeping out its own global 429
        http._hold_global_cooldown(60.0)  # another global cooldown begins meanwhile
        await asyncio.sleep(0.3)
        assert not request.done()  # its retry is parked on the closed gate

        http._HTTPClient__session = MISSING
        http._started = False
        new_session = FakeSession([(FakeResponse(200), 0)])
        monkeypatch.setattr(http_module.requests, 'AsyncSession', lambda **kwargs: new_session)

        calls = 0

        async def headers_context():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0)
            if calls == 1:
                raise RuntimeError('info API unavailable')
            return http.headers

        http.client = SimpleNamespace(headers_context=headers_context)
        http.headers.impersonate = 'chrome'
        with pytest.raises(RuntimeError):
            await http.startup()

        await asyncio.wait_for(request, 2)
        assert calls == 2
        assert [url.rsplit('/', 1)[-1] for _, url, _ in new_session.requests] == ['retried']
    finally:
        if not request.done():
            request.cancel()
        await asyncio.gather(request, return_exceptions=True)
