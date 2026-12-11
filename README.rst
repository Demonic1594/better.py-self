better.py-self
================

A heavily optimized, memory-bounded, and hardened fork of `discord.py-self
<https://github.com/dolfies/discord.py-self>`_ — a modern, easy-to-use,
feature-rich, and async-ready API wrapper for Discord's user API written in
Python.

| **Note:**
| Automating user accounts is against the Discord ToS. This library is a proof of concept and I cannot recommend using it. Do so at your own risk.
|

| **Credits:**

- `Demonic1594 <https://github.com/Demonic1594>`_ for this fork's optimization, hardening, and tooling work.
- `dolfies <https://github.com/dolfies>`_ for discord.py-self, which this fork carries forward.
- `Rapptz <https://github.com/Rapptz>`_ for the original library the above is based on. Without it, none of this would exist.

What This Fork Adds
--------------------

Everything below is measured, documented, and locked in by CI on Python
3.10–3.14 (see `docs/cache_tuning.rst
<https://github.com/Demonic1594/better.py-self/blob/master/docs/cache_tuning.rst>`_
for the full tuning guide):

**Performance**

- O(1) message cache lookups (was O(n) scans), no-op suppression for
  member/thread/presence updates (the hottest gateway path runs 4.4x faster
  with zero phantom dispatches), lazy ``MESSAGE_UPDATE`` parsing when nobody
  is listening, cached HTTP route keys/header templates, precompiled
  regular expressions, ``gc.freeze`` after READY
- Importing the library no longer loads ``aiohttp`` — it loads on demand

**Memory**

- Every cache is capped and configurable with LRU eviction:
  ``max_member_cache``, ``max_total_member_cache``, ``max_thread_cache``,
  ``max_total_thread_cache``, ``max_guild_presence_cache``,
  ``max_presence_cache``. You, voice members, joined threads, and active
  members are never evicted; evicted data is re-fetchable and re-warmed
  automatically from live traffic
- A 150k-member account drops from ~100 MB of growing caches to ~38 MB with
  a hard ceiling

**Observability**

- ``Client.cache_stats()`` — live snapshot of every cache's size, caps,
  eviction counters, ``get_member`` hit/miss ratios, per-guild breakdown,
  dispatch backlog, and event loop lag
- ``on_dispatch_backlog`` — slow event handlers become visible instead of
  silently accumulating queued events
- ``Client.http_route_latencies()`` — per-route latency EWMA, the correct
  congestion signal for user accounts (Discord queues sends server-side
  instead of returning 429s; rate headers are never served)
- ``Client.http_throttle_events()`` + ``on_http_throttle`` — every
  wire-level 429 the library absorbed internally (sleep + retry) is
  recorded per route and pushed as an event, so real throttle pressure is
  visible without instrumenting the HTTP session
- ``Client.http_retry_events()`` — the same for requests retried after a
  5xx or a connection error (each retry is also logged), so a slow request
  with no 429 behind it can be explained
- ``examples/lane_governor.py`` — a drop-in pacing governor implementing
  the validated three-lane recipe (serialized account-global
  send/react/click lanes, x2 backoff, bounded probe-down, shared-scope
  pauses, EWMA congestion watch)

**Fast restarts**

- Opt-in cache persistence (``persistence_path``): caches are snapshotted
  to disk on ready/close (owner-only permissions, atomic writes,
  size-capped decompression) and replayed on startup — restarts go from
  seconds of member re-scraping to a ~75 ms warm replay (the replay covers
  the READY-time member set; members who joined or left while offline are
  not reconciled, so the replayed member set can be stale until live
  traffic or an explicit fetch refreshes it)

**Rate-limit correctness for user accounts**

- Shared-scope 429s (``x-ratelimit-scope: shared`` — the account-wide
  reaction bucket) now gate all routes via the global lock, not just the
  route that tripped

**Robustness**

- Runtime-audited against hostile input: 2,000+ mutated gateway payloads,
  ReDoS-class regex floods, zlib bombs, hostile persistence snapshots,
  resource-exhaustion storms — no hangs, no base-exception leaks, bounded
  memory (11 abuse-driven defect fixes, each regression-gated)
- The gateway recovers on its own. A 5xx on the resume URL falls back to the
  default gateway, a receive timeout closes the stalled socket before
  reconnecting, a ``HELLO`` or ``READY`` missing its fields triggers a
  reconnect instead of stopping the client, and a duplicate
  ``GUILD_MEMBER_ADD`` is ignored
- A full-codebase audit against both upstreams (November 2026) fixed dozens
  of bugs, many of them still present in discord.py-self or discord.py, each with
  a regression test. The report, with what was left and why, is
  `docs/audit_2026-11.md <docs/audit_2026-11.md>`_

**Credentials stay out of logs**

- DEBUG logging redacts the known credential fields (tokens, passwords,
  emails, phone numbers, billing details, voice keys and other secrets) in gateway events, HTTP
  bodies and voice payloads. Webhook and interaction tokens are masked in
  logged URLs and rate-limit keys. The live tests found no token fragment in
  about 50 MB of DEBUG logs. Redaction works on a fixed list of key names, so
  still treat DEBUG logs as sensitive.

**New in v2.3.6**

- This branch's first release under its own distribution name,
  ``better.py-self`` (tag ``better-py-self-v2.3.6``). Uninstall
  ``discord.py-self`` before installing it; see Installing below.
- Voice is more reliable: a voice RESUME now completes (merged from
  dolfies/discord.py-self), network errors during the voice handshake are
  retried, the automatic reconnect keeps trying with backoff, and a disconnect
  or kick is final instead of rejoining the channel.
- Global rate limits stay correct when the client is closed and logged in
  again, and requests that were waiting on one are sent once it restarts.
- Deleting a message from the cache is constant time and duplicate cache
  entries are gone. A guild that has evicted a million members spends about 5
  seconds tracking their ids instead of 35 (or 150 in the worst case).
- ``Guild.join_requests()`` takes ``oldest_first``, and with ``after`` yields
  the oldest request first.

**New in v2.3.5**

- The advertised Chrome version matches the TLS fingerprint: the default
  client used to put the latest Chrome (159) in the user agent and client hints
  over curl_cffi's older Chrome profile (152). Contexts with a given version use
  the closest profile.
- Hand-built ``HeadersContext`` objects are more consistent: iOS sends Safari's
  headers, Android uses the closest Android profile, and a user agent that
  contradicts the context's platform or version logs a warning.
- The API reference is published at
  https://demonic1594.github.io/better.py-self/ with a new landing page,
  guides and a phone-friendly layout.

**New in v2.3.4**

- The last attempt of a request now fails at once on a 429, a deferral or a
  transient 5xx, instead of sleeping first (about 9 seconds after a 5xx).
- ``ForumChannel.create_tag`` finds the new tag instead of assuming it is last,
  ``Role.edit(position=...)`` validates before moving the role, and passing
  file contents to ``discord.File`` as bytes gives an error that says to use
  ``io.BytesIO``.
- The wiki was rewritten in depth (29 pages, with recipes, version quirks and
  troubleshooting by symptom), and several docs and docstrings were corrected.

**New in v2.3.3**

- A full audit of the library against discord.py-self and discord.py, with
  every fix covered by a regression test (see the changelog and
  ``docs/audit_2026-11.md``).
- ``on_raw_typing`` (opt in with ``enable_raw_typing=True``) and
  ``on_raw_thread_update``, ported from Rapptz/discord.py: typing and thread
  updates even when the channel, user or thread isn't cached.
- Values the library can't use (a local Spotify file's URL, an unknown activity
  type, an unreadable theme color, a member update missing a field) are
  skipped with a clear warning instead of failing.

**New in v2.3.2** (ported from Rapptz/discord.py and adapted to user accounts)

- **Soundboard:**

  - Request guilds' sounds over the gateway, as the official client does
    (``Client.request_soundboard_sounds``), then create, edit, delete and play
    them (``VoiceChannel.send_sound``).
  - Soundboard events and audit-log actions, and a ``SoundboardSoundConverter``
    for ``ext.commands``.
  - Several bugs that Rapptz's version still has are fixed here: unhashable
    sounds, audit-log entries that crash on a missing target or lose a custom
    emoji's ID, and emoji edits that don't clear the previous emoji.

- **Voice channel effects:** ``on_voice_channel_effect`` for emoji and sound
  effects, in guilds and in DM and group calls
- **Interaction metadata:** ``Message.interaction_metadata`` says which command,
  button or modal produced an app's message, and who used it.
- **Raw presences:** ``on_raw_presence_update`` (opt in with
  ``enable_raw_presences=True``) also fires for members the cache doesn't hold.
- **Voice state:** ``Member.fetch_voice()``. Discord serves this endpoint to bot
  accounts only, so on a user account it returns the cached voice state.

See the `changelog
<https://github.com/Demonic1594/better.py-self/blob/master/docs/whats_new.rst>`_
for everything in each release, and the `roadmap
<https://github.com/Demonic1594/better.py-self/blob/master/docs/roadmap.rst>`_
for what is planned next.

Key Features
-------------

- Modern Pythonic API using ``async`` and ``await``.
- Proper rate limit handling (including user-account quirks; see above).
- Optimised in both speed and memory — measured and CI-gated.
- Mostly compatible with the upstream ``discord.py`` (see the
  `upstream syncing guide
  <https://github.com/Demonic1594/better.py-self/blob/master/docs/upstream_syncing.rst>`_
  for how merges are handled).
- Prevents user account automation detection.
- Implements vast amounts of the user account-specific API. For a non-exhaustive list:

  * Sessions
  * Read states
  * Connections
  * Relationships
  * Experiments
  * Protobuf user settings
  * Application/team management
  * Store/SKUs/entitlements
  * Billing (e.g. subscriptions, payments, boosts, promotions, etc.)
  * Interactions (slash commands, buttons, etc.)

Installing
----------

**Python 3.10 or higher is required.**

This fork is not published to PyPI. Install it from this branch of the
repository, or from the `better-py-self-v2.3.6 release
<https://github.com/Demonic1594/better.py-self/releases/tag/better-py-self-v2.3.6>`_
wheel:

.. code:: sh

    # From the repository (the better-py-self branch)
    python3 -m pip install -U git+https://github.com/Demonic1594/better.py-self.git@better-py-self

    # From the release wheel
    python3 -m pip install -U https://github.com/Demonic1594/better.py-self/releases/download/better-py-self-v2.3.6/better_py_self-2.3.6-py3-none-any.whl

The distribution is named ``better.py-self``; you still ``import discord``.
Only this branch and its ``better-py-self-vX.Y.Z`` releases use that name: the
fork's ``master`` branch and its ``vX.Y.Z`` releases keep upstream's name,
``discord.py-self``. If discord.py-self is installed (upstream, or this fork's
``master`` or a ``vX.Y.Z`` release), uninstall it first with
``python3 -m pip uninstall discord.py-self``. Both install the same ``discord``
package, so pip would keep both, and uninstalling either one later deletes the
files the other needs. ``python3 -m discord -v`` warns when both are
installed, and labels the library ``discord.py-self`` instead of
``better.py-self`` when the files on disk are upstream's (or from this fork's
``master`` or a ``vX.Y.Z`` release). A package that depends on ``discord.py-self`` pulls upstream from
PyPI over this fork's files. ``pip install better.py-self`` does not install
this fork either: it is not on PyPI.

For voice support, add the ``[voice]`` extra:

.. code:: sh

    python3 -m pip install -U "better.py-self[voice] @ git+https://github.com/Demonic1594/better.py-self.git@better-py-self"

**Recommended:** add the ``[speed]`` extra. With orjson installed, gateway
events are handled about 20% faster overall (up to ~40% for small events
such as typing and reactions), and login and member-chunk payloads parse
faster:

.. code:: sh

    python3 -m pip install -U "better.py-self[speed] @ git+https://github.com/Demonic1594/better.py-self.git@better-py-self"

    # Both extras
    python3 -m pip install -U "better.py-self[voice,speed] @ git+https://github.com/Demonic1594/better.py-self.git@better-py-self"

The extra is optional because some of its packages have no prebuilt wheels on
a few platforms (e.g. Termux/Android, 32-bit ARM, PyPy) and would need a
compiler toolchain to build there. The library works the same without it.

Optional Packages
~~~~~~~~~~~~~~~~~~

* `PyNaCl <https://pypi.org/project/PyNaCl/>`__ and ``davey`` (for voice support, via the ``[voice]`` extra)
* The ``[speed]`` extra — `orjson <https://pypi.org/project/orjson/>`__, `mmh3 <https://pypi.org/project/mmh3/>`__, `zstandard <https://pypi.org/project/zstandard/>`__, `Brotli <https://pypi.org/project/Brotli/>`__ and `aiodns <https://pypi.org/project/aiodns/>`__ — for the fast JSON/hash/compression/DNS paths exercised by the CI speed legs

Please note that on Linux installing voice you must install the following packages via your favourite package manager (e.g. ``apt``, ``dnf``, etc) before running the above commands:

* libffi-dev (or ``libffi-devel`` on some systems)
* python-dev (e.g. ``python3.12-dev`` for Python 3.12)

Differences From Upstream
--------------------------

- The package still installs as ``discord`` (import ``discord`` as usual),
  but the distribution is named ``better.py-self`` (the fork's ``master``
  branch and ``vX.Y.Z`` releases still use ``discord.py-self``). A package that requires ``discord.py-self`` is
  not satisfied by this fork.
- Upstream's ``selfcord.py`` renamed build (the ``renamed`` branch) is not
  carried by this fork; it was removed together with the destructive
  rename/publish workflows.
- The cache caps have sensible defaults (see the tuning guide) — pass
  ``None`` to any of them for unbounded, upstream-style behavior.
- ``Client(eager_dispatch=True)`` is an opt-in addition (Python 3.12+) that
  starts event handlers eagerly. It is off by default, and the changelog
  lists the behaviour changes this round made.
- ``Client(enable_raw_presences=True)`` turns on ``on_raw_presence_update``, and
  ``Client(enable_raw_typing=True)`` turns on ``on_raw_typing``. Both are off by
  default because those are frequent events.
- Features are ported from Rapptz/discord.py as well as from
  dolfies/discord.py-self. The `upstream syncing guide
  <https://github.com/Demonic1594/better.py-self/blob/master/docs/upstream_syncing.rst>`_
  records each port, what was adapted and what was left out.

Quick Example
--------------

.. code:: py

    import discord

    class MyClient(discord.Client):
        async def on_ready(self):
            stats = await self.cache_stats()
            print(f'Logged on as {self.user} — {stats.members} members cached')

        async def on_message(self, message):
            # only respond to ourselves
            if message.author != self.user:
                return

            if message.content == 'ping':
                await message.channel.send('pong')

    client = MyClient(
        # Tuned for an account in many large guilds; see the cache tuning guide
        max_total_member_cache=50000,
        persistence_path='my_account_cache.bin',  # instant warm restarts
    )
    client.run('token')

Bot Example
~~~~~~~~~~~~~

.. code:: py

    import discord
    from discord.ext import commands

    bot = commands.Bot(command_prefix='>', self_bot=True)

    @bot.command()
    async def ping(ctx):
        await ctx.send('pong')

    bot.run('token')

Monitoring Example
~~~~~~~~~~~~~~~~~~~

.. code:: py

    import discord
    from discord.ext import tasks

    class MyClient(discord.Client):
        @tasks.loop(seconds=60)
        async def monitor(self):
            stats = await self.cache_stats()
            hit_rate = stats.member_hits / max(1, stats.member_hits + stats.member_misses)
            latencies = self.http_route_latencies()
            print(f'{stats.members} members ({hit_rate:.0%} hit rate), '
                  f'backlog={stats.dispatch_backlog}, send latency={latencies.get("POST /channels/{channel_id}/messages", 0):.2f}s')

        @monitor.before_loop
        async def before(self):
            await self.wait_until_ready()

        async def setup_hook(self):
            self.monitor.start()

    client = MyClient()
    client.run('token')

Running Multiple Accounts
~~~~~~~~~~~~~~~~~~~~~~~~~~

Each Python process pays a fixed ~55-60 MB for the interpreter and the
library's imports before any account logs in. If you run several accounts,
run them in **one process**: the fixed cost is paid once, and each extra
account only costs its own caches (about 16 MB for a 100-guild account with
10,000 cached members, versus 85-100 MB as a separate process).

.. code:: py

    import asyncio
    import discord

    async def run_account(token):
        async with discord.Client() as client:
            await client.start(token)

    async def main(tokens):
        # return_exceptions=True keeps the other accounts running if one fails
        await asyncio.gather(*(run_account(t) for t in tokens), return_exceptions=True)

    asyncio.run(main(['token1', 'token2']))

See ``examples/multiple_accounts.py`` for a complete version.

You can find more examples in the examples directory, including
``cache_stats_monitor.py``, ``persistent_client.py`` and
``multiple_accounts.py``.

Contributing
-------------

Contributions are welcome. Read the `contribution guide
<https://github.com/Demonic1594/better.py-self/blob/master/.github/CONTRIBUTING.md>`_
first. For merging upstream changes, follow the
`upstream syncing guide
<https://github.com/Demonic1594/better.py-self/blob/master/docs/upstream_syncing.rst>`_.

Links
------

- `Fork releases <https://github.com/Demonic1594/better.py-self/releases>`_
- `Wiki <https://github.com/Demonic1594/better.py-self/blob/master/wiki/README.md>`_
- `Changelog <https://github.com/Demonic1594/better.py-self/blob/master/docs/whats_new.rst>`_
- `Roadmap <https://github.com/Demonic1594/better.py-self/blob/master/docs/roadmap.rst>`_
- `Cache tuning guide <https://github.com/Demonic1594/better.py-self/blob/master/docs/cache_tuning.rst>`_
- `Upstream (dolfies/discord.py-self) <https://github.com/dolfies/discord.py-self>`_
- `Upstream documentation <https://discordpy-self.readthedocs.io/en/latest/index.html>`_
