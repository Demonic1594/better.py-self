.. currentmodule:: discord

.. _upstream_syncing:

Syncing With Upstream
=======================

This repository is a fork of `dolfies/discord.py-self
<https://github.com/dolfies/discord.py-self>`_ that carries a set of
performance, memory and feature changes. Upstream moves quickly, so
periodically merging it in is normal maintenance. This page documents the
procedure and, more importantly, the places our changes live so merge
conflicts can be resolved deliberately instead of by guesswork.

Procedure
----------

.. code-block:: bash

    git fetch upstream
    git merge upstream/master
    # resolve conflicts (see the map below), then:
    python -m compileall -q discord/
    python -m pytest tests/ -q
    python -m pyright          # must stay at 0 errors
    ruff format --check
    python -m sphinx -b html -W docs /tmp/docsbuild

The 250+ tests include regression suites for every optimization described
below, plus allocation-count performance smoke tests
(``tests/test_perf_smoke.py``). If a merge makes them fail, the map below
tells you which optimization was affected.

Where our changes live
-----------------------

Gateway and websocket (``discord/gateway.py``)
    ``wait_for`` futures remove their listener entry when cancelled (e.g.
    by an ``asyncio.wait_for`` timeout), and errors raised by a listener's
    ``result`` callback go to its future instead of out of
    ``received_message``. Decompression contexts return bytes and ``received_message`` parses
    them with ``utils._from_json_frame`` (``debug_log_receive`` decodes
    for ``on_socket_raw_receive``); ``poll_event`` uses a lazily-resolved ``asyncio.timeout`` context
    (with a ``wait_for`` fallback for Python < 3.11); ``close()`` is
    idempotent and joins (with a timeout) the keepalive task, which is
    kept referenced; the keepalive handlers and rate limiter use
    ``__slots__``. ``received_message`` treats a frame that fails to
    decompress or decode, or is not a JSON object, as a lost connection:
    it logs a warning, closes with 4000 and raises ``ReconnectWebSocket``
    (RESUME); upstream (dolfies ``2ba64a9``) lets the exception escape
    and stop the client.
    **Conflict points:** any upstream change to ``poll_event``,
    ``received_message``, ``close``, or the keepalive classes.

Connection state (``discord/state.py``)
    The largest concentration of changes:

    - ``_messages`` is a ``_MessageCache`` (an id-keyed ``OrderedDict``
      with a cap) instead of upstream's ``deque``: lookups and deletes are
      O(1) and an id is cached once. Use the helpers
      ``_add_message_to_cache`` / ``_remove_message_from_cache`` /
      ``_remove_messages_from_cache``; ported upstream code that touches
      ``_messages`` as a deque (``messages[0]``, ``deque(...)``,
      ``.remove()``) needs adapting.
    - ``GuildSubscriptions``: once a tick task is past its delay it clears
      ``_task`` before flushing, so a concurrent ``_tick()`` schedules a new
      tick instead of cancelling the in-flight send; tick tasks are held by
      ``utils._spawn_background``; the ``_checked_add`` overflow path merges
      into ``_pending`` after the flush instead of overwriting it. The
      15 KiB batch-size check is incremental (``_entry_sizes`` /
      ``_encoded_size``): only the changed entry is re-encoded.
    - Presence updates: ``ClientStatus`` has value equality (no-op
      suppression depends on it); ``Presence`` does not keep the raw
      activity payloads (memory) and only skips re-parsing when both the
      old and new activity lists are empty; presences for absent members
      are dropped. ``_handle_presence_update`` looks the member up once and
      skips the old-presence copy and comparison when ``_has_listener``
      reports no ``presence_update`` listener (``_has_listener`` checks the
      dispatch handler cache first).
    - ``store_user`` keys the user cache on the ``User``'s own id int.
    - Bulk parsers (``parse_ready``, ``parse_ready_supplemental``,
      ``parse_guild_create``, ``parse_guild_members_chunk``) are wrapped
      in ``_gc_paused``; keep the decorator if upstream rewrites them.
    - ``parse_message_update`` only constructs a ``Message`` when
      ``_has_listener`` (which also checks ``Bot.extra_events``) says
      someone is listening.
    - Cache caps: ``max_member_cache`` / ``max_total_member_cache`` /
      ``max_thread_cache`` / ``max_total_thread_cache`` /
      ``max_guild_presence_cache`` / ``max_presence_cache`` options,
      ``_note_member_add`` / ``_maybe_evict_members_global`` (and the
      thread equivalents) amortized rebalancing.
    - Persistence: capture in ``parse_ready`` / ``parse_ready_supplemental``,
      soft-clear + merge in ``parse_ready`` / the supplemental guild loop,
      ``_write_persistence`` / ``_replay_persistence``, and the
      ``Client.login`` / ``Client.close`` hooks.
    - ``Client.dispatch`` handler cache (handler lookup uses ``getattr``
      with a default, never a raised ``AttributeError``) and re-entrancy guards;
      ``_schedule_event`` eager-starts handler tasks when the opt-in
      ``eager_dispatch`` option is set (Python 3.12+, loop thread only), dispatch
      backlog tracking (``_track_dispatch``), ``_schedule_gc_freeze``,
      and ``CacheStats`` / ``_build_cache_stats``.

    **Conflict points:** upstream rewrites of the READY parsers or the
    presence path will conflict; resolve by re-applying our hooks to their
    new structure rather than taking either side wholesale.

Guild (``discord/guild.py``)
    Member and thread caches with LRU ordering, eviction, protection
    (self, voice, joined threads), ``_members_seen`` chunked accounting,
    presence cleanup on eviction, and the per-guild eviction counters used
    by ``cache_stats``. ``chunked`` is ``count <= _members_seen and ...``.
    ``_from_data`` only overwrites ``joined_at``, ``emojis``, ``stickers``,
    ``premium_subscription_count`` and ``max_presences`` when the key is
    present, since it also runs for partial ``GUILD_UPDATE`` payloads
    (defaults are set in ``__init__``). ``audit_logs(oldest_first=True)``
    walks down with ``before`` and yields the buffered range in reverse;
    the ``_after_strategy`` (``after=entries[-1]``) that upstream and
    Rapptz/discord.py ``master`` share is gone.
    **Conflict points:** upstream changes to ``audit_logs`` or ``_from_data``.

Member / user (``discord/member.py``, ``discord/user.py``)
    ``_update`` only copies on change. Only the usually-``None``
    ``premium_since`` / ``timed_out_until`` keep ``_raw_*`` slots; roles
    and ``joined_at`` are compared parsed (their raw copies cost ~300 B
    per cached member);
    ``guild_permissions`` ORs raw role permission ints;
    ``display_name``/``colour`` avoid building sorted role lists.

Message (``discord/message.py``)
    Handler dispatch via precomputed ``_INIT_HANDLERS`` / ``_HANDLERS``
    with a ``MISSING`` sentinel; module-level mention regexes;
    ``_handle_member`` re-warms evicted authors; ``_handle_mentions``
    re-warms mentioned members.

HTTP (``discord/http.py``, ``discord/tracking.py``, ``discord/client.py``)
    aiohttp is imported lazily (``_load_aiohttp``, ``_ensure_asession``) and
    is not used at login: ``Client.headers_context`` runs the build-number
    lookups over curl_cffi through ``tracking._CurlFetchSession``;
    fire-and-forget tasks go through ``utils._spawn_background``;
    ``json_or_text`` duck-types curl/aiohttp responses; route keys are
    precomputed; the static header template is cached
    (``_get_base_headers``); the timezone header is resolved once; retry
    sleeps have jitter. ``Ratelimit._refresh`` returns early if the bucket's
    window moved on while it queued for ``_sleeping`` (no stale re-sleep or
    second reset). The idle-bucket sweep in
    ``_try_clear_expired_ratelimits`` runs at most every
    ``BUCKET_SWEEP_INTERVAL`` seconds instead of on every new bucket. Telemetry from the live rate studies: per-route
    latency EWMA (``_route_latencies``, exposed as
    ``Client.http_route_latencies``), wire-level throttle records
    (``_throttle_events`` / ``Client.http_throttle_events``) and the
    ``on_http_throttle`` push event, both fed from the 429 handler.
    **Conflict points:** the entire 429 handling block — a shared-scope
    429 engages the global lock (released in a ``finally`` so a cancelled
    request cannot deadlock the client; every hold and release goes through
    ``_hold_global_cooldown`` / ``_release_global_cooldown``, which ignore a
    release from before a restart; ``_startup`` sets the gate that
    ``_reset_global_gate`` replaced once the new session exists, so a request
    parked on it across a restart is not stranded, and a request woken by a
    failed startup calls ``startup()`` itself after the gate wait), ``retry_after`` is sanitized
    (non-finite raises ``RateLimited``; strings coerce; negatives clamp),
    and the telemetry + dispatch sit right after the warning log line.

Flags and permissions (``discord/flags.py``, ``discord/permissions.py``)
    Precomputed ``_ITER_FLAGS`` / ``_INVERT_MASK`` (note:
    ``flag_value.__get__`` and ``__iter__`` must keep delegating to
    ``_has_flag`` — SystemChannelFlags overrides it with inverted
    semantics); precomputed ``_TIMEOUT_PERMISSIONS_MASK`` /
    ``_DM_PERMISSIONS_VALUE`` and the voice masks in ``channel.py``.

Threads / embeds / components (``discord/threads.py``, ...)
    Fast-path no-op update detection with ``_raw_metadata`` (excluded
    from dispatch attrs); slot-copied ``Embed.copy``; dict-dispatched
    ``_COMPONENT_CLASSES`` component factory; ``__slots__`` on small
    high-cardinality classes.

Webhooks (``discord/webhook/async_.py``, ``discord/webhook/sync.py``)
    ``AsyncDeferredLock`` / ``DeferredLock`` release in ``finally`` (a
    cancelled deferral sleep used to leave the webhook lock held); the
    final attempt gives up without sleeping; backoff uses
    ``http._retry_delay``; resets use ``utils._CONNECTION_RESET_ERRNOS``
    (also used by ``HTTPClient``). ``HTTPClient`` maps failed responses
    through ``_http_error``. ``utils._parse_ratelimit_header`` returns 0
    instead of raising when both reset headers are missing.

Voice (``discord/voice_client.py``, ``discord/voice_media.py``, ``discord/opus.py``)
    ``play()`` stops a paused player before replacing it;
    ``VoiceConnectionState._poll_voice_ws`` wraps ``_poll_voice_ws_loop`` so
    an unexpected error is logged and disconnects cleanly; ``_inner_connect``
    disconnects and re-raises after its fifth failed handshake instead of
    reporting success; the RTP audio
    level is computed with ``array``/``math.sumprod``; ``Encoder.encode`` /
    ``Decoder.decode`` return the ctypes buffers' bytes directly. A user
    disconnect (``VoiceConnectionState.disconnect(abort_connect=True)``)
    cancels and awaits the websocket poller as well as the connect
    handshake; upstream and Rapptz/discord.py stop the poller only in
    ``connect()`` and ``soft_disconnect()``. The handshake retries
    ``CurlError`` as well as ``ConnectionClosed``, and the poller's resume and
    moved-channel reconnects treat it as a failed reconnect (upstream catches only
    ``ConnectionClosed``, which curl_cffi does not raise for a failed connect
    or a dropped read). A timed-out poller reconnect is retried in
    ``_reconnect_until_done`` instead of going back to ``poll_event()`` on the
    closed socket, which read as a normal close and stopped the poller.
    ``VoiceConnectionState._teardowns`` counts full teardowns (``disconnect()``
    with cleanup); the handshake retry and ``_reconnect_until_done`` stop when
    it changes, so a kick mid-reconnect does not rejoin (upstream retries the
    handshake after a kick too).

Interactions, nonces and chunk requests
    ``utils._generate_nonce`` fills the snowflake's low 22 bits from a
    process-wide counter (same-millisecond nonces collided).
    ``parse_interaction_create`` / the autocomplete response handler pop
    their nonce context; ``_pop_interaction`` also clears
    ``_interaction_cache``. ``query_members`` / ``search_recent_members``
    unregister their ``ChunkRequest`` in ``finally``. Slash command option
    parsing logs unknown option names and maps "false"/"0"/"no" strings to
    ``False`` for booleans. ``Interaction.message`` caches hits only.

Guild / channel / files / settings
    ``Guild.audit_logs`` subtracts ``len(entries)`` from the limit (ported
    from Rapptz/discord.py). ``GuildChannel.move(category=None)`` takes its
    siblings from the uncategorised channels. ``_purge_helper`` skips the
    final delete when nothing is left. ``handle_message_parameters``
    numbers local ``File`` ids by multipart index and cloud files after them;
    ``CloudFile.from_file`` keeps ``spoiler``; ``File.size`` is measured from
    the original position. ``UserSettings.edit`` encodes audio contexts with
    ``AudioContext._to_settings_dict`` and treats ``MISSING`` as a reset for
    the ``*_guilds`` privacy fields and ``soundboard_volume``.
    Persistence: a replayed READY is not re-captured, oversized snapshots are
    not written, and writes are generation-ordered under
    ``_persistence_write_lock``.

Lifecycle, audio and messages
    ``Client.start`` warns and returns on a closed client; ``Client.login``
    rejects an empty token; ``Client.__aexit__`` shields the close task;
    ``Client.change_presence`` raises ``ClientException`` before the gateway
    exists. ``HTTPClient.startup`` is serialised by ``_startup_lock`` (the
    work is in ``_startup``), ``HTTPClient.clear`` resets ``_started``, and
    ``static_login`` restores the previous token on any failure.
    ``utils.setup_logging`` replaces the handler a previous call installed
    (marked ``_discord_setup_logging``); ``utils.parse_time`` accepts a
    trailing ``Z`` on Python 3.10. In ``ext.commands.Bot.reload_extension`` a
    failed rollback is logged and the old module's references are removed.
    ``Message.__init__`` always sets ``guild_id``; ``parse_message_update``
    applies a partial update (no ``type``/``content``) to the cached message.
    ``Thread._from_data`` reads the counts with ``.get``. In ``player.py``
    ``_pipe_writer`` closes stdin when its source raises, ``_pipe_reader``
    stops at EOF, ``_kill_process`` waits at most 5 seconds, and
    ``_probe_codec_fallback`` uses ``subprocess.run`` with a timeout.
    ``Client.clear`` puts the loop sentinel back after ``close()`` (which sets
    ``MISSING``), so the next ``login`` runs the setup hook again;
    ``cache_stats`` and ``_dispatch_backlog_stats`` treat ``MISSING`` like the
    sentinel (the backlog age falls back to ``time.monotonic()``).

Second audit, P2 fixes
    ``parse_guild_member_list_update`` caches SYNC members only with
    ``member_cache_flags.joined`` (our own member always).
    ``parse_user_settings_proto_update`` logs and returns on a settings type
    ``discord_protos`` doesn't know. ``UserSettings.edit`` base64-encodes the
    bytes fields (``dismissed_contents``, each ``GuildProgress``'s dismissed
    content via ``_progress_payload``) for ``ParseDict``. ``MessageSnapshot`` reads
    ``edited_timestamp`` with ``.get``. ``SectionComponent`` and
    ``LabelComponent`` keep the raw payload of a child of unknown type
    (``_raw_accessory`` / ``_raw_component``) and send it back from
    ``to_dict``. ``ForumChannel.clone`` defaults ``category`` to ``None``.
    ``Subscription.remaining`` falls back to the period end for a past-due
    subscription with no grace expiry. ``ext.tasks.Loop.start`` warns once per
    loop about a zero interval with no count (still allowed, as upstream).
    ``utils.escape_markdown(as_needed=True)`` uses a plain character class
    and ``_escape_markdown_sub`` (one ``rfind`` per character) instead of
    upstream's per-character ``[\s\S]*`` lookahead, which is O(n^2); the
    output is the same. **Conflict points:** upstream changes to
    ``escape_markdown``, the component classes, or these parsers.

Persistence format
    Snapshots are version 2: newline-delimited JSON (a header record, then one
    record per guild) in a single zlib stream, written incrementally by
    ``_write_persistence``. ``_SnapshotReader`` streams records with the
    256 MiB decompression cap; version 1 single-document snapshots are still
    read. ``_replay_snapshot`` releases each guild payload once replayed and
    yields every ``PERSISTENCE_REPLAY_SLICE`` seconds. Upstream has no
    persistence, so this does not conflict.

Documentation toolchain (2026-12-11)
    The ``docs`` extra pins Sphinx 8.1.3; upstream pins 4.4.0 with the
    ``sphinxcontrib-*`` builders and an ``imghdr`` backport for 3.13. For 8.1,
    ``docs/conf.py`` sets ``needs_sphinx = '7.2'`` and
    ``toc_object_entries = False`` and loads ``namedtuple_defaults`` (enum
    defaults in signatures keep their ``<Enum.member: value>`` repr), and
    ``docs/_templates/layout.html`` sets ``data-content_root`` on ``<html>``,
    takes the icon from ``favicon_url`` and no longer adds the
    ``documentation_options`` script itself.
    **Conflict points:** upstream edits to the ``docs`` extra, the top of
    ``docs/conf.py`` and the head of ``layout.html``; keep ours.

Extensions
    ``StringView.skip_ws`` / ``get_word`` are bounded index loops (same
    ``str.isspace`` semantics); ``_Semaphore`` counts woken-but-not-resumed
    waiters as active so ``MaxConcurrency(wait=True)`` cannot drop the
    mapping entry and exceed its limit.
    Cooldown mappings use lazy per-key expiry with a size-triggered sweep;
    converters memoize the module remapping; ``Command.signature`` caches
    (invalidated in ``update()``); task loops cache timezone conversions
    and tolerate unhashable tzinfo.

Upstream issue and PR triage (2026-11-03)
    Upstream ``master`` was unchanged since the recorded sync. Open items
    reviewed: #939 (info API params never sent, timeout, hardcoded
    platform) ported into ``tracking.py`` with an unknown-browser guard;
    #907 (member list scraping without a SYNC) now logs a warning in
    ``MemberSidebar.wrapper`` (the scrape already returned, it did not hang
    here); #946 is documented behaviour (``sync_presence`` vs
    ``change_presence(edit_settings=...)``), clarified in the docs. Not taken:
    #937 (the reported capability value would disable
    ``user_settings_proto``/``client_state_v2``/``dedupe_user_objects`` our
    parsers rely on, and the report is internally inconsistent), #945 (voice
    disconnect after hours: no close codes or root cause; needs a live voice
    server), and the unmerged feature PRs #896 (frecency settings) and #934
    (profile editing), which are still in review upstream.

Audit round 3 (2026-11-14)
    A full read of the code against upstream ``master`` (unchanged since the
    recorded sync) and Rapptz/discord.py ``65232c3``; the report is
    ``docs/audit_2026-11.md``. Every Rapptz fix since mid-2025 that applies
    to user accounts was found to be present already. The fixes below are in
    code that still matched upstream (and often Rapptz), so upstream merges
    there need care:

    - ``abc.py``: ``_edit`` pops ``overwrites``; ``pins(oldest_first=True)``
      buffers and reverses the whole range; ``Connectable.connect`` cleans up
      on any ``BaseException``.
    - ``http.py``: ``handle_message_parameters`` is wrapped by
      ``_close_files_on_error`` and imports ``MessageFlags`` at runtime for
      Components V2; ``get_user_app_entitlements`` passes ``params`` to
      ``request``; the onboarding route uses a placeholder.
    - ``gateway.py``: ``_abandon_socket`` (shared by the bad-frame path and
      the new HELLO/READY guards); ``from_client`` closes the socket when
      IDENTIFY/RESUME fails; voice ``discover_ip`` waits at most 10 seconds.
    - ``state.py``: ``ChunkRequest.last_activity`` and
      ``_live_chunk_request``; ``parse_thread_list_sync`` resolves members
      against every synced thread; ``parse_call_delete`` keeps unavailable
      calls; ``parse_message_update`` dispatches the raw event for uncached
      partial updates (``RawMessageUpdateEvent`` accepts ``message=None``);
      ``MemberSidebar.done`` only removes its own registration.
    - ``message.py`` / ``poll.py``: burst-aware ``_add_reaction`` /
      ``_remove_reaction``; ``PollAnswer._handle_vote_event`` only changes
      ``self_voted`` for our own votes.
    - ``flags.py``: the operators build results with ``BaseFlags._from_bits``,
      because ``ArrayFlags._from_value`` takes a list.
    - ``utils.py``: ``SequenceProxy`` copies once behind a flag (the
      ``cached_property`` never cached, in Rapptz as well).
    - ``ext/commands``: ``MaxConcurrency._held`` remembers the key each
      message acquired; ``Command.__init__`` takes a reversed copy of
      ``__commands_checks__``; ``FlagConverter.parse_flags`` only drops a
      whitespace separator.
    - ``member.py``: ``_update`` tracks ``avatar_decoration_data``; ``edit``
      sends ``nick`` once for our own member and warns about self-only fields
      on other members (Rapptz raises ``ValueError`` there; we keep the call
      working).
    - Smaller one-line fixes in ``application.py``, ``store.py``,
      ``billing.py``, ``profile.py``, ``activity.py``, ``connections.py``,
      ``integrations.py``, ``audit_logs.py``, ``scheduled_event.py``,
      ``stage_instance.py``, ``read_state.py``, ``relationship.py``,
      ``calls.py``, ``player.py``, ``opus.py``, ``permissions.py``,
      ``role.py``, ``guild.py``, ``tracking.py``, ``webhook/sync.py`` and
      ``voice_state.py``.

    Reviewed and deliberately left as upstream has them (see the report):
    the bucket wait in ``Ratelimit.__aexit__``, the typing re-subscribe in
    ``_requeue_subscriptions``, ``AudioPlayer.set_source`` not cleaning up
    the old source, ``Loop.stop`` not interrupting the sleep, and one
    ``raw_thread_member_remove`` per removed member.

Documentation round (2026-11-15, after v2.3.3)
    Docstrings that still matched upstream were corrected to describe what
    the code does:

    - ``Client.edit_legacy_settings``: the ``@utils.deprecated`` argument
      (upstream's ``'Client.edit_settings'``, which doesn't exist) is now
      ``'UserSettings.edit'``, so the warning names a real method.
    - The ``heartbeat_timeout`` option in the ``Client`` docstring: any gateway
      message counts, not only a HEARTBEAT_ACK.
    - ``RateLimited``: raised for global and per-route rate limits alike, and
      for deferred (202) requests; a request still limited after its retries
      raises ``HTTPException``.
    - ``ClientUser.edit``: the password is required only for ``username``,
      ``discriminator``, ``email`` and ``new_password``.
    - ``VoiceClient.move_to``: a timeout is logged and the call returns; it
      doesn't raise.

    **Conflict points:** upstream edits to these docstrings, or to the
    ``deprecated`` argument, conflict textually; keep ours.

Follow-ups to the documentation round (2026-11-16)
    Behaviour fixes in code that matched upstream:

    - ``HTTPClient.request``: a ``last_try`` flag makes the 429, 202 and
      retried-5xx branches ``break`` on the fifth attempt instead of sleeping
      first (the curl and connection-error branches already stopped retrying
      there). A global 429 on the last attempt closes the gate through the new
      ``_engage_global_cooldown`` (released with ``loop.call_later``).
    - ``File.__init__``: an ``OSError``/``ValueError`` from opening ``bytes``
      is re-raised as the same type with a hint to use ``io.BytesIO``; bytes
      are still a path, as upstream.
    - ``ForumChannel.create_tag``: the new tag is the one not in
      ``_available_tags`` before the request (preferring a matching name),
      not ``available_tags[-1]``; a miss logs a warning. ``channel.py`` gained
      a module logger.
    - ``Role.edit``: ``_move`` runs after the payload is built.

    **Conflict points:** upstream changes to the retry loop in
    ``HTTPClient.request``, ``File.__init__``, ``create_tag`` and
    ``Role.edit``.

Ported from Rapptz/discord.py, round 4 (2026-11-15, v2.3.3)
    The items the roadmap had planned for v2.3.4, adapted from Rapptz
    ``master`` (``65232c3``):

    - ``on_raw_typing`` / ``RawTypingEvent``: opt-in through
      ``enable_raw_typing`` (Rapptz dispatches it always), like
      ``enable_raw_presences``, because typing events are frequent. The
      payload's ``user`` is the member or user ``on_typing`` resolved, a member
      built from the event's member data when the channel isn't cached, or the
      cached user. Rapptz's constructor parses the timestamp; ours takes it
      from the parser.
    - ``on_raw_thread_update`` / ``RawThreadUpdateEvent``: dispatched before the
      cached thread is updated, as in Rapptz. ``parent_id`` is read with
      ``_get_as_snowflake`` rather than ``int(...)``.
    - ``ActivityType.unknown`` (``-1``): the member only. A missing activity
      type still defaults to ``playing`` (Rapptz defaults to ``unknown``), and
      ``Activity.to_dict`` sends ``unknown`` as ``playing`` with a warning,
      since Discord doesn't accept ``-1``.

    Also in v2.3.3, not from upstream: ``utils._warn_once``, and values the
    library can't use (``Spotify.track_url`` for local files, user fields
    missing from a member update, non-hex custom theme colors) are skipped
    with a one-time warning. ``Client.close`` warns when event handlers are
    still running. In ``types/audit_log.py`` every change's ``old_value`` and
    ``new_value`` is ``NotRequired`` (upstream marks them required, but
    Discord omits them), and the readers in ``audit_logs.py`` read a missing
    one as ``None``.

Audit round 3, follow-ups (2026-11-15)
    The open items of ``docs/audit_2026-11.md``. More code that still matched
    upstream (and mostly Rapptz) changed:

    - ``voice_state.py``: ``SocketReader`` selects on a wake-up socket pair as
      well (``wake()``); ``_create_socket`` closes the old socket and wakes the
      reader; ``_wait_for_state`` waits on futures in ``_state_waiters`` (set by
      the ``state`` setter) instead of pulsing ``_state_event``;
      ``disconnect(abort_connect=True)``, which only ``VoiceClient.disconnect()``
      and ``move_to(None)`` pass, cancels a running connector; ``connect()`` awaits
      ``_await_connector``, which follows a replaced connector and raises
      ``ClientException`` for an aborted one.
    - ``http.py``: ``Ratelimit.__aexit__`` runs ``_refresh`` as a background
      task (``_refresh_task``) instead of awaiting it.
    - ``state.py``: ``GuildSubscriptions._flush`` drops the guild from
      ``_subscribed`` on ``typing=False``; ``parse_thread_members_update``
      dispatches the raw removal for uncached threads; ``ChunkRequest.wait``
      takes ``stall_after`` (``_wait_chunk_request``, ``_chunk_stall_after``);
      presence parsers call ``User._update_self(..., partial=True)``.
    - ``utils.py``: the markdown list alternative is ``^[^\S\n]*-``, the masked
      link URL part is bounded at 4096, and the angle-bracket URL excludes
      ``<``.
    - ``settings.py``: ``client_theme`` (property and ``edit``) checks which
      fields the installed ``discord_protos`` schema has.
    - ``ext/tasks``: ``Loop.stop`` wakes the pending ``SleepHandle``; the loop
      re-checks the stop flag after each wait; ``restart`` ignores a second
      pending restart.
    - ``webhook``: ``BaseWebhook._message_channel`` is shared by ``Webhook``
      and ``SyncWebhook``.
    - Smaller: ``GroupChannel._update``, the recipient add/remove parsers,
      ``Widget.__hash__``, the ``Entitlement`` slots, ``_remove_guild``,
      ``Client.login``, ``create_activity`` and ``Application.entitlements``.

Ported from Rapptz/discord.py, round 3: soundboard (2026-11-04)
    a70217a + 5734996 + 442ad40 + 9a1b91d, with the user-account flow of the
    closed dolfies/discord.py-self#929 (gateway op 31 REQUEST_SOUNDBOARD_SOUNDS
    answered by SOUNDBOARD_SOUNDS). Differences: sounds are requested on demand
    (``Client.request_soundboard_sounds``) instead of for every guild at READY
    as #929 does; ``Guild._soundboard_sounds`` is created lazily and only
    holds a complete set (from a SOUNDBOARD_SOUNDS reply or a guild payload's
    ``soundboard_sounds``, which replace it), so a create event elsewhere does
    not fake a complete cache; VOICE_CHANNEL_EFFECT_SEND also covers private calls (no
    ``guild_id``), which Rapptz would raise on; audio detection accepts every
    MPEG frame sync and OGG (Rapptz only ID3 and ``FF FB``); audit actions
    130-132 get a ``soundboard_sound`` target type (Rapptz leaves them in the
    ``user`` branch). Not ported: the intents gating (14b2c1a), which user
    accounts lack.

Ported from Rapptz/discord.py, round 2 (2026-11-04)
    62e5280 (``Member.fetch_voice`` and the GET voice-state routes. Discord
    serves those routes to bot accounts only (403, code 20002), so on a user
    account ``fetch_voice`` returns the cached voice state, or raises
    ``ClientException`` with ``fallback_to_cache=False``), 963bb08 +
    814ce3c + 2248fc1 (``Message.interaction_metadata`` and
    ``MessageInteractionMetadata``; ``Message.interaction`` keeps our
    ``Interaction`` object and is not deprecated, since dropping or deprecating
    it would change our public API), 418a791 (``on_raw_presence_update``:
    Rapptz's ``enable_raw_presences`` option, defaulting to ``False`` since
    there are no intents to derive it from; a listener check instead would
    cost ~13% of presence parse time on every update. Exposes ``status`` and
    the per-platform statuses like ``Member`` does, since our ``ClientStatus`` is
    internal).

Ported from Rapptz/discord.py, round 1 (2026-11-04)
    dolfies/discord.py-self last shared history with Rapptz/discord.py in
    March 2022 and ports commits by hand since. Ported here: 65232c3 (default
    gateway after a 5xx on the resume URL; adapted to curl_cffi, which reports
    the refused upgrade as CurlError 22, and rebuilding the full query string
    the original drops), 1985498 (close the socket on a poll timeout), 22ade98
    (ignore a duplicate GUILD_MEMBER_ADD), 354ae42 (clone), 826aa22 (platform in
    the activity repr; our Game/Streaming proxy Activity), aeab0d4 (deprecation
    stacklevel), 38bbfed (Poll.duration), 8f3224b (Paginator.pages). Not ported:
    643a7f4 (DummyCookieJar: webhooks bound to a client share that aiohttp
    session, and cookie-less clients draw Cloudflare 403s), e6d2d82 (AF_INET:
    our aiohttp session only reaches the CDN and Google storage, which serves
    IPv6), 6ec2e53 (``with_expiration``: we already send it as the official
    client does), 9a1b91d (deferred to the soundboard port, the only actions it
    affects).

Audit fixes, round 6 (2026-11-04)
    Upstream bugs fixed here: ``Ratelimit.update`` without reset headers;
    webhook 429s parse ``retry_after`` via ``http._webhook_retry_after``;
    ``get_from_cdn`` raises ``DiscordServerError`` for 5xx;
    ``GatewayRatelimiter`` uses ``time.monotonic``; a repeated voice HELLO stops
    the old keepalive; ``VoiceConnectionState.disconnect`` re-raises its
    cancellation after cleanup; ``Cooldown.get_retry_after`` is clamped at 0;
    ``Client._run_event`` logs exceptions from ``on_error``; ``apm_tracing``
    is read (upstream documents it but reads ``trace``). Ours only:
    ``client._KNOWN_CLIENT_OPTIONS`` and the unknown-option warning; flag
    classes gain ``__slots__``; ``BulkBanResult`` is exported.

Audit fixes, round 5 (2026-11-04)
    Upstream bugs fixed here: ``_remove_guild`` drops the guild's streams;
    ``_update_voice_state`` (state and guild) does not cache a channel-less
    state; ``_remove_private_channel`` drops the call; READY_SUPPLEMENTAL and
    ``parse_guild_members_chunk`` skip malformed entries; ``Emoji.is_usable``
    without our member; ``poll_result`` system content without embeds;
    ``OptionChoice`` of other types; ``SKUPrice.from_private`` with a zero
    price; ``ManifestLabel`` no longer writes into the payload;
    ``HeadersContext.default`` falls back when the info API omits the browser
    version; ``sane_wait_for`` cancels the tasks it created on timeout. Left as
    upstream: a repeated CALL_CREATE still replaces the call object.

Header consistency (2026-11-26)
    ``HeadersContext`` (``discord/tracking.py``): ``default`` caps the
    advertised Chrome version at the newest curl_cffi Chrome profile
    (``_newest_tls_chrome_version``) and rebuilds the encoded super properties
    when it does; ``impersonate`` picks the closest profile
    (``_closest_tls_chrome_target``) instead of ``DEFAULT_CHROME``; the info
    API's ``"Mac OS X"`` becomes ``"macOS"`` for client hints
    (``_OS_PLATFORMS``); Chromium ``Priority`` is ``u=1, i``. Upstream
    advertises the latest stable Chrome over curl_cffi's newest profile.
    **Conflict points:** ``HeadersContext.default`` and ``impersonate``.
    Follow-up (#39): iOS contexts send WebKit headers (``client_hints``),
    Android contexts use the closest ``chromeNNN_android`` profile
    (``_tls_chrome_android_targets``), and ``__init__`` logs a warning when the
    user agent's platform or version contradicts the context
    (``_warn_inconsistencies``). Upstream accepts and sends such contexts
    unchanged.

Published docs (2026-11-26)
    ``.github/workflows/docs.yml`` publishes these docs to GitHub Pages from
    ``master``; upstream publishes on Read the Docs instead. ``docs/conf.py``
    sets ``html_context['project_github_url']`` and the ``wiki`` resource link
    to this fork. Keep both when syncing ``conf.py``.

Release workflow (2026-11-26)
    ``.github/workflows/release.yml`` is run by hand on ``master``: it checks
    that the requested version matches ``discord.__version__`` and that
    ``.github/release-notes/vX.Y.Z.md`` exists, builds the wheel and sdist, and
    creates the tag and the GitHub release with ``gh release create``. Upstream
    publishes to PyPI from its own workflow, which this fork does not carry.

Audit fixes, round 4 (2026-11-04)
    Docs and packaging only: install instructions point at this fork,
    ``ESRBRating``/``PromotionType`` are exported (dolfies/discord.py-self
    master documents both under ``discord`` but leaves them out of
    ``enums.__all__``), ``ResolvedInvite`` is documented under ``discord.utils``,
    ``yarl`` is declared, ``discord_protos>=1.2.117``, PEP 639 license metadata,
    ``yt_dlp`` in the voice example. The unneeded ``reportCallIssue`` ignore in
    ``ext/commands/converter.py`` (``_actual_conversion``) is dropped.

Audit fixes, round 3 (2026-11-04)
    ``HTTPClient.request``: the global-lock check also runs at the top of every
    retry; a JSON 429 without ``retry_after`` defaults to 1s; per-call
    ``headers`` are applied after ``self.extra_headers`` (upstream applies them
    the other way round). ``HTTPClient.edit_profile`` aliases our
    ``edit_current_user``. ``Member.collectibles`` returns ``_CallableList``
    so upstream's ``member.collectibles()`` works. ``ConnectionState._log_first_eviction``
    is ours (upstream has no cache caps).

Audit fixes, round 2 (2026-11-03)
    Upstream bugs fixed here: ``Client.connect`` guards ``self.ws`` being
    ``None`` on a failed first attempt; unknown private channel types are
    skipped in ``parse_ready_supplemental`` and ``fetch_private_channels``;
    ``ClientUser.edit`` reads ``colour.value``; ``SKU.is_released`` compares
    dates; ``SystemChannelFlags.emoji_added`` is a ``flag_value``;
    ``fill_with_flags`` collects flags along the MRO (``PrivateUserFlags``);
    ``Guild.vanity_invite`` passes the full invite payload; help commands
    split over-long lines (``_add_help_line``). Ours only: webhooks bound to a
    client use ``_ClientSessionProxy`` because our aiohttp session is lazy.

Debug-log redaction (2026-11-03)
    ``utils._redact``/``utils._RedactedLog`` wrap every raw-payload debug log:
    ``gateway.py`` (``Gateway event``, guarded by ``isEnabledFor``; voice
    send/receive), ``http.py`` (request/response bodies, URLs, the 429 warning,
    the bucket major-parameters line) and both webhook adapters. Upstream logs
    these payloads unredacted.

User-path fixes (2026-11-03)
    Upstream bugs fixed here and not upstream: ``ScheduledEvent.users``
    predicates (top-level user objects, int ids) and the ``user_count`` cap;
    ``_handle_message_search`` drops ``offset`` after the first page and
    skips empty entries for the cursor; ``ChunkRequest.unclaimed`` keeps a
    reply that lands before the waiter; ``_transform_greedy_pos`` stops at
    trailing whitespace; ``Loop._get_time_parameter`` sorts by instant;
    ``File`` uses ``os.path.basename`` of ``fp.name``; naive ``before``
    datetimes in pins/archived threads are local time; ``greet`` merges
    ``mention_author`` into a new ``AllowedMentions``.

Ported unmerged upstream PRs (2026-11-03)
    #896 (frecency settings) and #934 (display name styles, collectibles,
    pronouns, profile editing) were ported before upstream merged them. If
    upstream merges different versions, reconcile against theirs. Our
    deviations: ``Member`` keeps its raw-timestamp change detection and adds
    ``_display_name_style``/``_collectibles`` to the ``_update`` comparison;
    ``ClientUser.edit`` keeps ``avatar_decoration`` (deprecated) where #934
    removed it.

Upstream sync (2026-12-11, dolfies ``f3301d9``)
    Merged the five upstream commits after ``2ba64a9``. Ours won where we
    already had a stronger version: the main gateway's handshake and
    receive-timeout socket closes (``gateway.py``), the ``ws is None``
    reconnect guards (``client.py``) and the info API timeout and fields
    (``tracking.py``, #939). Taken from upstream: the voice RESUME fixes in
    ``voice_state.py`` (no rejoin or voice-update wait on resume, a rejected
    resume retries as an identify, ``ConnectionClosed`` handled on the
    resume path and in the reconnect loop; here ``_poll_voice_ws`` already
    caught, logged and disconnected on those, so these two catches only
    change the log message) and ``gateway.py``
    (``DiscordVoiceWebSocket`` closes a socket whose handshake failed,
    bounded at 5 seconds here; RESUMED restores ``secret_key``), and
    ``Guild.join_requests(oldest_first=...)``. Our deviations in
    ``join_requests``: an oldest-first walk with no ``after`` starts at
    ``OLDEST_OBJECT`` (upstream asks for the newest page and stops), and the
    walk stops at the first page that crosses the other bound instead of
    paging through the rest of the history to filter it out.

Packaging (2026-12-11)
    ``pyproject.toml`` names the distribution ``better.py-self``; upstream's is
    ``discord.py-self``. The import package stays ``discord``, so a merge that
    touches ``[project]`` keeps our name. ``discord/__main__.py``
    (``_installed_distributions``) looks up both names for ``-v`` and warns when
    both are installed; upstream looks up only ``discord.py-self``. The release
    workflow (``.github/workflows/release.yml``) is this branch's own: it runs
    only on ``better-py-self``, expects ``better_py_self-<version>`` files, tags
    ``better-py-self-vX.Y.Z`` (master keeps ``vX.Y.Z``), reads
    ``.github/release-notes/better-py-self-vX.Y.Z.md`` and does not mark the
    release as latest. Keep ours when merging ``master`` in.
    ``discord.__title__``, the ``python -m discord`` help text, the bug report
    template, ``.github/CONTRIBUTING.md``, ``tools/profile_live.py`` and the
    HTML help, LaTeX, man page and Texinfo names in ``docs/conf.py`` also say
    ``better.py-self``; keep ours on merge.
    The User-Agent that ``discord/tracking.py`` sends to upstream's
    properties service still says ``discord.py-self``, as upstream's does.
    Text about upstream (its issues, links and comparisons) keeps upstream's
    name.

Post-merge checklist
---------------------

1. All tests pass (``python -m pytest tests/ -q``), including
   ``test_optimizations_*``, ``test_runtime_features``,
   ``test_persistence`` and ``test_perf_smoke``.
2. ``pyright`` reports 0 errors and ``ruff format --check`` is clean.
3. The docs build with warnings-as-errors.
4. Sanity-run the memory simulation profiles if the guild/member parsers
   changed shape (see the cache tuning guide for the expected numbers).
5. Update this page if an optimization moved or was replaced by an
   upstream equivalent.
