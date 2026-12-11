# Differences from upstream

better.py-self tracks two upstream projects:

- **[dolfies/discord.py-self](https://github.com/dolfies/discord.py-self)** is
  the parent. This fork merges it periodically, and on conflicts this fork's
  code wins, but meaningful upstream fixes are ported in. The last synced commit
  is in `.github/LATEST_UPSTREAM_COMMIT.txt` (currently `f3301d9`, which is also
  upstream's latest).
- **[Rapptz/discord.py](https://github.com/Rapptz/discord.py)** is the bot library both
  descend from. dolfies' fork last shared history with it in March 2022 and
  ports commits by hand. This fork ported three more rounds of Rapptz commits
  in v2.3.2, and a fourth in v2.3.3.

Every divergence is recorded in [`docs/upstream_syncing.rst`](../docs/upstream_syncing.rst).
This page summarises them.

## Compared with discord.py-self

**Same public API.** Code written for discord.py-self runs unchanged: nothing
public is removed or renamed, and every new parameter is optional.

**Its own distribution name.** On the `better-py-self` branch the fork installs
as `better.py-self` (`master` and the `vX.Y.Z` releases keep `discord.py-self`). The import is still `discord`, but a
package that depends on `discord.py-self` pulls upstream from PyPI over this
fork's files; see [Installation](installation.md).

**What this fork adds:**

- **Bounded caches** with LRU eviction and `Client.cache_stats()`. See
  [Caching and memory](caching-and-memory.md). Pass `None` to any cap for
  upstream's unbounded behaviour.
- **Persistence** (`persistence_path`). See [Persistence](persistence.md).
- **Rate-limit visibility:** `on_http_throttle`, `http_throttle_events()`,
  `http_retry_events()` and `http_route_latencies()`. A shared-scope 429 also
  pauses every route. See [Rate limits](rate-limits-and-pacing.md).
- **Credential-safe DEBUG logs.** See [Logging](logging-and-credentials.md).
- **Faster hot paths:** O(1) message lookups, suppression of updates that change
  nothing, lazy parsing, `gc_freeze`, and `aiohttp` imported only when needed.
- **Opt-in options:** `eager_dispatch`, `enable_raw_presences`,
  `enable_raw_typing` and `dispatch_backlog_warning`. An unknown `Client` option logs a warning.
- **Hardening.** The fork survived thousands of mutated gateway payloads, zlib
  bombs, ReDoS floods and hostile persistence snapshots. Each defect found has a
  regression test.
- **Bugs fixed that upstream still has.** A full audit in November 2026 fixed
  dozens of bugs, many of them also in discord.py-self or discord.py: for
  example Components V2 sends raising `NameError`, `channel.edit(overwrites=...)`
  raising `TypeError`, `THREAD_LIST_SYNC` dropping thread members, super
  reactions counted as normal ones, `SequenceProxy` (behind `Client.guilds`
  and `Guild.members`) copying the collection on every access, and
  `max_concurrency` leaking slots. The list is in the
  [audit report](../docs/audit_2026-11.md) and the
  [changelog](../docs/whats_new.rst).
- **The Rapptz ports listed below.**

**What it doesn't carry:**

- **No PyPI package.** Install from the repository or a release wheel.
- **No `selfcord.py` renamed build** (upstream's `renamed` branch).

## Compared with discord.py (Rapptz)

discord.py is for **bot** accounts; this library is for **user** accounts. The
event and model API is largely the same. These Rapptz features aren't here,
because Discord only offers them to bots:

- **Commands and interactions:** `app_commands` / `CommandTree`, hybrid commands,
  `GroupCog`, and replying to interactions (`InteractionResponse`)
- **Sending components and embeds from `send()`:** `discord.ui.View` /
  `Modal`, and `embed=`. Receiving and clicking components works, and
  webhooks can send both (see [Interactions and components](interactions-and-components.md)).
- **Bot-account features:** intents (user accounts receive what their
  subscriptions allow; see [Member lists](member-lists.md)), sharding and
  `AutoShardedClient`
- **Bot-side app features:** application emojis, `Guild.self_role`, and
  answering with premium (SKU) buttons. The **user-side** store, SKUs,
  entitlements and gifts do exist; see
  [Applications and billing](applications-and-billing.md).
- **Voice-state REST endpoints** (`Member.fetch_voice` falls back to the cache)
  and `Guild.active_threads`

### Porting bot code to a user account

| In discord.py (a bot) | Here (a user account) |
|---|---|
| `Client(intents=discord.Intents.default())` | Remove `intents`; it only logs an unknown-option warning. Subscriptions decide what you receive. |
| `commands.Bot(command_prefix='!', intents=...)` | `commands.Bot(command_prefix='!', self_bot=True)` to answer only yourself. |
| `app_commands`, `CommandTree`, hybrid commands | Prefix commands only. |
| `await channel.send(embed=e, view=v)` | Text, files, stickers and polls; embeds and components via a webhook. |
| `await interaction.response.send_message(...)` | You don't receive interactions to answer; you *trigger* them (`button.click()`, `await command(channel, ...)`). |
| `guild.members` complete thanks to the members intent | Only cached members; load lists with `guild.chunk()` / `fetch_members()` ([Member lists](member-lists.md)). |
| `on_presence_update` for everyone (presences intent) | Only presences Discord sends a user client ([Member lists](member-lists.md#presences)). |
| Bot rate limits from headers | Pace yourself ([Rate limits and pacing](rate-limits-and-pacing.md)). |
| `bot.run(token)` with a bot token | A user token ([Tokens and login](tokens-and-login.md)). |

[`docs/migrating_from_dpy.rst`](../docs/migrating_from_dpy.rst) has upstream's
migration notes.

### Ported from Rapptz in v2.3.2

Rounds 1 and 2:

- **Gateway robustness:**
  - a 5xx on the resume URL falls back to the default gateway (`65232c3`)
  - a receive timeout closes the stalled socket (`1985498`)
  - a duplicate `GUILD_MEMBER_ADD` is ignored (`22ade98`)
- **Small fixes:** channel `clone()` fields (`354ae42`), the platform in
  activity reprs (`826aa22`), the deprecation-warning location (`aeab0d4`),
  poll durations rounded to hours (`38bbfed`) and `Paginator.pages` (`8f3224b`)
- **New API:** `Message.interaction_metadata`, `on_raw_presence_update` (behind
  `enable_raw_presences`) and `Member.fetch_voice`

Round 3 is soundboard and voice channel effects. Several bugs that Rapptz still
has are fixed here: unhashable sounds, `!=` raising on Python 3.14, emoji edits
that don't clear the previous emoji, audit-log entries that crash on a missing
target or lose a custom emoji's ID, and voice effects in private calls.

### Ported from Rapptz in v2.3.3

`on_raw_typing` with `RawTypingEvent` (behind `enable_raw_typing`),
`on_raw_thread_update` with `RawThreadUpdateEvent`, and
`ActivityType.unknown` (`-1`), which the docs listed but the enum lacked.
Sending an `unknown` activity sends `playing`, with a warning.

### Not ported, and why

- **`DummyCookieJar` (`643a7f4`):** webhooks bound to a client share its aiohttp
  session, and clients without cookies get 403s from Cloudflare.
- **Forcing IPv4 / `AF_INET` (`e6d2d82`):** this fork's aiohttp session only
  reaches the CDN and Google storage, which both serve IPv6.
- **`with_expiration` (`6ec2e53`):** the library already sends it, as the
  official client does.
- **The soundboard's intents gating (`14b2c1a`):** user accounts have no intents.
- **A cache-based `User.mutual_guilds`:** it would clash with
  `UserProfile.mutual_guilds`.

## Same feature, different name

Two Rapptz names exist here under different names: `CallMessage.is_ended()` is `CallMessage.call_ended`, and
`MemberFlags.automod_quarantined_username` is `automod_quarantined_name`. See the [roadmap](../docs/roadmap.rst).
