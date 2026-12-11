"""
Voice RESUME (ported from dolfies/discord.py-self f3301d9).

A voice resume reuses the existing voice session: it must not rejoin the
channel or wait for fresh voice updates, the RESUMED opcode has to hand the
known secret key to the new socket (no SESSION_DESCRIPTION follows it), a
rejected resume must be retried as a fresh identify, and a socket whose
handshake failed must be closed.
"""

from __future__ import annotations

import asyncio
from typing import Any, List

import pytest

import discord.client as client_module
import discord.voice_state as voice_module
from discord.errors import ConnectionClosed
from discord.gateway import DiscordVoiceWebSocket


class FixedBackoff:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def delay(self) -> float:
        return 0.0


def _conn(state=voice_module.ConnectionFlowState.connected):
    conn = voice_module.VoiceConnectionState.__new__(voice_module.VoiceConnectionState)
    conn._teardowns = 0
    conn._state = state
    conn.endpoint = 'voice.example'
    return conn


async def _no_sleep(delay: float) -> None:
    return None


@pytest.mark.asyncio
async def test_resume_skips_rejoining_and_waiting_for_voice_updates(monkeypatch):
    client = client_module.Client()
    await client._async_setup_hook()

    calls: List[str] = []
    resumes: List[bool] = []

    async def voice_connect(self, **kwargs: Any) -> None:
        calls.append('voice_connect')

    async def wait_for_state(self, *args: Any, **kwargs: Any) -> None:
        # The state is still `connected` after a dropped socket, so waiting for
        # both voice updates would never finish
        calls.append('wait_for_state')

    async def connect_websocket(self, resume: bool):
        resumes.append(resume)
        return object()

    async def handshake(self) -> None:
        return None

    monkeypatch.setattr(voice_module, 'ExponentialBackoff', FixedBackoff)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_voice_connect', voice_connect)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_wait_for_state', wait_for_state)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_connect_websocket', connect_websocket)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_handshake_websocket', handshake)

    conn = _conn()
    await conn._inner_connect(reconnect=True, self_deaf=False, self_mute=False, self_video=False, resume=True)

    assert calls == [], 'a resume must reuse the voice session, not rejoin the channel'
    assert resumes == [True]


@pytest.mark.asyncio
async def test_rejected_resume_is_retried_as_a_fresh_identify(monkeypatch):
    client = client_module.Client()
    await client._async_setup_hook()

    calls: List[str] = []
    resumes: List[bool] = []

    async def voice_connect(self, **kwargs: Any) -> None:
        calls.append('voice_connect')

    async def noop(self, *args: Any, **kwargs: Any) -> None:
        return None

    async def connect_websocket(self, resume: bool):
        resumes.append(resume)
        if resume:
            raise ConnectionClosed(4006)  # session no longer valid
        return object()

    monkeypatch.setattr(voice_module, 'ExponentialBackoff', FixedBackoff)
    monkeypatch.setattr(voice_module.asyncio, 'sleep', _no_sleep)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_voice_connect', voice_connect)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_wait_for_state', noop)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_connect_websocket', connect_websocket)
    monkeypatch.setattr(voice_module.VoiceConnectionState, '_handshake_websocket', noop)
    monkeypatch.setattr(voice_module.VoiceConnectionState, 'disconnect', noop)

    conn = _conn()
    await conn._inner_connect(reconnect=True, self_deaf=False, self_mute=False, self_video=False, resume=True)

    assert resumes == [True, False], 'after a rejected RESUME the retry must identify from scratch'
    assert calls == ['voice_connect'], 'the fresh identify rejoins the channel first'


@pytest.mark.asyncio
async def test_resumed_opcode_restores_the_secret_key():
    ws = DiscordVoiceWebSocket.__new__(DiscordVoiceWebSocket)
    ws.secret_key = None
    ws.seq_ack = -1
    ws._keep_alive = None

    class State:
        secret_key = [1, 2, 3]

    ws._connection = State()  # type: ignore[assignment]
    await ws.received_message({'op': DiscordVoiceWebSocket.RESUMED, 'd': None})

    # _handshake_websocket waits for secret_key; without this the resume hangs
    assert ws.secret_key == [1, 2, 3]


class _FakeVoiceSocket:
    def __init__(self) -> None:
        self.closed = False

    async def close(self, code: int = 1000, reason: bytes = b'') -> None:
        self.closed = True


@pytest.mark.asyncio
@pytest.mark.parametrize('resume', [False, True])
async def test_failed_voice_handshake_closes_the_socket(monkeypatch, resume):
    sock = _FakeVoiceSocket()

    class HTTP:
        async def ws_connect(self, url: str) -> _FakeVoiceSocket:
            return sock

    class ClientState:
        http = HTTP()

    class VoiceClient:
        _state = ClientState()
        loop = asyncio.get_running_loop()

    class State:
        endpoint = 'voice.example'
        voice_client = VoiceClient()

    async def boom(self) -> None:
        raise ConnectionError('send failed')

    monkeypatch.setattr(DiscordVoiceWebSocket, 'identify', boom)
    monkeypatch.setattr(DiscordVoiceWebSocket, 'resume', boom)

    with pytest.raises(ConnectionError):
        await DiscordVoiceWebSocket.from_connection_state(State(), resume=resume)  # type: ignore[arg-type]

    assert sock.closed, 'a socket whose handshake failed must not be left open'
