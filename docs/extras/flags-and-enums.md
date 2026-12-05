# Flags, enums and small additions

The small pieces that barely register individually — and are missed the
moment they are needed. All relative to `upstream/developer` (state
2025-04-23).

## `MessageFlags`

Two new values in `flags.py`:

| Flag | Bit | Meaning |
| --- | --- | --- |
| `has_snapshot` | `1 << 14` | The message carries a snapshot — produced by **message forwarding** |
| `is_component_v2` | `1 << 15` | Fully component-driven message |

> **You normally do not set `is_component_v2` yourself.**
> `message.py:1522` sets it automatically as soon as **all** supplied
> components inherit from `BaseComponentV2`. Details in
> [components-v2.md](components-v2.md).

## `ComponentType`

Type IDs for the V2 components:

| Value | Name |
| --- | --- |
| 9 | `Section` |
| 10 | `TextDisplay` |
| 11 | `Thumbnail` |
| 12 | `MediaGallery` |
| 13 | `File` |
| 14 | `Seperator` *(spelled as in the code — see components-v2.md)* |
| 17 | `Container` |

## `MessageType`

Six message kinds Discord added later:

| Value | Name | When |
| --- | --- | --- |
| 36 | `guild_incident_alert_mode_enabled` | security alert enabled |
| 37 | `guild_incident_alert_mode_disabled` | … disabled |
| 38 | `guild_incident_report_raid` | raid reported |
| 39 | `guild_incident_report_false_alarm` | false alarm reported |
| 44 | `purchase_notification` | purchase notification |
| 46 | `poll_result` | poll result |

> **Unknown message types are not a cosmetic problem.**
> When the library meets a type its enum does not know, parsing the message
> can fail. These values are not nice-to-have — they prevent breakage on
> messages nobody anticipated.

## Application emojis

Two client methods plus the route
`GET /applications/{application_id}/emojis`:

```python
await client.all_emojis()                    # emojis owned by the application
await client.fetch_soundboard_sounds(guild_id)
```

**Application emojis belong to the bot application, not to a guild.** They
therefore work on **every** guild the bot is in, without consuming emoji
slots there.

That is exactly what the CoC bot uses them for: icons for town hall, builder
hall and leaderboard appear as application emojis **inside the text** of a
Components V2 message — instead of image URLs pointing at the project's own
dashboard, which sits behind basic auth and would return 401 to Discord.

## Discord API catch-up of 2026-12-05

Priority-1 items from [discord-api-changes.md](discord-api-changes.md).
All tested offline against the code; the pin route shape was checked live.

| Change | Where | Notes |
| --- | --- | --- |
| `Permissions.pin_messages` (`1 << 51`) | `permissions.py` | Discord split pinning from `manage_messages`, enforced 2026-02-23. Also part of `Permissions.text()` and `all_channel()`. |
| `Permissions.bypass_slowmode` (`1 << 52`) | `permissions.py` | split from `manage_messages`/`manage_channels`/`manage_threads`; bots ignore slowmode anyway |
| **`Permissions.all()` fixed** | `permissions.py` | was a fixed mask ending at bit 46 — `set_voice_channel_status` (48), `send_polls` (49) and `use_external_apps` (50) were missing although defined. Now built from every defined flag. Bit 47 stays unset: Discord does not assign it. |
| `ChannelFlags.obfuscated` (`1 << 17`) | `flags.py` | live since 2026-11-16: channels the bot cannot see arrive as `___hidden___` with this flag |
| `flags` on text, voice, stage and category channels | `channel.py` | before, only threads and forums read `flags` — the new flag would have been invisible exactly where it matters |
| Pin routes `/channels/{id}/messages/pins…` | `http.py`, `abc.py` | the old `/channels/{id}/pins…` routes are deprecated. `Messageable.pins()` walks all pages (50 each) and still returns a plain list of messages. Response `{items: [{message, pinned_at}], has_more}` checked live 2026-12-05. |
| `RATE_LIMITED` gateway event → `on_gateway_rate_limited(opcode, retry_after, meta)` | `state.py` | was dropped as "Unknown event". Logged as WARNING. A rate-limited member-chunk request is **not** resolved — it waits as before; only the cause is now visible. |
| `Guild.filesize_limit` 20 MiB for boost tier 0/1 | `guild.py` | was 8 MiB; Discord: 10 MiB, 20 MiB since 2026-09-03 |

How to use the obfuscation flag where channels are shown to people:

```python
visible = [c for c in guild.text_channels if not c.flags.obfuscated]
```

**Not yet proven live:** the `RATE_LIMITED` parser (needs a real rate
limit) and the obfuscation flag on a real hidden channel. Pins: shape
verified live, the new library methods not yet called against Discord.

## Other touched files

Changed along the way, without gaining their own API:

| File | Lines | For |
| --- | --- | --- |
| `types/message.py` | +106 | type hints for the V2 payloads |
| `interactions.py` | +68 | `respond()` accepts `BaseComponentV2` |
| `state.py` | +59 | events for soundboard and V2 |
| `message.py` | +91 | automatic flag, `all_components()` walks V2 |
| `abc.py` · `channel.py` | +12 / +4 | passing components through on send |
