# Discord API changes since the fork point — what is missing

Upstream stopped on **2025-04-23**. Since then Discord's developer change log
has **113 entries** (2025-03-17 … 2026-11-30, read 2026-12-05 from
<https://docs.discord.com/developers/change-log>). About 60 of them concern
the Social SDK, the Embedded App SDK or guides — nothing a bot library
implements. The rest is listed here against what this fork does.

**How "in the fork" was measured:** `grep` over `discord/` for the field,
route, flag or bit (2026-12-05). "No" means 0 hits, not "probably not".

**Status 2026-12-05 evening:** priority 1 is implemented (details and what is
not yet proven live: [flags-and-enums.md](flags-and-enums.md#discord-api-catch-up-of-2026-12-05)),
plus the upload limit. Priority 2 coverage and remaining live checks are
listed below. The official change log was rechecked on 2026-12-05; its
latest entry was still 2026-11-30.

> **No prefix-command removal.** The change log has no entry that removes
> prefix commands, and no date around 2026-12-30. What changed (2026-06-10):
> apps reaching **10,000 users** must apply for the Message Content intent and
> re-apply yearly. Below that, the intent stays a switch in the Developer
> Portal. Prefix commands need that intent — see
> [architecture.md](architecture.md#prefix-commands).

## Priority 1 — already in effect, affects running bots

| Date | Change | In the fork | Effect today |
| --- | --- | --- | --- |
| 2025-08-20 / enforced 2026-02-23 | Permission **`PIN_MESSAGES` = `1 << 51`**, split from `MANAGE_MESSAGES` | **Yes, since 2026-12-05** — `Permissions.pin_messages` | -- |
| 2025-11-24 / enforced 2026-02-23 | Permission **`BYPASS_SLOWMODE` = `1 << 52`** | **Yes, since 2026-12-05** — `Permissions.bypass_slowmode` | -- |
| 2025-11-20 / enforced 2026-02-23 | `CREATE_GUILD_EXPRESSIONS` `1 << 43`, `CREATE_EVENTS` `1 << 44` | **Yes** (`create_emojis`/`create_stickers`/`create_sounds` → 43, 44 present) | -- |
| -- | `Permissions.all()` ended at bit 46 (bits 48–50 missing although defined) | **Fixed 2026-12-05** | -- |
| 2025-06-25 | **Paginated pin endpoints** `GET /channels/{id}/messages/pins`, `PUT`/`DELETE /channels/{id}/messages/pins/{message_id}`; old `/channels/{id}/pins` deprecated (no removal date) | **Yes, since 2026-12-05** — `pin()`, `unpin()`, `pins()` (all pages); shape checked live | -- |
| 2026-08-12 / live 2026-11-16 | **Channel obfuscation**: channels without `VIEW_CHANNEL` arrive over the gateway named `___hidden___`, flag `CHANNEL_OBFUSCATED` = `1 << 17`; `GET /guilds/{id}/channels` omits them | **Flag yes, since 2026-12-05** — `ChannelFlags.obfuscated`, now read on every guild channel type | the library still **caches** such channels (that is what Discord sends); code that shows channels to people must filter on the flag |
| 2025-08-14 / rollout 2025-10-01 | **`RATE_LIMITED`** gateway event (opcode 8 = request guild members, 1 per guild per 30 s) | **Parser yes, since 2026-12-05** — `on_gateway_rate_limited` + WARNING log | the rate-limited chunk request itself still waits unanswered |
| 2025-09-02 / enforced 2026-03-01 | DAVE required for voice | **Built** (`dave-support`, merged) — not proven against a live channel | see [voice-dave.md](voice-dave.md) |
| 2026-04-14 | Forwarding needs readable content (error `160014`) | n/a | error surfaces as `HTTPException` |
| 2026-09-15 | `GET /users/@me/guilds` requires `shard` for large sharded bots | n/a for unsharded bots | -- |

## Priority 2 — new features

| Date | Feature | In the fork |
| --- | --- | --- |
| 2025-04-22 / 04-29 | Components V2, 40-component limit | **Yes** — [components-v2.md](components-v2.md) |
| 2025-08-25 | **`Label`** component in modals; `TextInput` inside a `Label`; `ActionRow`+`TextInput` deprecated; `required` on string selects | **Yes, live-tested 2026-12-05** — [modals.md](modals.md) |
| 2025-09-10 | User/role/mentionable/channel selects and `TextDisplay` in modals | **Yes, live-tested 2026-12-05** |
| 2025-10-15 | **File Upload** component in modals (0–10 files) | **Yes, live-tested 2026-12-05** (image upload) |
| 2026-02-12 | **Radio group, checkbox group, checkbox** in modals | **Yes, live-tested 2026-12-05** |
| 2026-08-05 | File-type filter for file upload and `ATTACHMENT` options | **Yes, both live** — [Profile, invites, flags](profile-invites-flags.md) |
| 2025-07-02 | **Gradient role colours** (`colors` object, `color` deprecated), guild tags (`primary_guild` on users) | Guild tags and single colours live, gradients offline — [Guild tags and role colours](server-identity-role-colors-voice-status.md) |
| 2025-09-10 | Bot member profile: `banner`, `avatar`, `bio` via modify current member | **Yes, live 2026-12-05** (bio write-only) — [Profile, invites, flags](profile-invites-flags.md) |
| 2026-04-20 | **Voice channel status** `PUT /channels/{id}/voice-status`, `SET_VOICE_CHANNEL_STATUS` `1 << 48`, opcode 43, two gateway events | Status and opcode 43 live, start time event offline — [Voice channel status](server-identity-role-colors-voice-status.md) |
| 2026-06-24 | Edit attachment `description`/`is_spoiler` | Live — [Attachments and audit log](message-metadata-audit.md) |
| 2026-07-16 | `app_permissions` on resolved channels | **Yes, live 2026-12-05** — [Profile, invites, flags](profile-invites-flags.md) |
| 2025-12-09 | Get guild role member counts | Live — [Guild queries](server-queries.md) |
| 2026-03-19 | Search guild messages (needs Message Content) | Hit and deletion live, HTTP 202 offline — [Guild queries](server-queries.md) |
| 2026-10-30 | Member/role permission endpoints (guild and channel) | Four GET routes live — [Guild queries](server-queries.md) |
| 2026-01-13, 09-18 | Invite target users, `role_ids` on invites | **Yes, live 2026-12-05** incl. CSV upload — [Profile, invites, flags](profile-invites-flags.md) |
| 2026-10-29 | Audit log `CHANNEL_POSITION_UPDATE` (16), `ROLE_POSITION_UPDATE` (33), voice status (192, 193) | 16/33/192/193 live; 192/193 existed under older names — [Attachments and audit log](message-metadata-audit.md) |
| 2026-10-28 | Content-scan flags on attachments/embeds | **Yes** — attachments: [message-metadata-audit.md](message-metadata-audit.md); embeds: [Profile, invites, flags](profile-invites-flags.md) (`is_animated` live) |
| 2026-11-30 | `actor` on `USER_JOIN` system messages | Model and partial update offline — [Attachments and audit log](message-metadata-audit.md) |
| 2026-05-07 | `flags_new` on applications (bits above 30) | **Yes, live** — [Profile, invites, flags](profile-invites-flags.md) |
| 2026-03-03 | 15 user/message context commands per type (was 5) | n/a (limit is Discord-side) |
| 2026-09-03 | upload limit 20 MiB (was 10) | **Fixed 2026-12-05** — `Guild.filesize_limit` reported **8 MiB** for boost tier 0 and 1; now 20 MiB |
| earlier, before the fork point | **Polls** and **message forwarding** | **2026-12-05:** channel polls and snapshots live; vote events offline — [Polls and forwards](polls-and-forwards.md) |

Component type ids were taken from the official component reference
(18 Label, 19 File Upload, 21 Radio Group, 22 Checkbox Group, 23 Checkbox).

## Not relevant for a bot library

Social SDK (≈ 40 entries), Embedded App SDK, lobbies, account linking,
provisional accounts, game stats widgets, RPC over IPC, doc-site changes.

## Work order

1. **Priority 1 first** — small, offline-testable (bits, flags, routes,
   one parser) and touching running bots.
2. **Modal components** as one block (Label, selects in modals, file upload,
   radio/checkbox) — they share the modal payload and must be tested
   together against a real modal.
3. Everything else on demand.

Each step: implement → `py -m py_compile` → offline test against the
documented payload shape → **live test on a test guild** → only then
install on the Pi. "Built" and "proven" are tracked separately on the
feature's page.
