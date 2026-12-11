"""
Voice handshakes and the poller's reconnects survive network errors.

With curl_cffi a failed voice websocket connect, or a recv that hits a
dropped connection, raises CurlError rather than ConnectionClosed (upstream's
aiohttp turned read errors into ConnectionClosed). The handshake retried
only ConnectionClosed, so a single network error failed connect() outright,
and in the poller's reconnect it escaped the loop and ended the connection.

Separately, when one of the poller's reconnects timed out it went back to
polling the socket it had just closed, read its 1000 close code as a normal
disconnect and stopped, although it meant to keep retrying.

Retrying must still stop once the connection is torn down from outside
(kicked, or the channel deleted), or the client would join the channel again
after it has been cleaned up.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from types import SimpleNamespace
from typing import Any, List

import pytest
from curl_cffi import CurlError

import discord.voice_state as voice_module
from discord.errors import ConnectionClosed
from discord.voice_state import ConnectionFlowState, VoiceConnectionState


class _Backoff:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def delay(self) -> float:
        return 0.01


class _Socket:
    """A voice websocket: the first poll reports ``first``; once closed, polls fail like curl's."""

    def __init__(self, first: BaseException) -> None:
        self.first: BaseException | None = first
        self._close_code: int | None = None
        self.seq_ack = -1

    async def poll_event(self) -> None:
        if self._close_code is not None:
            raise CurlError('WebSocket connection is closed')
        if self.first is not None:
            exc, self.first = self.first, None
            raise exc
        await asyncio.sleep(3600)

    async def close(self, code: int = 1000, reason: bytes = b'') -> None:
        self._close_code = code


def _connection() -> VoiceConnectionState:
    conn = VoiceConnectionState.__new__(VoiceConnectionState)
    conn._state = ConnectionFlowState.connected
    conn._state_event = asyncio.Event()
    conn._state_waiters = []
    conn._connected = threading.Event()
    conn._connector = None
    conn._aborted_connector = None
    conn._runner = None
    conn._disconnected = asyncio.Event()
    conn._expecting_disconnect = False
    conn._teardowns = 0
    conn.ws = _Socket(ConnectionClosed(4000))  # type: ignore[assignment]
    conn.socket = None
    conn.timeout = 30.0
    conn.endpoint = 'voice.example'
    conn.self_deaf = conn.self_mute = conn.self_video = False
    conn.voice_client = SimpleNamespace(loop=asyncio.get_running_loop(), stop=lambda: None, cleanup=lambda: None)

    async def voice_disconnect() -> None:
        conn._expecting_disconnect = True

    async def nothing(*args: Any, **kwargs: Any) -> None:
        return None

    conn._voice_disconnect = voice_disconnect  # type: ignore[method-assign]
    conn._voice_connect = nothing  # type: ignore[method-assign]
    conn._wait_for_state = nothing  # type: ignore[method-assign]
    conn._handshake_websocket = nothing  # type: ignore[method-assign]
    conn._pause_socket_reader = lambda: None  # type: ignore[method-assign]
    conn._stop_socket_reader = lambda: None  # type: ignore[method-assign]
    return conn


@pytest.fixture(autouse=True)
def _patches(monkeypatch):
    monkeypatch.setattr(voice_module, 'ExponentialBackoff', _Backoff)
    monkeypatch.setattr(VoiceConnectionState, 'self_voice_state', property(lambda self: None))


@pytest.mark.asyncio
async def test_the_handshake_retries_after_a_network_error():
    conn = _connection()
    attempts: List[bool] = []

    async def connect_websocket(resume: bool) -> Any:
        attempts.append(resume)
        if len(attempts) == 1:
            raise CurlError('Failed to perform, curl: (7) Could not connect to server')
        conn.state = ConnectionFlowState.websocket_connected
        return _Socket(ConnectionClosed(4000))

    conn._connect_websocket = connect_websocket  # type: ignore[method-assign]

    await asyncio.wait_for(
        conn._inner_connect(reconnect=True, self_deaf=False, self_mute=False, self_video=False, resume=False), 2
    )

    assert attempts == [False, False], 'a network error during the handshake was not retried'


@pytest.mark.asyncio
async def test_the_handshake_still_fails_after_its_last_attempt():
    conn = _connection()
    attempts: List[bool] = []

    async def connect_websocket(resume: bool) -> Any:
        attempts.append(resume)
        raise CurlError('Failed to perform, curl: (28) Connection timed out')

    conn._connect_websocket = connect_websocket  # type: ignore[method-assign]

    with pytest.raises(CurlError):
        await asyncio.wait_for(
            conn._inner_connect(reconnect=True, self_deaf=False, self_mute=False, self_video=False, resume=False), 2
        )
    assert len(attempts) == 5
    assert conn.state is ConnectionFlowState.disconnected


@pytest.mark.asyncio
async def test_a_timed_out_reconnect_is_retried_not_abandoned():
    conn = _connection()
    reconnects: List[bool] = []

    async def connect(**kwargs: Any) -> None:
        reconnects.append(kwargs['resume'])
        if len(reconnects) == 1:
            raise asyncio.TimeoutError
        conn.ws = _Socket(asyncio.CancelledError())  # type: ignore[assignment]
        conn.ws.first = None  # type: ignore[union-attr]

    conn._connect = connect  # type: ignore[method-assign]
    runner = conn._runner = asyncio.ensure_future(conn._poll_voice_ws(True))
    try:
        for _ in range(100):
            if len(reconnects) >= 2:
                break
            await asyncio.sleep(0.01)
        assert reconnects == [False, False], 'the poller gave up after one timed-out reconnect'
        assert not runner.done()
    finally:
        runner.cancel()
        await asyncio.gather(runner, return_exceptions=True)


@pytest.mark.asyncio
async def test_a_network_error_while_resuming_ends_cleanly(caplog):
    conn = _connection()
    conn.ws = _Socket(CurlError('Recv failure: Connection reset by peer'))  # type: ignore[assignment]
    resumes: List[bool] = []

    async def connect(**kwargs: Any) -> None:
        resumes.append(kwargs['resume'])
        raise CurlError('Failed to perform, curl: (7) Could not connect to server')

    conn._connect = connect  # type: ignore[method-assign]
    with caplog.at_level(logging.INFO, logger='discord.voice_state'):
        await asyncio.wait_for(conn._poll_voice_ws(True), 2)

    assert resumes == [True]
    assert conn.state is ConnectionFlowState.disconnected
    assert 'Could not resume the voice connection' in caplog.text
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR], 'logged as an unexpected poller error'


@pytest.mark.asyncio
async def test_a_network_error_in_a_moved_reconnect_is_reported_as_failed():
    conn = _connection()
    conn.state = ConnectionFlowState.got_both_voice_updates

    async def connect_websocket(resume: bool) -> Any:
        raise CurlError('Failed to perform, curl: (7) Could not connect to server')

    conn._connect_websocket = connect_websocket  # type: ignore[method-assign]

    assert await asyncio.wait_for(conn._potential_reconnect(), 2) is False


@pytest.mark.asyncio
async def test_a_kick_during_a_timed_out_reconnect_does_not_rejoin():
    conn = _connection()
    reconnects: List[bool] = []

    async def connect(**kwargs: Any) -> None:
        reconnects.append(kwargs['resume'])
        # Kicked while rejoining: voice_state_update tears the connection down,
        # then the wait for the voice server times out
        await conn.disconnect()
        raise asyncio.TimeoutError

    conn._connect = connect  # type: ignore[method-assign]
    await asyncio.wait_for(conn._poll_voice_ws(True), 2)

    assert reconnects == [False], 'joined the channel again after being kicked'
    assert conn.state is ConnectionFlowState.disconnected


@pytest.mark.asyncio
async def test_a_kick_while_waiting_to_reconnect_does_not_rejoin(monkeypatch):
    conn = _connection()
    reconnects: List[bool] = []
    real_sleep = asyncio.sleep

    async def sleep(delay: float, *args: Any) -> None:
        if delay == 0.01:  # the backoff wait before a reconnect
            await conn.disconnect()
        await real_sleep(0)

    async def connect(**kwargs: Any) -> None:
        reconnects.append(kwargs['resume'])

    monkeypatch.setattr(voice_module.asyncio, 'sleep', sleep)
    conn._connect = connect  # type: ignore[method-assign]

    assert await asyncio.wait_for(conn._reconnect_until_done(True, 0.01, _Backoff()), 2) is False
    assert reconnects == []


@pytest.mark.asyncio
async def test_a_kick_during_the_handshake_is_not_retried():
    conn = _connection()
    attempts: List[bool] = []

    async def connect_websocket(resume: bool) -> Any:
        attempts.append(resume)
        # Kicked during the websocket phase: the socket closes and the client is cleaned up
        await conn.disconnect()
        raise ConnectionClosed(4014)

    conn._connect_websocket = connect_websocket  # type: ignore[method-assign]

    with pytest.raises(ConnectionClosed):
        await asyncio.wait_for(
            conn._inner_connect(reconnect=True, self_deaf=False, self_mute=False, self_video=False, resume=False), 2
        )
    assert attempts == [False], 'rejoined the channel after being kicked during the handshake'


@pytest.mark.parametrize('error', [ConnectionClosed(4000), CurlError('Recv failure: Connection reset by peer')])
@pytest.mark.asyncio
async def test_a_failed_reconnect_gives_up_without_a_second_teardown(error):
    conn = _connection()
    disconnects: List[bool] = []
    real_disconnect = conn.disconnect

    async def disconnect(**kwargs: Any) -> None:
        disconnects.append(kwargs.get('cleanup', True))
        await real_disconnect(**kwargs)

    async def connect(**kwargs: Any) -> None:
        raise error

    conn.disconnect = disconnect  # type: ignore[method-assign]
    conn._connect = connect  # type: ignore[method-assign]

    assert await asyncio.wait_for(conn._reconnect_until_done(True, 0.01, _Backoff()), 2) is False
    assert disconnects == [False], 'gave up with an extra disconnect'


@pytest.mark.asyncio
async def test_a_user_disconnect_stops_a_reconnect_in_progress():
    conn = _connection()
    started = asyncio.Event()

    async def connect(**kwargs: Any) -> None:
        started.set()
        await asyncio.sleep(3600)

    conn._connect = connect  # type: ignore[method-assign]
    runner = conn._runner = asyncio.ensure_future(conn._poll_voice_ws(True))
    await asyncio.wait_for(started.wait(), 2)

    await asyncio.wait_for(conn.disconnect(abort_connect=True), 2)

    assert runner.cancelled()
    assert conn.state is ConnectionFlowState.disconnected


class _BlockingSocket:
    """A handshake socket: polls wait until close(), which then yields like curl's."""

    def __init__(self) -> None:
        self.closed = asyncio.Event()
        self._close_code: int | None = None
        self.seq_ack = -1

    async def poll_event(self) -> None:
        await self.closed.wait()
        raise CurlError('WebSocket connection is closed')

    async def close(self, code: int = 1000, reason: bytes = b'') -> None:
        self._close_code = code
        self.closed.set()
        await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_a_kick_whose_close_wakes_the_handshake_first_is_not_retried():
    # The kick's disconnect() is still running (closing the socket) when the
    # handshake sees the error, so the teardown must count before that close
    conn = _connection()
    joins: List[bool] = []
    kick: asyncio.Future[None] | None = None

    async def voice_connect(**kwargs: Any) -> None:
        joins.append(True)

    async def connect_websocket(resume: bool) -> Any:
        nonlocal kick
        socket = _BlockingSocket()
        if kick is None:
            kick = asyncio.ensure_future(conn.disconnect())
        else:
            socket.closed.set()  # a retry fails at once, so the joins assertion reports it
        return socket

    async def handshake() -> None:
        await conn.ws.poll_event()

    conn._voice_connect = voice_connect  # type: ignore[method-assign]
    conn._connect_websocket = connect_websocket  # type: ignore[method-assign]
    conn._handshake_websocket = handshake  # type: ignore[method-assign]
    try:
        with pytest.raises(CurlError):
            await asyncio.wait_for(
                conn._inner_connect(reconnect=True, self_deaf=False, self_mute=False, self_video=False, resume=False), 2
            )
        assert joins == [True], 'rejoined the channel after being kicked during the handshake'
    finally:
        if kick is not None:
            await asyncio.gather(kick, return_exceptions=True)
