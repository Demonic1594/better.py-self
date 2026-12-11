.. currentmodule:: discord

.. |commands| replace:: [:ref:`ext.commands <discord_ext_commands>`]
.. |tasks| replace:: [:ref:`ext.tasks <discord_ext_tasks>`]

.. _whats_new:

Changelog
============

This page keeps a detailed human friendly rendering of what's new and changed
in specific versions.

.. _vp2p3p7_unreleased:

Unreleased
-----------

Nothing yet.

.. _vp2p3p6:

v2.3.6
-------

Voice and rate-limit reliability: the voice fixes from dolfies/discord.py-self
are merged, a disconnect or kick now stays final, network errors during a voice
handshake are retried, and global rate limits stay correct across a client
restart. The message cache and evicted-member bookkeeping are faster, and the
documentation builds with Sphinx 8.1.3. On the ``better-py-self`` branch,
v2.3.6 is also the first release under the distribution name
``better.py-self``, tagged ``better-py-self-v2.3.6``; the ``v2.3.6`` release
from ``master`` keeps the name ``discord.py-self``.

New Features
~~~~~~~~~~~~~

- :meth:`Guild.join_requests` takes ``oldest_first``, from dolfies/discord.py-self.

Performance
~~~~~~~~~~~

- Tracking evicted member ids (which keeps the ever-seen member count exact) no longer rewrites the whole id set on every ninth eviction batch. Runs are merged size-tiered, so a guild that has evicted a million members spends about 4.6 seconds in total on that bookkeeping instead of about 35, and peak memory while merging is lower. Shrinking batches no longer make it worse: a million ids arriving as a few large batches and then thousands of small ones took about 150 seconds and now take about 1.
- Removing a deleted message from the message cache no longer scans the cache comparing messages one by one. With the default 1,000 cached messages a ``MESSAGE_DELETE`` cost about 70 microseconds of cache work, and with ``max_messages=100000`` about 8 milliseconds; it is now constant (under a microsecond). The cache uses about 40 bytes more per cached message, about 40 KiB at the default size.

Behaviour Changes
~~~~~~~~~~~~~~~~~~

- On the ``better-py-self`` branch, the distribution is renamed from ``discord.py-self`` (upstream's name) to ``better.py-self``. The import is still ``import discord`` and the API is unchanged. Under the old name, pip treated this fork and upstream as one project: ``pip list`` could not tell them apart, ``pip install -U discord.py-self`` would move to upstream once upstream's version passed this fork's, and the fork could not be published under its own name.
  To update an existing install (this fork's ``master`` branch and ``vX.Y.Z`` releases are ``discord.py-self`` too), uninstall the old distribution first (``python3 -m pip uninstall discord.py-self``), then install as shown in :ref:`installing`. Requirement lines such as ``discord.py-self[voice] @ git+https://github.com/Demonic1594/better.py-self.git`` must say ``better.py-self`` and name the branch (``@better-py-self``) instead: pip rejects a name that differs from the package's own. Because both distributions install the ``discord`` package, having both installed leaves only one copy of the files, and uninstalling either one removes them; ``python3 -m discord -v`` now warns when both are installed, and labels the library ``better.py-self`` (it said ``discord.py-self``). A package that depends on ``discord.py-self`` is no longer satisfied by this fork: pip installs upstream over its files. Release files are named ``better_py_self-<version>``, and this branch's releases are tagged ``better-py-self-vX.Y.Z``. ``discord.__title__`` is now ``'better.py-self'``, and the ``python3 -m discord`` help text, the bug report template, the contributing guide and the offline (LaTeX, man page and Texinfo) documentation builds use the new name too.
- :meth:`Guild.join_requests` with ``after`` now yields the oldest request first, as other iterators with ``after`` do; pass ``oldest_first=False`` for newest first (before, it walked forward page by page and was newest first only within each page). With ``after`` and ``oldest_first=False`` (or ``before`` and ``oldest_first=True``), it stops at the first page past the other bound instead of fetching the rest of the history.

Fixes
~~~~~

- ``python3 -m discord -v`` on a development (non-final) version raised :exc:`importlib.metadata.PackageNotFoundError` when the library ran from a source checkout instead of an installed distribution. It now lists only the distributions it finds.
- A voice RESUME (after close code 4015 or a network drop) never completed: it rejoined the channel, waited for voice updates that never came, and the new socket never got its secret key. After 30 seconds voice disconnected completely. Resumes now reuse the session and finish, as in dolfies/discord.py-self.
- A rejected voice RESUME was retried as a RESUME on every remaining attempt, so all of them failed. The retry now identifies from scratch.
- A voice websocket whose IDENTIFY or RESUME failed was left open. It is now closed.
- :meth:`VoiceClient.disconnect` (and ``move_to(None)``) did not stop the voice websocket poller. If the voice socket had just dropped, the poller woke from its reconnect delay, or finished its reconnect handshake, after the disconnect and joined the channel again. The disconnect now stops the poller first, and leaves the channel even if the poller's reconnect had not finished.
- A network error while connecting to voice (a refused or timed-out connection to the voice server, or a connection dropped during the handshake) failed :meth:`abc.Connectable.connect` at once instead of being retried like a rejected handshake. With ``reconnect=True`` (the default) it is now retried up to five times. In the automatic reconnect after a dropped voice connection, the same error stopped reconnecting with an "unexpected error"; it now gives up only after those five attempts.
- When the voice server closed the connection with an unexpected close code, or stopped answering, and the automatic reconnect that followed timed out, the client stopped reconnecting altogether instead of trying again. It now keeps retrying with backoff until it reconnects, the reconnect is refused, you disconnect, or you are disconnected from outside (for example kicked from the channel). Being kicked while the client was joining, or while it waited to reconnect, no longer makes it join the channel again.
- A message added to the cache twice (from ``THREAD_LIST_SYNC``'s recent messages, or :meth:`PrivateCall.fetch_message`) was stored twice, and deleting it removed only one copy, so it stayed in :attr:`Client.cached_messages`. The cache now holds one entry per message id, with the newer copy replacing the older one.
- A request that was waiting out a global rate limit while the client was closed and logged in again ended a global rate limit that began after the restart: when its own wait was over it reopened the new global lock, and requests went out while Discord still had the account rate limited. Each global rate limit now releases only the lock it closed.
- Requests that were already waiting on a global rate limit when the client was closed and logged in again were never sent, because the restart replaced the lock they waited on. They are now sent once the client has started again. If that start failed, each of them starts the client again itself, and raises that start's error if it fails.

Documentation
~~~~~~~~~~~~~~

- The documentation builds with Sphinx 8.1.3 instead of 4.4.0. The ``docs`` extra pins it and no longer lists the ``sphinxcontrib-*`` builders or the ``imghdr`` backport for Python 3.13, which Sphinx 8.1 brings in or no longer needs. Enum defaults in signatures still show as ``<Enum.member: value>``.

.. _vp2p3p5:

v2.3.5
-------

Header consistency: the browser version the client advertises now matches the
TLS fingerprint curl_cffi presents, and contexts built by hand for iOS, Android
or with a mismatched user agent are corrected or warned about. The
documentation site is published and revamped.

Behaviour Changes
~~~~~~~~~~~~~~~~~~

- API requests send ``Priority: u=1, i``, the value Chrome uses for ``fetch()`` calls, instead of ``u=0, i``, which is for page navigations.
- :attr:`HeadersContext.platform` is ``"macOS"`` when the info API reports ``"Mac OS X"``, so ``Sec-CH-UA-Platform`` carries the value Chrome sends. The super properties keep ``"Mac OS X"``.
- :class:`HeadersContext` with ``platform='iOS'`` sends Safari's headers (no ``Sec-CH-UA`` client hints) for every ``browser_type``. Android contexts use the curl_cffi Android profile closest to their version instead of the default one.
- :class:`HeadersContext` logs a warning when its user agent names a different platform or browser version than the context itself.

Fixes
~~~~~

- The browser version the client advertised didn't match its TLS fingerprint: :meth:`HeadersContext.default` put the latest stable Chrome (for example 159) in the ``User-Agent``, ``Sec-CH-UA`` and super properties while curl_cffi presented its newest Chrome profile (152 with curl_cffi 0.17, older with older versions). It now caps the advertised version at that profile, and logs when it does.
- Chromium contexts with a given version, such as :meth:`HeadersContext.desktop` and user-built ones, always used curl_cffi's newest Chrome profile. They now use the profile closest to their version. The desktop client's own user agent isn't rewritten, so if its Chromium is newer than every profile, the two still differ.
- On phones, the documentation site's landing page cut off its hero text, badges and install command at the right edge. It now fits the screen, and the top bars, headings, callouts and code blocks are more compact on small screens.
- :class:`HeadersContext` built for iOS sent Chromium's ``Sec-CH-UA`` client hints over Safari's TLS fingerprint. Every iOS browser is built on WebKit and sends neither, so iOS contexts now send Safari's headers whatever their ``browser_type``.
- :class:`HeadersContext` built for Android always used curl_cffi's default Android profile. It now uses the Android profile closest to its ``browser_major_version``.
- A :class:`HeadersContext` whose user agent named a different platform, or a different browser version, than its ``platform`` and ``browser_major_version`` went out without a word. It now logs a warning naming both, so contexts built by hand can be corrected. Such contexts are still accepted, as upstream accepts them.

Documentation
~~~~~~~~~~~~~~

- The documentation site is rebranded for this fork. It has a new landing page with feature overviews and a first client, a Guides section in its table of contents, and a quickstart rewritten for user accounts (token from an environment variable, the commands extension, next steps).

.. _vp2p3p4:

v2.3.4
-------

A follow-up to the v2.3.3 audit: the four bugs its wiki rewrite documented are
fixed, the wiki was rewritten in depth, and several docs and docstrings that
described behaviour the code doesn't have were corrected.

Behaviour Changes
~~~~~~~~~~~~~~~~~~

- The :exc:`DeprecationWarning` of :meth:`Client.edit_legacy_settings` now says to use :meth:`UserSettings.edit`; it named a ``Client.edit_settings`` that doesn't exist.

Fixes
~~~~~

- A request's fifth and last attempt slept before raising on a 429, a deferral (202) or a transient 5xx (about 9 seconds after a 5xx), and after a 5xx logged "attempt 6 of 5". It now raises as soon as a 429, a deferral (202) or a transient 5xx comes back. A 429 on the last attempt is still reported (:func:`on_http_throttle`, :meth:`Client.http_throttle_events`), and a global one still holds the other requests for its ``retry_after``.
- :class:`File` given ``bytes`` that weren't a file path (file contents passed by mistake) gave an error that didn't say what was wrong. It still raises the same exception type, with the same ``errno`` and ``filename``, and a message that says to use :class:`io.BytesIO`.
- :meth:`Role.edit` with ``position`` moved the role before validating the other arguments, so an invalid argument left the role moved. It now validates first.
- :meth:`ForumChannel.create_tag` assumed the new tag was the last one in Discord's answer and left :attr:`ForumTag.id` at ``0`` without a word when it couldn't read it. It now picks the tag the forum didn't have before (preferring one with the given name), and logs a warning if there's none.

Documentation
~~~~~~~~~~~~~~

- The wiki was rewritten in depth: new pages on installation, tokens and login, the architecture, channels and threads, guilds and members, users and relationships, presence, settings, interactions, applications and billing, and recipes.
- Corrected docstrings that described behaviour the code doesn't have: ``heartbeat_timeout`` (any gateway message counts, not only a heartbeat ACK), :exc:`RateLimited` (it is raised for global rate limits too), the password rule of :meth:`ClientUser.edit`, and :meth:`VoiceClient.move_to` (a timeout is logged, not raised).
- The FAQ's local-image embed example used ``embed=`` on :meth:`abc.Messageable.send`, which user accounts don't have; it now uses a webhook. The cache tuning guide now says that ``max_messages=None`` disables the message cache and that ``0`` means the default.

.. _vp2p3p3:

v2.3.3
-------

This release is mostly the November 2026 audit: a review of the whole library
against dolfies/discord.py-self and Rapptz/discord.py, with every fix covered by
a regression test. The report is ``docs/audit_2026-11.md`` in the repository.

New Features
~~~~~~~~~~~~

Ported from Rapptz/discord.py:

- :func:`on_raw_typing` and :class:`RawTypingEvent`: typing events including the ones :func:`on_typing` drops because the channel or the user isn't cached. Opt in with the new ``enable_raw_typing`` option of :class:`Client` (default ``False``), since typing events are frequent.
- :func:`on_raw_thread_update` and :class:`RawThreadUpdateEvent`: thread updates whether or not the thread is cached, which matters with the bounded thread cache.
- :attr:`ActivityType.unknown` (``-1``). It was already documented here but did not exist. A missing activity type still means :attr:`ActivityType.playing`.

Also new: ``hash()`` of a :class:`Widget`, and :attr:`FriendSuggestion.id`.

Behaviour Changes
~~~~~~~~~~~~~~~~~

- :attr:`Spotify.track_url` is an empty string for a local file, which has no track ID, and a warning is logged the first time. It used to return a URL ending in ``/None``.
- A member update whose user leaves out a field (``public_flags``, ``collectibles`` and so on) keeps the cached value instead of clearing it, and logs a warning the first time each field is missing.
- A custom theme color that is not a hex color is skipped (reported as ``0`` by :attr:`UserSettings.client_theme`) with a warning, the first time.
- :meth:`Client.close` logs a warning when other event handlers are still running. They are not cancelled; their HTTP requests fail from then on.
- An :class:`Activity` with type :attr:`ActivityType.unknown` is sent to Discord as "Playing", with a warning the first time, since Discord doesn't accept ``-1``.

- A gateway frame that cannot be decoded no longer raises out of the receive loop. It is logged as a warning, and the session resumes on a new connection; Discord replays the events after the last sequence. Repeated failures back off like any other reconnect.
- :meth:`Guild.audit_logs` with ``oldest_first=True`` now walks down from ``before`` (or the newest entry) to ``after`` (or the oldest entry) and buffers that range before yielding, because Discord returns entries newest first. Passing ``after`` limits the requests to the entries newer than it.
- Member list ``SYNC`` updates now respect :class:`MemberCacheFlags`: with ``joined`` off, they add only your own member and, with ``voice`` on, members in a voice channel, as every other member event does. Members already cached are still updated. A member skipped this way is still cached when they join voice, from the member data in the voice update; if Discord leaves that data out, :func:`on_voice_state_update` is not dispatched for them (as for any member never seen before).
- A ``USER_SETTINGS_PROTO_UPDATE`` with a settings type the protobuf package doesn't know is logged as a warning instead of raising :exc:`ValueError` in the parser.
- :meth:`LabelComponent.to_submit_dict` logs a warning when the label wraps a component of a type this version doesn't know, and submits that component's payload unchanged.
- :func:`ext.tasks.loop` with no interval (``@tasks.loop()``) now logs a warning (once per loop) when it starts without a ``count``, because it runs back to back. It still works as before.
- Passing ``request_guilds`` to :class:`Client` now emits a :exc:`DeprecationWarning`. It has been documented as deprecated since 2.1 and still works as an alias of ``guild_subscriptions``.
- :func:`on_raw_message_edit` now also fires for a partial update (for example the embeds of an unfurled link) of a message that is not cached. :attr:`RawMessageUpdateEvent.message` is ``None`` in that case, since there is nothing to build the message from; the IDs and :attr:`RawMessageUpdateEvent.data` are set.
- Reaction events keep :attr:`Reaction.normal_count` and :attr:`Reaction.burst_count` up to date, and a super reaction sets :attr:`Reaction.me_burst` instead of :attr:`Reaction.me`.
- :meth:`abc.Messageable.pins` with ``oldest_first=True`` fetches the whole requested range before yielding, because Discord only pages pins newest first.
- :meth:`abc.Connectable.connect` now disconnects and unregisters the voice client after any failure or a cancellation, not only after a timeout. The original exception is still raised.
- :meth:`Member.edit` on another member logs a warning when it is given fields that only apply to your own member (``avatar``, ``banner``, ``bio``, ``pronouns`` and the like). They were ignored without a word before, and still are not sent.
- ``Application.entitlements`` and :meth:`Client.fetch_entitlements` now send their ``exclude_consumed`` and ``sku_ids`` filters, so consumed entitlements are left out by default as documented.
- :class:`PermissionOverwrite` stores ``1`` and ``0`` as ``True`` and ``False``. They were accepted before but then left out of the overwrite.
- A member chunk request that has had no reply for 60 seconds (one second per 10,000 members above 600,000) is given up: its waiters get :exc:`InvalidData` (a :exc:`ClientException`), which :meth:`Guild.chunk` documents for a missing reply, and the next :meth:`Guild.chunk` or :meth:`Guild.fetch_members` call sends a new request. This also covers a single call, which used to wait forever. Every chunk received restarts the clock, so a slow but progressing request is not cut off.
- A ``HELLO`` or ``READY`` from the gateway that lacks its required fields is logged as a warning and the client reconnects. It used to raise out of :meth:`Client.connect`.
- An unavailable call (``CALL_DELETE`` with ``unavailable``) stays in the cache and on its channel, flagged :attr:`PrivateCall.unavailable`.
- |commands| Checks added with decorators run in the same order (top decorator first) on every copy of a command. Before, each copy, including the one made for every cog instance, reversed the order again.
- |commands| A :class:`~ext.commands.FlagConverter` value that touches the next flag (``-name:foo-age:3`` with ``prefix='-'``) keeps its last character.
- An answer from the client-properties info API without a user agent is not used; the client falls back to its own lookup, as it does for other unusable answers.
- ``opus.Encoder.encode`` pads a PCM buffer shorter than one frame with silence.
- |tasks| :meth:`ext.tasks.Loop.stop` called while the loop waits for its next iteration ends the loop at once, with no further iteration. It used to run one more iteration after the wait.
- The request that uses the last token of a rate limit bucket returns as soon as its response arrives. Waiting for the bucket to reset now happens in the background; requests made in the meantime still wait for the reset, as before.
- ``Guild.subscribe(typing=False)``, which unsubscribes from the guild, now also stops :meth:`Guild.is_subscribed` reporting it as subscribed, and a reconnect no longer subscribes to it again.
- :func:`on_raw_thread_member_remove` also fires for threads that are not cached (with the bounded thread cache, often threads that were evicted), as its documentation says it does regardless of the cache.
- A presence update carries a partial user: the fields it leaves out (``public_flags``, ``collectibles`` and others) are kept instead of being cleared, and no :func:`on_user_update` is dispatched for them. A member update, which carries the full user, is unchanged.
- :meth:`abc.Connectable.connect` waits for the new handshake when Discord moves the account while it is connecting, instead of raising :exc:`asyncio.CancelledError`. :meth:`VoiceClient.disconnect` during a handshake stops it, and the pending :meth:`~abc.Connectable.connect` raises :exc:`ClientException`.
- :func:`utils.escape_markdown` escapes a list marker that follows a blank line on its own line (the backslash used to go on the blank line, leaving the list active), and :func:`utils.remove_markdown` removes that ``-`` instead of the newline before it. Text such as ``<a<b:/x>`` is no longer treated as one angle-bracket link. A masked link whose URL part is longer than 4,096 characters, which no message or embed can hold, is no longer recognised as a link.
- :attr:`UserSettings.client_theme` reads the color and gradient angle from the custom theme settings when the installed ``discord_protos`` no longer has the old fields, and :meth:`UserSettings.edit` logs a warning for a ``client_theme`` value the schema can no longer store instead of failing.

Fixes
~~~~~

- DEBUG logs now redact ``billing_address_token``, which :meth:`Client.create_payment_source` sends. It used to be logged in clear.
- A ``GUILD_UPDATE`` that leaves out ``joined_at``, ``emojis``, ``stickers``, ``premium_subscription_count`` or ``max_presences`` no longer wipes them. Before, :attr:`Guild.joined_at` became ``None``, :attr:`Guild.emojis` and :attr:`Guild.stickers` became empty, and the other two were reset.
- :meth:`Guild.audit_logs` with ``oldest_first=True`` fetched the same entries again page after page. It now yields each entry once, oldest first, and honours ``after`` and ``before`` together.
- A gateway frame that could not be decoded (corrupt compressed data, invalid JSON or a non-object payload) escaped the receive loop and stopped the client. It is now logged as a warning and the session resumes on a fresh connection.
- Every ``PRESENCE_UPDATE`` for your own account raised :exc:`TypeError` inside the parser, so your own presence changes were never processed.
- :meth:`UserSettings.edit` raised :exc:`TypeError` when passed ``restricted_guilds`` (or another ``*_guilds`` privacy setting) as a list. When that setting was passed as ``MISSING``, the call silently dropped ``guild_progress_settings`` from the same edit.
- :meth:`UserSettings.edit` ignored ``guild_progress_settings=MISSING``, which is documented to reset the field.
- :meth:`Client.clear` after :meth:`Client.close` now lets the client start again. Before, the next :meth:`Client.start` never set up the event loop again, so no event (not even :func:`on_ready`) was dispatched. :meth:`Client.cache_stats` no longer raises on a closed client, including while an event handler is still running.
- A forwarded message's snapshot without ``edited_timestamp`` no longer raises :exc:`KeyError`.
- A section accessory or label component of a type this version doesn't know no longer makes ``to_dict()`` raise :exc:`AttributeError`; its payload is sent back unchanged.
- :meth:`ForumChannel.clone` can be called without ``category``, as documented. It raised :exc:`TypeError`.
- :attr:`Subscription.remaining` no longer raises :exc:`TypeError` for a past-due subscription without a grace period expiry; it uses the period end, or returns zero if that is missing too.
- :func:`utils.escape_markdown` with ``as_needed=True`` took quadratic time on long runs of ``*``, `````, ``_``, ``~`` or ``|`` (several seconds for 20,000 asterisks). Those characters are now handled in linear time, with the same output; the link pattern it shares with the other escape paths is unchanged.
- :meth:`UserSettings.edit` sent ``dismissed_contents`` and each :class:`GuildProgress`'s dismissed contents as raw bytes, which the protobuf JSON encoder reads as base64, so the values were lost (``[1]`` was sent as empty). They are now encoded correctly.
- Sending a message with Components V2 raised :exc:`NameError`, with or without ``flags``. When ``flags`` was passed, the caller's :class:`MessageFlags` object was also modified.
- ``edit(overwrites=...)`` on a guild channel raised :exc:`TypeError`: the mapping was sent along with the payload built from it.
- :meth:`abc.Messageable.pins` with ``oldest_first=True`` reversed each page on its own, so more than 50 pins came out of order.
- ``THREAD_LIST_SYNC`` dropped every thread member it carried, so :attr:`Thread.members` stayed empty after a sync.
- :attr:`PollAnswer.self_voted` was overwritten by every vote event: another user's vote cleared it and removing your own vote set it. A vote removal can no longer take :attr:`PollAnswer.vote_count` below zero.
- :meth:`Poll.copy` dropped ``multiple`` and ``layout_type``.
- A guild member's new avatar decoration (``GUILD_MEMBER_UPDATE``) was neither stored nor reported through :func:`on_member_update`.
- :meth:`Member.edit` with ``nick`` on your own member sent the nickname twice; the second request raised :exc:`Forbidden` on accounts without :attr:`Permissions.manage_nicknames`, after the nickname had already changed.
- :meth:`Role.edit` and :meth:`Guild.create_role` ignored ``secondary_colour=None``, ``tertiary_colour=None`` and a colour of ``0``.
- Reading your own :attr:`Member.status` or :attr:`Member.activities` before the client connected (for example in ``setup_hook`` after a persistence replay) raised :exc:`AttributeError`.
- A member list scrape that finished after a newer one for the same guild had started removed the newer one's registration, so its updates were dropped.
- A relationship in ``READY_SUPPLEMENTAL`` that references an unknown user is skipped instead of aborting the whole event.
- A failed or cancelled gateway handshake left its websocket open.
- Voice: a lost IP discovery reply during a reconnect made the voice connection wait forever; it now times out after 10 seconds. During :meth:`abc.Connectable.connect` the call then fails and disconnects, so it can be called again; a voice resume then gives up and disconnects, and the full reconnect after other close codes retries by itself. On Python 3.10 a timeout while waiting for the disconnect confirmation escaped :meth:`VoiceClient.disconnect` before the cleanup ran.
- An FFmpeg failure did not reach the ``after`` callback when the source was wrapped in :class:`PCMVolumeTransformer`. The piped-input writer thread no longer raises :exc:`AttributeError` when the source is cleaned up while it reads, and a source whose constructor raised no longer prints an ignored exception when collected.
- ``|``, ``&``, ``^`` and ``~`` raised :exc:`TypeError` on :class:`ApplicationCommandContext`, :class:`ApplicationIntegrationType` and :class:`AutoModPresets`.
- :class:`utils.SequenceProxy` (what :attr:`Client.guilds`, :attr:`Guild.members`, :attr:`Guild.roles` and others return) copied, and where sorted re-sorted, the whole collection on every index, iteration and membership test. It now does so once.
- :meth:`ScheduledEvent.edit` raised :exc:`NameError` when given a :class:`Object` as ``channel``, and :attr:`ScheduledEvent.privacy_level` was read from the event's status.
- A stage invite that lists members raised :exc:`NameError` when it was built.
- :attr:`ReadState.last_entity_id` raised :exc:`ValueError` for a guild without scheduled events.
- :class:`FriendSuggestion` could not be hashed or compared (it had no ``id``); it now has :attr:`FriendSuggestion.id`, the suggested user's ID.
- :attr:`PrivateCall.region` raised :exc:`AttributeError` when the call was created without a region; it is ``None`` then.
- :meth:`Client.edit_legacy_settings` raised :exc:`AttributeError` when given ``friend_source_flags``, and ignored empty flags and empty guild lists, so those settings could not be cleared.
- ``Application.bot`` was a plain :class:`User` instead of an :class:`ApplicationBot`. ``install_url`` returned ``None`` for an application with a custom install URL but no install parameters.
- ``SubscriptionPlan.preview_purchase`` sent the plan's ID as the SKU ID. ``SKU.edit`` and ``Application.create_sku`` raised :exc:`TypeError` when given content ratings or system requirements. ``SKUPrice.discounts`` was ``0`` for an item on sale for free. ``hash()`` of a ``BillingAddress`` raised :exc:`TypeError`.
- :class:`Activity` was unhashable. ``copy()`` raised :exc:`AttributeError` on a received :class:`CustomActivity` or :class:`HangActivity`.
- ``Connection.access_token`` was always ``None``, even when Discord sent one.
- :class:`SyncWebhook` raised :exc:`RuntimeError` instead of :exc:`DiscordServerError` after five server errors, and did not parse JSON bodies whose content type carries a charset.
- Audit log entries: the target of an ``invite_update`` entry raised :exc:`AttributeError`, and an AutoMod entry without a rule name, or role colours without a tertiary colour, raised :exc:`KeyError`.
- An ``AudioContext`` with a modification time of zero made :meth:`UserSettings.edit` raise :exc:`AttributeError`.
- :meth:`Embed.set_field_at` on an embed built with :meth:`Embed.from_dict` modified the dictionary it was built from.
- ``Attachment.save`` and ``Asset.save`` treated an unbuffered binary file (``buffering=0``) as a path.
- Files opened by the library from a path were left open when :meth:`abc.Messageable.send` rejected its arguments (more than 10 files, say).
- DEBUG logs now redact ``billing_address`` and ``bank``, which the payment source requests send.
- A webhook response with unparsable rate limit headers no longer raises after the request succeeded.
- |commands| ``max_concurrency`` with a bucket whose key changes while the command runs (``BucketType.role`` when the author's top role changes, ``BucketType.category`` when the channel moves) never released its slot.
- |tasks| Exception types added to a loop on the class (``MyCog.my_loop.add_exception_type``) were not applied to the loop of each instance.
- :meth:`UserSettings.edit` ignored ``client_theme=MISSING`` (documented to reset it) and ``client_theme=None``.
- With the ``discord_protos`` versions the requirements allow today, reading :attr:`UserSettings.client_theme` raised :exc:`AttributeError` for an account with a theme set, and setting one raised a protobuf ``ParseError``: the schema no longer has ``primary_color`` or ``background_gradient_angle``.
- A presence update whose user leaves out ``username`` raised :exc:`KeyError` in the parser.
- :meth:`Client.login` that failed outside ``async with`` or :meth:`Client.run` left its HTTP session open; it is now closed, and a later login opens a new one.
- Voice: a new UDP socket (after a voice server change) left the old one open, and the reader kept waiting on the old one for up to 30 seconds, which could make IP discovery time out. A state change right after the handshake checked for it could be missed, so a finished handshake timed out. Stopping the reader no longer waits for its 30 second poll either.
- |tasks| :meth:`ext.tasks.Loop.restart` called twice before the task ended raised :exc:`RuntimeError` from the second restart.
- :func:`utils.escape_markdown` and :func:`utils.remove_markdown` took quadratic time on some long inputs (17 seconds for ``'<a:/' * 20000``, a quarter of a second for a 4,000 character message). They are now linear.
- :class:`SyncWebhook` ignored ``thread`` when building the message it returns, so :attr:`SyncWebhookMessage.channel` was the parent channel; it now matches :class:`Webhook`.
- A ``CHANNEL_UPDATE`` for a group without ``recipients`` emptied :attr:`GroupChannel.recipients`. A repeated ``CHANNEL_RECIPIENT_ADD`` listed the user twice, and a removed recipient's nickname stayed in :attr:`GroupChannel.nicks`.
- :class:`Widget` could not be hashed (it defined ``==`` only).
- :attr:`ActivityType.unknown` was documented but did not exist, so using it raised :exc:`AttributeError`.
- Read states keyed by a guild (scheduled events, guild home, onboarding) stayed in the cache after leaving the guild.
- ``Application.entitlements`` with ``after`` and ``oldest_first=False`` requested every page back to the first entitlement, filtering them all out; it now stops at the first page that reaches past ``after``.
- An activity whose party has a ``null`` ID raised :exc:`AttributeError` while it was built.

.. _vp2p3p2:

v2.3.2
-------

New Features
~~~~~~~~~~~~

Ported from Rapptz/discord.py:

- :attr:`Message.interaction_metadata` and :class:`MessageInteractionMetadata`: which command, button or modal produced an application's message, who used it, and the user or message a context-menu command ran on. Discord sends this in place of the data :attr:`Message.interaction` reads, which keeps working.
- :func:`on_raw_presence_update` and :class:`RawPresenceUpdateEvent`: presence updates including members the cache does not hold. Opt in with the new ``enable_raw_presences`` option of :class:`Client` (default ``False``), since presence updates are the most frequent event.
- :meth:`Member.fetch_voice` fetches a member's voice state from the API instead of the cache. Discord only serves that endpoint to bot accounts, so on a user account it returns the cached voice state, or raises :exc:`ClientException` with ``fallback_to_cache=False``.
- Soundboard and voice channel effects:

  - :class:`SoundboardSound` and :class:`SoundboardDefaultSound`, :meth:`Client.request_soundboard_sounds` (asks the gateway for guilds' sounds, as the official client does when the soundboard is opened, and caches them), :attr:`Guild.soundboard_sounds`, :meth:`Guild.fetch_soundboard_sounds`, :meth:`Guild.create_soundboard_sound`, :meth:`SoundboardSound.edit`, :meth:`SoundboardSound.delete`, :meth:`Client.fetch_soundboard_default_sounds` and :meth:`VoiceChannel.send_sound`.
  - The :func:`on_soundboard_sound_create`, :func:`on_soundboard_sound_update` and :func:`on_soundboard_sound_delete` events.
  - :func:`on_voice_channel_effect` and :class:`VoiceChannelEffect` for emoji and sound effects in voice calls, in guilds and in private calls.
  - :class:`~ext.commands.SoundboardSoundConverter`, and the ``soundboard_sound_create``, ``soundboard_sound_update`` and ``soundboard_sound_delete`` audit log actions.

Behaviour Changes
~~~~~~~~~~~~~~~~~

- Debug logging no longer stores credentials. Raw gateway events, HTTP request and response bodies, and voice payloads are logged with the values of sensitive keys (``token``, ``auth_token``, ``analytics_token``, ``secret_key``, ``password``, ``new_password``, ``email``, ``phone`` and similar) replaced by ``[redacted]``. Webhook and interaction tokens are masked in logged URLs (including the 429 and deferred-request warnings) and rate-limit keys, and pre-signed upload URLs are masked too. Before, enabling DEBUG logging to a file recorded the READY payload's tokens, profile-edit passwords and the voice encryption key. The ``on_socket_raw_receive`` event (``enable_debug_events``) is unchanged and still delivers raw data to your own handler.
- Headers passed to a single request now override the client-wide ``extra_headers`` of the HTTP client. The client-wide headers used to win.
- A 429 response without a usable ``retry_after`` (and no ``Retry-After`` header) is retried after 1 second instead of immediately. With ``max_ratelimit_timeout`` below 1 second, such a response now raises :exc:`RateLimited`.
- The first time each cache (members, threads, presences) evicts entries because it reached its cap, the library logs it once at INFO, naming the cache.
- The package declares ``yarl`` (imported directly; it was only installed through aiohttp) and requires ``discord_protos`` 1.2.117 or newer, the oldest 1.x release, on which every :class:`UserSettings` property reads.
- The package metadata uses a PEP 639 license expression (``License-Expression: MIT``) instead of the deprecated license classifier; building from source needs setuptools 77 or newer.
- :attr:`Member.voice` (and the user equivalent for private calls) is ``None`` after a voice "leave" for a user the client never saw join; it used to be a voice state with no channel.
- :attr:`DMChannel.call` and :attr:`GroupChannel.call` are ``None`` once the channel is deleted, even if Discord sends no CALL_DELETE.
- Streams in a guild are forgotten when the client leaves or is removed from that guild.
- A private channel that READY_SUPPLEMENTAL sends malformed is left out of :attr:`Client.private_channels` (with a warning) instead of aborting the connection, and a malformed member is left out of its member chunk the same way.
- ``HeadersContext.default`` uses its manual fallback, instead of raising, when the info API answers without a browser version.
- Fetching manifest labels no longer adds ``application_id`` to the payload dicts it was given.
- Unknown keyword options passed to :class:`Client` (or :class:`~ext.commands.Bot`) are logged as a warning naming them, so a typo such as ``max_mesages`` no longer goes unnoticed. They are still ignored.
- ``Client(apm_tracing=True)`` now does what its documentation says: every request carries an ``X-Client-Trace-ID`` header and is logged at DEBUG with its APM trace URL. Before, the option was ignored.
- An exception raised inside :meth:`Client.on_error` is logged with the original error chained, instead of surfacing only as "Task exception was never retrieved".
- A CDN request (:meth:`Asset.read` and friends) that gets a 5xx raises :exc:`DiscordServerError`, a subclass of the :exc:`HTTPException` it raised before.
- Cancelling :meth:`VoiceClient.disconnect` while it waits for Discord's confirmation now raises :exc:`asyncio.CancelledError` after the cleanup, instead of returning normally.
- :attr:`ext.commands.Paginator.pages` no longer closes the page being built: lines added after reading it stay on that page, as they do in discord.py.
- :meth:`VoiceChannel.clone` and :meth:`StageChannel.clone` copy the channel's slowmode, NSFW flag, video quality and voice region too (they share one implementation now, as in discord.py), and cloning an announcement channel no longer sends a slowmode.
- A repeated ``GUILD_MEMBER_ADD`` for a member who is already cached is ignored: :func:`on_member_join` is not dispatched twice and :attr:`Guild.member_count` is not counted up twice.
- If a session's resume gateway answers the connection with a server error, the client identifies a new session on the default gateway instead of retrying that gateway.
- :attr:`Poll.duration` of a received poll is a whole number of hours.
- :class:`SystemChannelFlags` now includes :attr:`~SystemChannelFlags.emoji_added` (bit 256). Like the other system channel flags it is stored inverted, so a new ``SystemChannelFlags()`` has every notification turned off, including emoji notifications: its raw :attr:`~SystemChannelFlags.value` is 511, not 255. Code that builds flags from scratch for :meth:`Guild.edit` now also turns off emoji-added notifications unless it sets ``emoji_added=True``. Start from :attr:`Guild.system_channel_flags` to keep the current settings.

Fixes
~~~~~

- Credentials leaked into DEBUG logs: READY tokens, email and phone, profile-edit passwords, the voice ``secret_key``, webhook and interaction tokens in URLs (also in the 429 WARNING) and the signature of pre-signed upload URLs. They are now redacted (see Behaviour Changes).
- If the first connection attempt failed before a websocket existed, the reconnect handler raised :exc:`AttributeError` instead of retrying. It now retries with a fresh IDENTIFY.
- Webhooks created from a client (:meth:`Webhook.from_url` with ``client``, :meth:`Webhook.partial` with ``client``, webhooks fetched through the client and followed channels) failed on their first request if the client had not made a CDN request yet, because the lazily created aiohttp session did not exist. The session is now created on the webhook's first request.
- A private channel of an unknown type in READY_SUPPLEMENTAL aborted the connection, and one in :meth:`Client.fetch_private_channels` raised. Such channels are now skipped and logged at DEBUG.
- :meth:`ClientUser.edit` with ``accent_colour`` (or ``accent_color``) raised :exc:`AttributeError`.
- :meth:`SKU.is_released` raised :exc:`TypeError` when the SKU had a release date.
- :attr:`SystemChannelFlags.emoji_added` was missing from the flag set: it could not be set, read or iterated.
- :class:`PrivateUserFlags` did not accept or iterate the flags it inherits from :class:`PublicUserFlags`.
- :meth:`Guild.vanity_invite` built the :class:`Invite` from the vanity-URL payload instead of the full invite, losing its guild and channel data.
- The help commands of ``ext.commands`` raised :exc:`RuntimeError` when a single line (a long docstring or signature) was longer than a page. Such lines are now split across pages.
- ``HTTPClient.edit_profile``, upstream's name for ``edit_current_user``, was missing, so code that called the HTTP layer directly raised :exc:`AttributeError`.
- ``member.collectibles()`` raised :exc:`TypeError`: upstream exposes it as a method (as :meth:`User.collectibles` is), but :attr:`Member.collectibles` is a property here. The returned list can now also be called, so both forms work.
- A request retried after a server error or a per-route rate limit ignored a global rate limit that began in the meantime. Every attempt now waits for the global rate limit.
- :class:`ESRBRating` and :class:`PromotionType` were documented under ``discord`` but not exported from it. They are now.
- The installation docs installed the upstream library from PyPI. They now install this fork from its repository, and list the voice extra's real dependencies.
- The quickstart described its own example backwards (it responds only to the account's own messages), and ``examples/basic_voice.py`` used the unmaintained ``youtube_dl`` (now ``yt_dlp``).
- Leaving or being removed from a guild left its streams and stream server updates cached.
- A voice "leave" for a user the client never saw join stored a channel-less voice state, one per such event.
- Deleting a DM or group without a following CALL_DELETE kept its call cached.
- A private channel with a malformed entry in READY_SUPPLEMENTAL (for example a DM with no recipient) aborted the connection. It is now skipped with a warning.
- One malformed member in a member chunk lost the whole chunk, so :meth:`Guild.chunk` and :meth:`Guild.query_members` waited for their timeout. The malformed member is skipped with a warning.
- :meth:`Emoji.is_usable` raised :exc:`AttributeError` for a role-locked emoji when the client's own member was not cached. It returns ``False``.
- :attr:`Message.system_content` raised :exc:`IndexError` for a poll result message whose embeds were removed.
- An :class:`OptionChoice` for an option type other than string, integer or number had no ``value``, so reading it or its ``repr`` raised.
- The private store price of a free SKU on sale raised :exc:`ZeroDivisionError`.
- Fetching application manifest labels modified the payload dicts passed in.
- ``HeadersContext.default`` raised when the info API answered without a browser version; it now falls back to the manual build-number and browser-version lookup, as it does when the API is down.
- Internal waits that time out (the voice connection handshake) no longer leave a task waiting forever.
- The documented ``apm_tracing`` option of :class:`Client` was never read; only an undocumented ``trace`` key enabled tracing. Both now work.
- A rate-limited response with ``X-Ratelimit-Remaining`` but no usable reset header raised :exc:`KeyError`; a 1 second window is assumed.
- A webhook 429 whose body lacked a numeric ``retry_after`` raised :exc:`KeyError` or :exc:`TypeError`; the ``Retry-After`` header or a 1 second wait is used.
- The gateway send rate limiter used the wall clock, so a clock step backwards (NTP, a resumed VM) could stall sends for as long as the step.
- A repeated voice HELLO started a second heartbeat thread without stopping the first.
- :meth:`~ext.commands.Cooldown.get_retry_after` could return a negative delay for a cooldown with a rate of 0.
- Components of unknown types are logged at DEBUG when they are skipped.
- :class:`ActivityFlags`, :class:`AttachmentFlags`, :class:`EmbedFlags`, :class:`RoleFlags` and the array flag bases had no ``__slots__``, so each instance carried a ``__dict__``.
- :class:`BulkBanResult` was documented under ``discord`` but not exported from it.
- Deprecation warnings from deprecated properties and constructors pointed at ``<sys>:0`` instead of the line that used them.
- A gateway receive timeout left the old socket open while reconnecting.
- The ``repr`` of activities now includes their platform.

.. _vp2p3p1:

v2.3.1
-------

Behaviour Changes
~~~~~~~~~~~~~~~~~

- A :class:`File` made from an open file object uses only the file's base name as its filename. It used to send the full local path (for example ``/home/user/private/report.txt``) as the attachment name.
- Naive datetimes passed as ``before`` to :meth:`abc.Messageable.pins` and ``archived_threads`` are read as local time, as :meth:`abc.Messageable.history` already does. They were sent without an offset, so Discord read them as UTC.
- Unexpected errors from :meth:`Message.delete` with ``delay`` (and ``delete_after``) are logged as warnings instead of surfacing as "Task exception was never retrieved".

Fixes
~~~~~

- :meth:`ScheduledEvent.users` with ``before`` or ``after`` raised :exc:`KeyError`, and with ``limit=None`` it stopped at the user count from when the event was fetched.
- :meth:`abc.Messageable.search` re-applied ``offset`` on every page, skipping that many results each time, and failed when a page ended with an empty entry.
- :meth:`abc.Messageable.greet` with ``mention_author`` modified the :class:`AllowedMentions` object it was given.
- ``nonce=0`` (or any falsy nonce) was silently dropped from sent messages.
- :meth:`Embed.from_dict` shared the input's field list, so :meth:`Embed.add_field` modified the caller's dict.
- A member chunk or query reply that arrived before the caller started waiting was lost, and the call waited for its 30 second timeout.
- :class:`~ext.commands.Greedy` arguments followed by trailing whitespace received a phantom ``None`` argument, which raised outside the command error handling for most converters.
- :func:`ext.tasks.loop` raised :exc:`TypeError` when ``time`` mixed aware times from different time zones.
- Cloud uploads no longer assume file index 11 when Discord omits an attachment's ``id``.

.. _vp2p3p0:

v2.3.0
-------

New Features
~~~~~~~~~~~~~

- :meth:`Client.http_retry_events` reports HTTP requests the library retried after a 5xx gateway error or a connection error (timeout, reset), per route, alongside the 429 throttles in :meth:`Client.http_throttle_events`. A request that was seconds slower than usual with no 429 recorded was most likely retried here.
- Frecency and favorites settings (ported from dolfies/discord.py-self#896): :meth:`Client.fetch_frecency_settings`, :attr:`Client.frecency_settings`, :class:`FrecencySettings` (favorite GIFs, stickers, emojis and soundboard sounds, plus usage frecency) with :meth:`FrecencySettings.edit`, and the :func:`on_frecency_settings_update` event.
- Profile styling (ported from dolfies/discord.py-self#934): display name styles, collectibles and pronouns on :class:`Member` and :class:`ClientUser`, :meth:`ClientUser.edit_profile`, and new ``edit()`` parameters such as ``display_name_font``, ``display_name_effect``, ``display_name_colours``, ``nameplate_sku_id``, ``avatar_decoration_sku_id`` and ``pronouns``. ``ClientUser.edit(avatar_decoration=...)``, which upstream removed, still works here but is deprecated in favour of ``avatar_decoration_sku_id``.
- Add the ``eager_dispatch`` option to :class:`Client` (opt-in, default ``False``, Python 3.12+). Event handler tasks start eagerly, so a handler runs inside the dispatch up to its first ``await``. Handlers that usually return early are about 8-13% faster per message; handlers that always await are unchanged. On older Python versions the option logs a warning and is ignored.

Performance
~~~~~~~~~~~

- Message objects skip building empty ``embeds``, ``attachments``, ``reactions``, ``sticker_items`` and mention lists.
- Unhandled dispatches, presence updates with no ``presence_update`` listener, and the subscription batch-size check are cheaper.
- Rate-limit bucket sweeps run at most every 30 seconds instead of on every new bucket.
- Voice audio levels are computed without a per-sample Python loop, and Opus encode/decode no longer round-trip through Python lists.
- Interaction and autocomplete contexts are released when their event arrives, so the bounded caches only hold in-flight requests.
- Cache persistence snapshots are written one guild per record and replayed one guild at a time, yielding to the event loop as they go. Replaying a 500k-member snapshot with the default caps peaked at 128 MiB instead of about 2 GiB, and no longer blocks other clients in the same process. Snapshots in the old format still load and are converted on the next write.

Behaviour Changes
~~~~~~~~~~~~~~~~~

- HTTP requests retried after a 5xx gateway error or a connection error are logged as warnings (route, reason, delay and attempt). These retries used to happen silently. Cloud upload retries are logged the same way.
- :meth:`TextChannel.purge` no longer re-deletes messages that were already removed.
- ``Guild.audit_logs(limit=...)`` now honours ``limit``. Before, the limit was reduced by the number of response keys, not entries, so more entries than requested could be returned.
- :meth:`GuildChannel.move` with ``category=None`` now positions the channel among top-level channels.
- Slash command options: an unknown option name is logged as a warning (it is still ignored). A boolean option given ``"false"``, ``"0"`` or ``"no"`` is now ``False``.
- Connecting to voice (:meth:`abc.Connectable.connect`) raises after its fifth failed handshake instead of reporting success.
- :meth:`UserSettings.edit` with ``MISSING`` for ``restricted_guilds``-style fields or ``soundboard_volume`` resets the field, instead of raising or setting the volume to 0.
- Cache snapshots over 256 MiB are no longer written.
- Calling :meth:`Client.start` (or :meth:`Client.run`) on a closed client logs a warning and returns, instead of making a login request and then doing nothing. Create a new client or call :meth:`Client.clear` to run again.
- :meth:`Client.login` raises :exc:`LoginFailure` for an empty token without making a request.
- :meth:`Client.change_presence` raises :exc:`ClientException` with an explanation when called before the gateway is connected (it was an ``AttributeError``).
- Failures while unloading extensions or running an extension's ``teardown`` are logged as warnings rather than at debug level.
- Gateway reconnects: a session that stayed up for at least 60 seconds before failing starts a fresh backoff. A connection reset resumes immediately once; if resets keep happening, the client backs off instead of reconnecting in a tight loop. Connection resets are recognised on every platform, not just macOS and Windows.
- Voice handshake retries use a jittered backoff rather than a fixed linear delay, so accounts recovering from one voice outage don't retry in lockstep.
- Gateway session invalidation: after an invalid session, the client waits a random 1-5 seconds before resuming (``d`` true) or re-identifying (``d`` false), as Discord asks, instead of reconnecting at once. A re-identify starts at the default gateway rather than the one the dead session used.
- Close codes 4007 (invalid sequence) and 4009 (session timed out) re-identify immediately instead of trying a RESUME Discord will reject.
- A RESUME is only attempted when a session id is known; otherwise the client identifies.
- Reconnect requests that keep arriving without a healthy session in between (after three in a row) now back off instead of reconnecting immediately each time.
- :meth:`Client.close` is no longer cancelled by a caller that stops waiting for it (``asyncio.wait_for(client.close(), ...)``); a later call completes normally. A failure closing the gateway no longer skips closing the HTTP client, and the ready sequence is cancelled so ``on_ready`` does not fire on a closed client.
- A failed guild subscription send is retried with a growing delay (up to 30 seconds) and logged, instead of retrying twice a second with debug-level logging only.
- Editing a message with more than 10 ``attachments`` (:meth:`Message.edit`, and webhook message edits) raises :exc:`ValueError` up front, as sending already did for ``files``, instead of failing with an HTTP error.

Fixes
~~~~~

- :meth:`HeadersContext.fetch_api_properties` now sends its ``release_channel``, ``browser`` and ``platform`` filters; they were built but never sent, so every request returned the default properties. :meth:`HeadersContext.default` takes the platform and browser from the returned properties instead of assuming Windows and Chrome, and waits up to 10 seconds (was 3) for the info API before falling back to manual retrieval. (Ported from dolfies/discord.py-self#939.)
- Member list scraping (:meth:`Guild.fetch_members` without moderation permissions) logs a warning when Discord never sends the member list for the requested ranges, instead of returning an empty list with no explanation (dolfies/discord.py-self#907).
- The ``sync_presence`` documentation now states that it does not affect :meth:`Client.change_presence`, which updates your settings unless ``edit_settings=False`` is passed (dolfies/discord.py-self#946).
- Two concurrent chunk or ``query_members`` requests could share a nonce, and the second one hung until its timeout. Nonces are now unique within a millisecond.
- A subscription sent while an earlier batch was in flight could be dropped.
- Closing the client before the fresh ``READY`` could overwrite a restored cache snapshot with an empty one.
- A cancelled webhook send could leave its webhook locked, so later sends hung. Connection resets are now retried on Linux as well.
- The ``max_concurrency`` limit could be exceeded with ``wait=True``.
- A paused voice player was not cleaned up when replaced by a new :meth:`VoiceClient.play` call.
- Queued rate-limit refreshes slept and reset the bucket once per waiting request.
- Mixing :class:`CloudFile` and local :class:`File` objects in one send gave the local file the wrong attachment ID.
- :class:`CloudFile` uploads dropped the spoiler flag, and :attr:`File.size` ignored the buffer's starting offset.
- Interaction-related caches could evict in-flight entries, and :attr:`Interaction.message` no longer caches a ``None`` lookup.
- MP4 files were not detected as video.
- ``UserExperiment.from_holdout`` treated bucket 0 as unassigned.
- A subscription flush that kept failing could recurse until :exc:`RecursionError` (about 1000 failed sends) when the pending batch was close to the size limit.
- A member chunk request that failed to send, or that belonged to a session that was reset, stayed registered, so every later :meth:`Guild.chunk` call joined it and waited forever. Pending requests now fail with :exc:`ClientException` when the session resets.
- ``READY`` waited for each stalled guild's chunk timeout one after another; the timeouts now run from a common start, so many stalled guilds delay it by at most the longest one.
- Building an :exc:`HTTPException` from an unusual error payload (a list or string where an object was expected, a non-numeric ``payment_id``) could raise a different exception and hide the real HTTP error.
- JSON responses with a ``charset`` in their content type were returned as text, and an unknown charset raised :exc:`LookupError` instead of returning the body.
- A rate-limit response with a JSON list as its body, or a deferred ``202`` with a very large ``retry_after``, no longer crashes or stalls the route; the latter honours ``max_ratelimit_timeout``.
- :attr:`Member.top_role` raised :exc:`TypeError` when the ``@everyone`` role was not cached, and :class:`~ext.commands.Range` accepted ``nan``. The ``Timestamp`` converter raises :exc:`~ext.commands.BadArgument` for timestamps too large to represent.
- A failure in a :meth:`ext.tasks.Loop.before_loop` coroutine now reaches the loop's error handler instead of being lost.
- Requests built with a ``None`` ID now log a warning naming the missing parameter.
- A partial ``MESSAGE_UPDATE`` (such as an embed-only link unfurl) dropped :func:`on_message_edit` and left the cached message stale whenever an edit listener was registered. It now updates the cache and dispatches the event.
- :attr:`Message.guild_id` was documented but never set for messages in guild channels, so reading it raised :exc:`AttributeError`.
- Reloading an extension whose old version also fails to set up again could leave half of its cogs registered, so it could be neither loaded nor unloaded until a restart. The leftovers are now removed and the original error is raised.
- Restarting a client after :meth:`Client.clear`, two requests racing at startup, and a failed login attempt could leave the HTTP client broken, with a leaked session, or with an unverified token set. :meth:`Client.clear` also failed when called before login, and each :meth:`Client.run` added another log handler, doubling every log line.
- An audio source passed to ``FFmpegPCMAudio(..., pipe=True)`` that raised while being read left playback hanging with no error; ffmpeg now sees end of input. A closed stderr pipe no longer spins a thread at full CPU, probing a stalled input no longer leaves an ffmpeg process running, and waiting for a killed ffmpeg process is bounded.
- :class:`Thread` objects missing ``message_count`` or ``member_count`` no longer abort the event they arrive in, and timestamps ending in ``Z`` parse on Python 3.10.

.. _vp2p2p0:

v2.2.0
-------

Performance and Memory
~~~~~~~~~~~~~~~~~~~~~~~

- Massively optimize hot paths across the library: O(1) message cache lookups, no-op suppression for member/thread/presence updates, lazy ``MESSAGE_UPDATE`` parsing, cached HTTP headers and route keys, precompiled regular expressions, and more
- Add caps to every cache, all configurable — see the new :doc:`cache tuning guide <cache_tuning>`:
    - ``max_member_cache`` / ``max_total_member_cache`` bound the member caches (LRU eviction; you, voice members, and active members are protected)
    - ``max_thread_cache`` / ``max_total_thread_cache`` bound the thread caches (joined threads are protected)
    - ``max_guild_presence_cache`` / ``max_presence_cache`` bound the presence stores
- Add ``gc_freeze`` (default enabled) to reduce garbage collector pauses on large accounts
- Importing ``discord`` no longer loads ``aiohttp``; it is loaded on demand for CDN access and webhooks, saving startup time and idle memory
- Fix several leaks: voice states on call deletion, guild settings and read states on guild removal, orphaned presences, and unbounded interaction caches

New Features
~~~~~~~~~~~~~

- Add :meth:`Client.cache_stats` and :class:`CacheStats` for live cache utilization, effectiveness counters, dispatch backlog, and event loop health
- Add the :func:`on_dispatch_backlog` event and the ``dispatch_backlog_warning`` option, making slow event handlers visible instead of silently accumulating queued events
- Add opt-in cache persistence via the ``persistence_path`` option: caches are saved to disk on ready and replayed on the next startup, making restarts effectively instant without re-scraping member lists; see :meth:`Client.write_persistence`
- Add the ``persistence_max_age`` option to control how old a persisted snapshot may be before it is ignored
- Harden cache persistence: snapshots are written with owner-only permissions via unique temporary files, writes are serialised, background write tasks are retained, and decompression is size-capped

Rate-Limit Correctness and Telemetry
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Add :func:`on_http_throttle` and :meth:`Client.http_throttle_events`: throttles are absorbed internally (sleep + retry), so the library now records every wire-level 429 per route and pushes an event the moment one happens — real throttle pressure is visible without instrumenting the HTTP session
- Shared-scope 429s (``x-ratelimit-scope: shared`` — the account-wide reaction and send buckets) now gate all routes via the global lock
- Fix a deadlock: a request cancelled while sleeping out a shared-scope cooldown left the global lock cleared forever; the release now runs in a ``finally``
- Harden hostile 429/202 bodies: ``NaN``/``Infinity`` ``retry_after`` raises :class:`RateLimited` instead of hanging the event loop, string values coerce, negatives clamp to zero
- Add :meth:`Client.http_route_latencies`: per-route latency EWMA — the congestion signal for accounts whose sends are queued server-side instead of being 429'd
- Add ``examples/lane_governor.py``: a drop-in pacing governor implementing the validated three-lane recipe (serialized account-global send/react/click lanes, jitter, x2 backoff on throttles, bounded probe-down, shared-scope pauses, EWMA congestion watch)

v2.1.0
-------

Due to the enormous amount of changes in this release, some minor changes may be omitted from this changelog. Please refer to the documentation for more details on specific features.

New Features
~~~~~~~~~~~~

- Add new flags to :class:`ApplicationFlags`, :class:`PublicUserFlags`, :class:`MessageFlags`, :class:`MemberFlags`, :class:`ChannelFlags`, and more
- Support new :class:`MessageType` values, update :attr:`Message.system_content` accordingly
- Support new :class:`ConnectionType` values
- Overhaul rich presence, adding support for viewing and sending all activity fields (including many new fields)
    - New activity type: :attr:`ActivityType.hang`, supported via :class:`HangActivity`
    - New classes: :class:`ActivityParty`, :class:`ActivityAssets`, :class:`ActivitySecrets`, and :class:`ActivityTimestamps`
    - Deprecated :class:`Game` and :class:`Streaming` in favour of :class:`Activity`
    - Made :class:`Spotify` constructible and sendable via :meth:`Client.change_presence`
    - Add :meth:`Client.proxy_external_application_assets` to proxy external assets for rich presence

- Support read states
    - New low-level interface: :class:`ReadState`
    - Access all read states from :attr:`Client.read_states` and access per-channel read states via the :attr:`TextChannel.read_state` attribute
    - Add rich attributes: :attr:`TextChannel.acked_message_id`, :attr:`TextChannel.acked_message`, :attr:`TextChannel.acked_pin_timestamp`, :attr:`TextChannel.mention_count`, and :attr:`TextChannel.last_viewed_timestamp`
    - Add :meth:`abc.Messageable.unack` to unacknowledge all messages in a channel
    - Add :meth:`Client.bulk_ack` to acknowledge multiple read states at once

- Support experiments
    - Add :class:`UserExperiment` and :class:`GuildExperiment`
    - Access user experiments via :attr:`Client.experiments` and guild experiments via :attr:`Client.guild_experiments`
    - Add :func:`Client.get_experiment` helper and :meth:`Client.fetch_experiments` coroutine

- Add message search functionality
    - Search guilds with :meth:`Guild.search`
    - Search channels with :meth:`abc.Messageable.search`

- Add support for the new username system (also known as "pomelo")
    - Add :func:`User.is_pomelo` to check if a user has been migrated
    - Add :attr:`User.global_name` to get their global nickname or "display name"
    - Update :attr:`User.display_name` and :attr:`Member.display_name` to understand global nicknames
    - Update ``__str__`` for :class:`User` to drop discriminators if the user has been migrated
    - Update :meth:`Guild.get_member_named` to work with migrated users
    - Update :attr:`User.default_avatar` to work with migrated users
    - Update :meth:`ClientUser.edit` to allow migrating and changing global names
    - |commands| Update user and member converters to understand migrated users

- Add GCP uploads
    - Allows pre-uploading files to Google Cloud Storage for faster file sending
    - Supports uploading in parallel and allows reusing previously uploaded files
    - Allows sending files up to 500 MiB each (Nitro only)
    - Implemented via :class:`CloudFile` and :meth:`abc.Messageable.upload_files`
    - The :class:`CloudFile` instances can be used in place of :class:`File` instances when sending messages

- Support application command fetching V3
    - Add :meth:`abc.Messageable.application_commands` and :meth:`Guild.application_commands` to get all application commands in a guild or private channel
    - Alias and deprecate all old application command fetching methods
    - It is highly recommended that the result of this method is cached to avoid rate limits

- Support hubs
    - Add :class:`DirectoryChannel`, :class:`DirectoryEntry`, and relevant methods for fetching and creating
    - Add :attr:`Guild.hub_type`
    - Add :meth:`Client.join_hub_waitlist`, :meth:`Client.lookup_hubs`, and :meth:`Client.join_hub`

- Support friend suggestions
    - Add :class:`FriendSuggestion` and :attr:`Client.friend_suggestion_count`
    - Add :meth:`Client.friend_suggestions`
    - Add new events, :func:`on_friend_suggestion_add` and :func:`on_friend_suggestion_remove`

- Support OAuth2 authorizations
    - Add :meth:`Client.oauth2_tokens`, :meth:`Client.fetch_authorization`, :meth:`Client.create_authorization`

- Heavily improve guild subscriptions
    - [BREAKING] Remove ``Guild.request`` method; use :meth:`Guild.subscribe` instead
    - Allow disabling auto guild subscription via ``guild_subscriptions`` parameter in :class:`Client`
    - Add :func:`Guild.is_subscribed` and :func:`Guild.is_subscribed_to` to check if the client is subscribed to a guild
    - Add :meth:`Guild.subscribe` and :meth:`Guild.subscribe_to` to allow manually managing guild subscriptions

- [BREAKING] User notes handling is now entirely rewritten
    - The ``UserNote`` class is removed; notes are now represented as strings
    - ``Client.notes`` is renamed to :meth:`Client.fetch_notes` for forward-compatibility

- Update various payment and billing related models to add new fields
    - [BREAKING] Remove ``Payment.refund`` as it is no longer supported by the API
    - Add ``BRAINTREE_KEY``, ``STRIPE_KEY``, and ``ADYEN_KEY`` to package exports

- Add ``message_send_cooldown`` and ``thread_create_cooldown`` attributes to the :meth:`abc.Messageable.typing` context manager.
- Add :meth:`Client.channel_affinities` to get channel affinities and :meth:`Client.premium_affinities` to get premium user affinities
- Add various new fields to :class:`Application` and :class:`PartialApplication`, update implementations to match API
- Allow passing ``activities``, ``afk``, and ``idle_since`` to :class:`Client` for initial presence setup
- Add :func:`Client.is_afk` and :attr:`Client.idle_since` helpers
- Allow passing ``preferred_rtc_regions`` to :class:`Client` to override Discord's suggested RTC regions
    - [BREAKING] Rename ``Client.preferred_voice_regions`` to :attr:`Client.preferred_rtc_regions` to match the API
    - [BREAKING] Rename ``Client.fetch_preferred_voice_regions`` to :meth:`Client.fetch_preferred_rtc_regions` to match the API
    - [BREAKING] Remove ``preferred_region`` from :meth:`Client.change_voice_state` and :meth:`Guild.change_voice_state`
    - Allow setting the :attr:`Client.preferred_rtc_regions` property after initialisation

- Allow passing ``canary`` to :class:`Client` to use the canary API
- Allow passing ``timezone`` to :class:`Client` to configure the timezone broadcasted to Discord
- Add :class:`Tutorial` and :attr:`Client.tutorial` to access new user tutorial information
- Add ``with_permissions`` to :meth:`Client.fetch_invite`
- Add :meth:`Client.create_invite` and :meth:`Client.revoke_invites` to create and revoke friend invites
- Allow :meth:`Client.create_group` to create a group channel with only one other recipient
- [BREAKING] Rename ``Client.relationship_activity_statistics`` to :meth:`Client.global_activity_statistics` to better reflect its purpose
- Add :meth:`Client.user_offer` to replace deprecated :meth:`Client.trial_offer`
- Add :meth:`Client.report_unverified_application` to report game detection issues
- Add :meth:`Client.recent_avatars` to get recently used avatars
- Add :meth:`Guild.query_recent_members` to fetch members who recently joined
- Add various new fields to :class:`UserProfile` and :class:`MemberProfile`
    - Note that nearly all fields are unavailable if the user has blocked the client user. This can be determined with :func:`UserProfile.is_blocker`

- Add :attr:`DefaultAvatar.pink` for new pink default avatars
- Add :meth:`Colour.pink` to get the pink default avatar colour
- Add support for voice messages (:issue:`9358`)
    - Add :attr:`Attachment.duration` and :attr:`Attachment.waveform`
    - Add :meth:`Attachment.is_voice_message`
    - This does not support *sending* voice messages yet

- Add support for :attr:`TextChannel.default_thread_slowmode_delay`
- Add support for :attr:`ForumChannel.default_sort_order`
- Add support for ``default_reaction_emoji`` and ``default_forum_layout`` in :meth:`Guild.create_forum`
- Add support for ``widget_channel``, ``widget_enabled``, and ``mfa_level`` in :meth:`Guild.edit`
- Add various new :class:`Permissions` and changes
- Add support for ``with_counts`` parameter to :meth:`Client.fetch_guilds`
- Add new :meth:`Guild.get_emoji` helper
- Add :attr:`Guild.max_stage_video_channel_users` and :attr:`Guild.safety_alerts_channel`
- Add support for ``raid_alerts_disabled`` and ``safety_alerts_channel`` in :meth:`Guild.edit`.
- Add support for Polls (:issue:`9759`).
    - Polls can be created using :class:`Poll` and the ``poll`` keyword-only parameter in various message sending methods
    - Add :class:`PollAnswer` and :class:`PollMedia`
    - Add :meth:`Message.end_poll` method to end polls
    - Add new events, :func:`on_poll_vote_add`, :func:`on_poll_vote_remove`, :func:`on_raw_poll_vote_add`, and :func:`on_raw_poll_vote_remove`

- Voice handling has been completely rewritten to fix many bugs
- Add support for :attr:`RawReactionActionEvent.message_author_id`
- Add support for :attr:`AuditLogAction.creator_monetization_request_created` and :attr:`AuditLogAction.creator_monetization_terms_accepted`
- Add support for :class:`AttachmentFlags`, accessed via :attr:`Attachment.flags`
- Add support for :class:`RoleFlags`, accessed via :attr:`Role.flags`
- Add support for :attr:`ChannelType.media`, accessed via :meth:`ForumChannel.is_media`
- Add shortcut for :attr:`CategoryChannel.forums`.
- Add encoder options to :meth:`VoiceClient.play`
- Add optional attribute ``integration_type`` in :attr:`AuditLogEntry.extra` for ``kick`` or ``member_role_update`` actions
- Add support for reading burst reactions
    - Add :attr:`Reaction.normal_count`
    - Add :attr:`Reaction.burst_count`
    - Add :attr:`Reaction.me_burst`

- Add ``scheduled_event`` parameter for :meth:`StageChannel.create_instance`
- Add support for auto mod members
    - Add ``type`` keyword argument to :class:`AutoModRuleAction`
    - Add :attr:`AutoModTrigger.mention_raid_protection`
    - Add :attr:`AutoModRuleTriggerType.member_profile`
    - Add :attr:`AutoModRuleEventType.member_update`
    - Add :attr:`AutoModRuleActionType.block_member_interactions`

- Add support for getting/fetching threads from :class:`Message`
    - Add :attr:`PartialMessage.thread`
    - Add :attr:`Message.thread`
    - Add :meth:`Message.fetch_thread`

- Add support for adding forum thread tags via webhook
- Add :attr:`Locale.latin_american_spanish`
- Add support for setting voice channel status
- Add support for guild incidents
    - Updated :meth:`Guild.edit` with ``invites_disabled_until`` and ``dms_disabled_until`` parameters
    - Add :attr:`Guild.invites_paused_until`
    - Add :attr:`Guild.dms_paused_until`
    - Add :meth:`Guild.invites_paused`
    - Add :meth:`Guild.dms_paused`

- Add support for :attr:`abc.User.avatar_decoration`
- Add support for GIF stickers
- Add support for bulk banning members via :meth:`Guild.bulk_ban`
- Add ``reason`` keyword argument to :meth:`Thread.delete`
- Add support for reaction types to raw and non-raw models
- Add support for message forwarding
    - Adds :class:`MessageReferenceType`
    - Adds :class:`MessageSnapshot`
    - Adds ``type`` parameter to :class:`MessageReference`, :meth:`MessageReference.from_message`, and :meth:`PartialMessage.to_reference`
    - Add :meth:`PartialMessage.forward`ionCallbackResponse.resource` will be different

- Add :attr:`PartialWebhookChannel.mention` attribute
- Add richer :meth:`Role.move` interface
- Add support for :class:`EmbedFlags` via :attr:`Embed.flags`

- Add :attr:`ForumChannel.members` property
- Add :attr:`PartialMessageable.mention`

- Add support for purchase notification messages
    - Add new type :attr:`MessageType.purchase_notification`
    - Add new models :class:`GuildProductPurchase` and :class:`PurchaseNotification`
    - Add :attr:`Message.purchase_notification`

- Add ``category`` parameter to :meth:`.abc.GuildChannel.clone`
- Parse full message for message edit event
    - Adds :attr:`RawMessageUpdateEvent.message` attribute
    - Potentially speeds up :func:`on_message_edit` by no longer copying data

- Allow passing ``None`` for ``scopes`` parameter in :func:`utils.oauth_url`
- Add :attr:`Guild.dm_spam_detected_at` and :meth:`Guild.is_dm_spam_detected`
- Add :attr:`Guild.raid_detected_at` and :meth:`Guild.is_raid_detected`
- Add :meth:`Client.fetch_sticker_pack`
- Add :meth:`Guild.fetch_role`
- Add new :class:`Attachment` fields
- Add :attr:`Member.guild_banner` and :attr:`Member.display_banner`
- Add support for guild tags (also known as primary guilds)
    - This is through the :class:`PrimaryGuild` class
    - You retrieve this via :attr:`Member.primary_guild`

- Add support for the new pins endpoint
    - This turns :meth:`abc.Messageable.pins` into an async iterator
    - The old eager behaviour of using ``await`` is still supported, but is now deprecated

- Add support for guild onboarding
    - Completing onboarding is still not supported

- Add support new gradient and holographic role colours 
- Add :attr:`Locale.language_code` attribute 
- Add support for guest invites
- Add :attr:`File.uri` to get the ``attachment://<filename>`` URI of a file
- Add ability to create a media-only forum channel via ``media`` parameter in :meth:`Guild.create_forum`
- Add new colours from the new Discord themes 
    - This updates the old :meth:`Colour.dark_theme`, :meth:`Colour.light_theme`, :meth:`Colour.light_embed` and :meth:`Colour.dark_embed`
    - This adds :meth:`Colour.ash_theme`, :meth:`Colour.ash_embed`, :meth:`Colour.onyx_theme`, and :meth:`Colour.onyx_embed`

- |tasks| Add ``name`` parameter to :meth:`~ext.tasks.loop` to name the internal :class:`asyncio.Task`
- |commands| Add fallback behaviour to :class:`~ext.commands.CurrentGuild`
- |commands| Add logging for errors that occur during :meth:`~ext.commands.Cog.cog_unload`
- |commands| Add support for :class:`typing.NewType` and ``type`` keyword type aliases
- |commands| Add support for positional-only flag parameters
- |commands| Add support for channel URLs in ChannelConverter related classes
- |commands| Add :attr:`BadLiteralArgument.argument <ext.commands.BadLiteralArgument.argument>` to get the failed argument's value
- |commands| Add :attr:`Context.filesize_limit <ext.commands.Context.filesize_limit>` property
- |commands| Add support for :attr:`Parameter.displayed_name <ext.commands.Parameter.displayed_name>`

Bug Fixes
~~~~~~~~~

- Fix TLS fingerprinting issues causing unnecessary CAPTCHA challenges and blocked requests
- Fix the type of :attr:`ClientUser.phone` to be a string
- Fix various state issues when managing guild subscriptions
- [BREAKING] Remove no longer functional ``validate`` parameter from :meth:`abc.GuildChannel.create_invite`
- Improve presence syncing to reduce unnecessary updates and lost presences
- [BREAKING] Update return type of :meth:`Client.detectable_applications` to fix a crash due to an API change
- [BREAKING] Remove nonexistant ``Gift.revoked`` attribute
- [BREAKING] Rename ``Guild.owner_application_id`` to ``Guild.application_id`` to match API and upstream
- [BREAKING] Remove no longer functional ``Guild.application_command_counts`` attribute
- Fix crash in :class:`Integration` with the Twitch integration ID being a string
- Improve member and relationship presence support and handling

- Fix ``FileHandler`` handlers being written ANSI characters when the bot is executed inside PyCharm
    - This has the side effect of removing coloured logs from the PyCharm terminal due an upstream bug involving TTY detection. This issue is tracked under `PY-43798 <https://youtrack.jetbrains.com/issue/PY-43798>`_

- Fix channel edits with :meth:`Webhook.edit` sending two requests instead of one
- Fix :attr:`StageChannel.last_message_id` always being ``None``
- Fix piped audio input ending prematurely
- Fix AutoMod audit log entry error due to empty ``channel_id``
- Fix handling of ``around`` parameter in :meth:`abc.Messageable.history`
- Fix :func:`utils.escape_markdown` not escaping the new markdown
- Fix webhook targets not being converted in audit logs
- Fix error when not passing ``enabled`` in :meth:`Guild.create_automod_rule`
- Fix how various parameters are handled in :meth:`Guild.create_scheduled_event`
- Fix not sending the ``ssrc`` parameter when sending the ``SPEAKING`` voice payload
- Fix username lookup in :meth:`Guild.get_member_named`
- Fix false positives in :meth:`PartialEmoji.from_str` inappropriately setting ``animated`` to ``True``
- Fix ``NameError`` when using :meth:`abc.GuildChannel.create_invite`
- Fix escape behaviour for lists and headers in :meth:`~utils.escape_markdown`
- Fixes and improvements for :class:`FFmpegAudio` and all related subclasses
- Fix :meth:`Template.source_guild` attempting to resolve from cache
- Fix :exc:`IndexError` being raised instead of :exc:`ValueError` when calling :meth:`Colour.from_str` with an empty string
- Fix possible error in voice cleanup logic
- Fix possible bad voice state where you move to a voice channel with missing permissions
- Fix handling of :class:`AuditLogDiff` when relating to auto mod triggers
- Fix race condition in voice logic relating to disconnect and connect
- Fix restriction on auto moderation audit log ID range
- Fix comparison between :class:`Object` classes with a ``type`` set
- Fix handling of an enum in :meth:`AutoModRule.edit`
- Fix handling of :meth:`Client.close` within :meth:`Client.__aexit__`
- Fix channel deletion not evicting related threads from cache
- Fix bug with cache superfluously incrementing role positions
- Fix ``exempt_channels`` not being passed along in :meth:`Guild.create_automod_rule`
- Fix :meth:`abc.GuildChannel.purge` failing if the message was deleted
- Handle improper 1000 close code closures by Discord
- Add support for AEAD XChaCha20 Poly1305 encryption model
    - This allows voice to continue working when the older encryption modes eventually get removed

- Update all channel clone implementations to work as expected
- Fix :meth:`TextChannel.clone` always sending slowmode when not applicable to news channels
- Fix :attr:`Sticker.url` for GIF stickers 
- Fix :attr:`User.default_avatar` for team users and webhooks
- Fix :attr:`AuditLogEntry.target` causing errors for :attr:`AuditLogAction.message_pin` and :attr:`AuditLogAction.message_unpin` actions
- Fix path sanitisation for absolute Windows paths when using ``__main__``
- Create :class:`ScheduledEvent` on cache miss for :func:`on_scheduled_event_delete`
- Add defaults for :class:`Message` creation preventing some crashes
- Fix voice connection issues and upgrade the voice version to 8
- Fix calculation of hashed rate limit keys
- Fix :attr:`Thread.applied_tags` being empty for media channels
- Fix potentially stuck ratelimit buckets in certain circumstances
- Fix audit log ``automod_rule_trigger_type`` extra being missing

- |tasks| Fix race condition when setting timer handle when using uvloop
- |commands| Fix issue with category cooldowns outside of guild channels
- |commands| Fix callable FlagConverter defaults on hybrid commands not being called
- |commands| Unwrap :class:`~discord.ext.commands.Parameter` if given as default to :func:`~ext.commands.parameter`
- |commands| Fix fallback behaviour not being respected when calling replace for :class:`~.ext.commands.Parameter`
- |commands| Fix :class:`~ext.commands.HelpCommand` defined checks not carrying over during copy
- |commands| Fix the wrong :meth:`~ext.commands.HelpCommand.on_help_command_error` being called when ejected from a cog
- |commands| Fix ``=None`` being displayed in :attr:`~ext.commands.Command.signature`
- |commands| Change lookup order for :class:`~ext.commands.MemberConverter` and :class:`~ext.commands.UserConverter` to prioritise usernames instead of nicknames

Miscellaneous
~~~~~~~~~~~~~

- Minimum version is now Python 3.10
- New dependency: ``curl_cffi``
- Update filesize limit constants
- Additional documentation added for logging capabilities
- Performance increases of constructing :class:`Permissions` using keyword arguments
- Improve ``__repr__`` of :class:`SyncWebhook` and :class:`Webhook`
- Change internal thread names to be consistent 
- Use a fallback package for ``audioop`` to allow the library to work in Python 3.13 or newer
- Remove ``aiodns`` from being used on Windows
- Add zstd gateway compression to ``speed`` extras 
    - This can be installed using ``discord.py-self[speed]``

- Add proxy support fetching from the CDN
- Remove ``/`` from being safe from URI encoding when constructing paths internally
- Sanitize invite argument before calling the invite info endpoint
- Avoid returning in finally in specific places to prevent exception swallowing
- Deprecate the ``with_expiration`` parameter in :meth:`Client.fetch_invite`
- Allow creating NSFW voice/stage channels
- The :class:`Invite` is now returned when using :meth:`Invite.delete` or :meth:`Client.delete_invite`
- Update PyNaCl minimum version dependency
- ``AppCommandType`` is now  ``ApplicationCommandType`` for consistency; the old name is still available as an alias
- ``AppCommandOptionType`` is now ``ApplicationCommandOptionType`` for consistency; the old name is still available as an alias
- [BREAKING] Remove all achievement support as the endpoints have been removed by Discord
- [BREAKING] Updated CAPTCHA handler implementation
    - The old ``CaptchaHandler`` class has been removed
    - New interface is via the ``captcha_handler`` parameter in :class:`Client`, which accepts a :class:`CaptchaRequired` class instance and the :class:`Client` itself as parameters
    - You can also override :meth:`Client.handle_captcha` in a subclass
- [BREAKING] Swap all ``exclude_*`` parameters in fetch methods to ``include_*`` parameters for consistency

.. _vp2p0p0:

v2.0.0
-------

This is considered the initial stable version. All previous versions were mostly a stepping stone to this one. The changes are too enormous to list here, so please check out the rest of the documentation.
