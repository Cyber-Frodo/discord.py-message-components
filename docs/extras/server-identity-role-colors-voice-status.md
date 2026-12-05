# Guild tags, role colours and voice channel status

## A user's server identity

`User.primary_guild` and `Member.primary_guild` return `PrimaryGuild` or
`None`. The model holds the guild ID (`identity_guild_id`), the visibility
(`identity_enabled`), the tag (`tag`) and the badge hash (`badge`). A guild
ID present guarantees neither that the tag is shown nor that the bot has
that guild in its cache.

```python
identity = member.primary_guild
if identity is not None and identity.identity_enabled is True:
    print(identity.tag)
```

Discord can leave out the whole object or send an explicit `null`. In the
cache, an omitted field keeps an earlier value; `null` removes it. A
delivered object can itself contain `None` fields. `False` and `None` for
`identity_enabled` are different states. The library does not change a
user's identity.

## Role colours

```python
role = await guild.create_role(name='Example', colors=discord.RoleColors(0x3498DB))
await role.edit(colors=discord.RoleColors(0x2ECC71))
print(role.colors.primary_color)
```

`Role.colors` (`colours`) returns the three RGB values as an immutable
`RoleColors` object. `Role.colour` and `Role.color` stay available as a
`Colour` view of the primary colour. The old arguments `color=` and
`colour=` still work and make the role **single-coloured**. Without a colour
argument the PATCH request carries no colour field, so existing gradients
are kept. `colors=` and the legacy arguments cannot be combined.

Gradients need `ENHANCED_ROLE_COLORS` in `guild.features`. For holographic
role colours Discord only accepts the combination
`RoleColors(11127295, 16759788, 16761760)`. A primary colour of 0 means no
visible role colour.

## Volatile voice channel data

```python
await channel.set_status('Ready')
await channel.set_status(None)
await guild.request_voice_channel_info()
```

`VoiceChannel.set_status` uses the REST route and accepts up to 500
characters, or `None` to clear. Discord requires `set_voice_channel_status`,
plus `manage_channels` if the bot is not connected. The method does not
update the cache optimistically. When clearing, Discord sent an empty string
live; the library normalises it to `None` for cache and event.

- `on_voice_channel_status_update(channel, before, after)` delivers the last
  received status of a cached voice channel.
- `on_voice_channel_start_time_update(channel, before, after)` delivers the
  start of the voice session as a UTC `datetime`, or `None`.
- `Guild.request_voice_channel_info()` sends opcode 43. The later gateway
  answer `on_channel_info(guild_id, entries)` contains Discord's channel
  payloads. Before the event, the library only updates the fields that were
  sent along on the cached voice channels.
- Status and start time updates need `Intents.guilds`.
  `VoiceChannel.status` and `VoiceChannel.voice_start_time` are filled with
  data from Discord first, so `None` can also mean "unknown".
  The session start refers to the voice channel, not to when a particular
  member joined.

## Verification

PowerShell or Git Bash, in the fork:

```powershell
py -m unittest -v test_guild_identity_colors_voice
py tools/live_test/run.py primary_guild_readback voice_channel_info_readback
py tools/live_test/run.py role_colors_readback voice_channel_status_roundtrip
```

The first live-runner line only reads; the second uses short-lived test
objects and checks their deletion through the API.

**Measured on 2026-12-05:** the user sample had four answers with two
present and visible identities. Opcode 43 returned a `CHANNEL_INFO` answer
with 34 entries. The single-coloured test role could be created, renamed
and recoloured; fetching it again over REST confirmed the colour. The test
guild did not have `ENHANCED_ROLE_COLORS`, so gradients and holographic
colours are only checked offline. The voice channel status could be set and
cleared; both states were confirmed by the gateway event and by asking
again with opcode 43. Test role and test channel were gone after deletion
through the API. The start time parser is checked offline against the
documented payload.

Official specification: [User](https://docs.discord.com/developers/resources/user#user-object-user-primary-guild),
[Role colours](https://docs.discord.com/developers/topics/permissions#role-object-role-colors-object),
[Voice channel status](https://docs.discord.com/developers/resources/channel#set-voice-channel-status)
and [gateway channel info](https://docs.discord.com/developers/events/gateway-events#channel-info).
