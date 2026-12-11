The `better.py-self` build of v2.3.6, from the `better-py-self` branch. It is the same code as [v2.3.6](https://github.com/Demonic1594/better.py-self/releases/tag/v2.3.6), with its own distribution name. Drop-in replacement for discord.py-self, with the same public API. Python 3.10+.

```sh
python3 -m pip uninstall discord.py-self   # if it is installed: both provide the discord package
python3 -m pip install -U https://github.com/Demonic1594/better.py-self/releases/download/better-py-self-v2.3.6/better_py_self-2.3.6-py3-none-any.whl
```

Voice and rate-limit reliability. The voice fixes from dolfies/discord.py-self are merged, a disconnect or kick now stays final, network errors during a voice handshake are retried, and global rate limits stay correct across a client restart. The message cache and evicted-member bookkeeping are faster, and the docs build with Sphinx 8.1.3. Every change is listed in [`docs/whats_new.rst`](https://github.com/Demonic1594/better.py-self/blob/better-py-self/docs/whats_new.rst).

### Its own name
- **The distribution is `better.py-self`** instead of upstream's `discord.py-self`, so pip lists it as its own project and `pip install -U discord.py-self` can no longer replace it with upstream. You still `import discord`, and the API is unchanged.
- **Uninstall `discord.py-self` first** (upstream, this fork's `master` or a `vX.Y.Z` release). Both install the `discord` package, so pip would keep both, and uninstalling either later deletes the shared files. `python3 -m discord -v` warns when both are installed.
- **Requirement lines** must say `better.py-self[...] @ ...` and point at this branch (`@better-py-self`) or this release's wheel: pip rejects a name that differs from the package's own. A package that depends on `discord.py-self` is not satisfied by this build.
- **Fix:** `python3 -m discord -v` no longer raises `PackageNotFoundError` when a development version runs from a source checkout.

### New features
- **`Guild.join_requests(oldest_first=...)`**, from dolfies/discord.py-self (upstream f3301d9).

### Fixes
- **Voice RESUME:** a resume after close code 4015 or a network drop never completed, and voice disconnected completely after 30 seconds. Resumes now reuse the session and finish, as upstream does. A rejected RESUME is retried as a fresh IDENTIFY, and a voice websocket whose IDENTIFY or RESUME failed is now closed.
- **Disconnect races:** `VoiceClient.disconnect()` and `move_to(None)` did not stop the voice poller, which could rejoin the channel after the disconnect. The poller is now stopped first.
- **Voice handshake network errors:** a refused, timed-out or dropped connection to the voice server failed `connect()` at once. With `reconnect=True` (the default) it is now retried up to five times, and the automatic reconnect no longer stops on the same error.
- **Reconnect after a timeout:** when the automatic voice reconnect timed out, the client stopped reconnecting for good. It now keeps retrying with backoff until it reconnects, the reconnect is refused, you disconnect, or you are kicked. A kick during a join or a reconnect wait no longer rejoins the channel.
- **Duplicate cached messages:** a message cached twice (from `THREAD_LIST_SYNC` or `PrivateCall.fetch_message`) stayed in `Client.cached_messages` after it was deleted. The cache now holds one entry per message id.
- **Global rate limit across a restart:** a request waiting out a global rate limit while the client was closed and logged in again could reopen the new global lock early, and requests already waiting on it were never sent. Each global rate limit now releases only the lock it closed, and the waiting requests are sent once the client has started again.

### Performance
- **Message cache deletes** are constant time instead of a scan: about 70 µs at the default 1,000 messages and 8 ms at `max_messages=100000` before, under a microsecond now, for about 40 bytes more per cached message.
- **Evicted member ids** are merged size-tiered. A guild that has evicted a million members spends about 4.6 seconds on that bookkeeping instead of about 35, and about 1 second instead of 150 when large batches are followed by many small ones.

### Behaviour changes
- `Guild.join_requests()` with `after` now yields the oldest request first, as other iterators with `after` do; pass `oldest_first=False` for newest first. With `after` and `oldest_first=False`, or `before` and `oldest_first=True`, it stops at the first page past the other bound instead of fetching the rest of the history.

### Documentation and development
- **Sphinx 8.1.3:** the docs build with Sphinx 8.1.3 instead of 4.4.0, and the `docs` extra no longer pins the `sphinxcontrib-*` builders or the `imghdr` backport.
- **Tests:** the default test run stays offline (tests that reach real services need `--run-network`), CI enforces a coverage floor, and three timing tests that failed on busy CI runners now hold up.
- **Wiki:** the voice, installation and development pages describe the changes above, and the development page gives the correct pyright warning count.

### Tested
- **CI:** Python 3.10 to 3.14, with and without orjson.
- **Tests:** 913 pass, 2 skipped (network tests, which run in their own CI leg).
