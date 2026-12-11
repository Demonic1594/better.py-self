"""
A user's voice disconnect must stop the websocket poller.

VoiceClient.disconnect() cancelled a running connect() handshake but left the
poller task alone. A poller that was between reconnect attempts (in its
backoff sleep, or mid-way through its own reconnect handshake) carried on
after the user had left: it called _connect() and joined the channel again,
on a client that VoiceClient.cleanup() had already unregistered.
"""

from __future__ import annotations

import asyncio
import threading
from types import SimpleNamespace
from typing import Any, List

import pytest

import discord.voice_state as voice_module
from discord.errors import ConnectionClosed
from discord.voice_state import ConnectionFlowState, VoiceConnectionState


class _Backoff:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def delay(self) -> float:
        return 0.2


class _DroppedSocket:
    """A voice websocket whose next poll reports an unhandled close code."""

    def __init__(self) -> None:
        self.polled = asyncio.Event()

    async def poll_event(self) -> None:
        self.polled.set()
        raise ConnectionClosed(4000)  # not one of the codes the poller handles itself

    async def close(self, code: int = 1000, reason: bytes = b'') -> None:
        return None


def _connection() -> VoiceConnectionState:
    conn = VoiceConnectionState.__new__(VoiceConnectionState)
    conn._teardowns = 0
    conn._state = ConnectionFlowState.connected
    conn._state_event = asyncio.Event()
    conn._state_waiters = []
    conn._connected = threading.Event()
    conn._connector = None
    conn._aborted_connector = None
    conn._runner = None
    conn._disconnected = asyncio.Event()
    conn._expecting_disconnect = False
    conn.ws = _DroppedSocket()  # type: ignore[assignment]
    conn.socket = None
    conn.timeout = 30.0
    conn.self_deaf = conn.self_mute = conn.self_video = False
    conn.voice_client = SimpleNamespace(loop=asyncio.get_running_loop(), stop=lambda: None, cleanup=lambda: None)

    async def nothing(*args: Any, **kwargs: Any) -> None:
        return None

    conn._voice_disconnect = nothing  # type: ignore[method-assign]
    conn._pause_socket_reader = lambda: None  # type: ignore[method-assign]
    conn._stop_socket_reader = lambda: None  # type: ignore[method-assign]
    return conn


@pytest.fixture(autouse=True)
def _patches(monkeypatch):
    monkeypatch.setattr(voice_module, 'ExponentialBackoff', _Backoff)
    monkeypatch.setattr(VoiceConnectionState, 'self_voice_state', property(lambda self: None))


@pytest.mark.asyncio
async def test_disconnect_during_the_reconnect_backoff_stops_the_poller():
    conn = _connection()
    rejoins: List[bool] = []

    async def connect(**kwargs: Any) -> None:
        rejoins.append(kwargs['resume'])

    conn._connect = connect  # type: ignore[method-assign]
    runner = conn._runner = asyncio.ensure_future(conn._poll_voice_ws(True))
    await asyncio.wait_for(conn.ws.polled.wait(), 1)  # type: ignore[union-attr]
    await asyncio.sleep(0.05)  # the poller is now sleeping before its reconnect

    await asyncio.wait_for(conn.disconnect(force=False, abort_connect=True), 1)  # what VoiceClient.disconnect() sends
    await asyncio.sleep(0.4)  # well past the backoff delay

    assert rejoins == [], 'the poller rejoined the channel after the user disconnected'
    assert runner.done()
    assert conn._runner is None, 'a later connect() must be able to start a new poller'


@pytest.mark.asyncio
async def test_disconnect_during_the_pollers_own_reconnect_stops_it():
    conn = _connection()
    started = asyncio.Event()
    finished: List[str] = []
    left: List[str] = []

    async def voice_disconnect() -> None:
        left.append('change_voice_state(channel=None)')

    async def slow_connect(**kwargs: Any) -> None:
        # What _inner_connect does first: rejoin the channel on the main gateway
        conn.state = ConnectionFlowState.set_guild_voice_state
        started.set()
        await asyncio.sleep(3600)  # the reconnect handshake is waiting on Discord
        finished.append('connected')

    conn._connect = slow_connect  # type: ignore[method-assign]
    runner = conn._runner = asyncio.ensure_future(conn._poll_voice_ws(True))
    await asyncio.wait_for(started.wait(), 2)
    conn._voice_disconnect = voice_disconnect  # type: ignore[method-assign]

    await asyncio.wait_for(conn.disconnect(force=False, abort_connect=True), 1)

    assert runner.done(), 'the reconnect handshake was left running'
    assert finished == []
    # Not connected yet, but the reconnect had rejoined the channel: leave it
    assert left == ['change_voice_state(channel=None)'], 'the account was left in the channel'
    assert conn.state is ConnectionFlowState.disconnected


@pytest.mark.asyncio
async def test_the_pollers_own_disconnect_does_not_cancel_it():
    """The poller tears the old connection down itself before it reconnects
    (disconnect(cleanup=False), no abort_connect). That must not stop it."""
    conn = _connection()
    rejoins: List[bool] = []

    async def connect(**kwargs: Any) -> None:
        rejoins.append(kwargs['resume'])
        conn.ws = SimpleNamespace(poll_event=lambda: asyncio.sleep(3600), close=conn.ws.close)  # type: ignore[assignment]

    conn._connect = connect  # type: ignore[method-assign]
    runner = conn._runner = asyncio.ensure_future(conn._poll_voice_ws(True))
    try:
        await asyncio.sleep(0.4)
        assert rejoins == [False], 'the poller should have reconnected after its own teardown'
        assert not runner.done()
    finally:
        runner.cancel()
        await asyncio.gather(runner, return_exceptions=True)
