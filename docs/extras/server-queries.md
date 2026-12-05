# Guild queries: permissions, role statistics and message search

## Let Discord compute permissions

```python
server_permissions = await guild.fetch_member_permissions(member.id)
role_permissions = await guild.fetch_role_permissions(role.id)
channel_permissions = await channel.fetch_member_permissions(member.id)
channel_role_permissions = await channel.fetch_role_permissions(role.id, implicit=False)
```

Each of these methods makes one GET request and returns a
`discord.Permissions` mask. Unlike the local `Member.guild_permissions` and
`channel.permissions_for(member)`, the result does not depend on cached
members, roles or channel overwrites. The queries change no permissions.

| Target | What Discord takes into account |
| --- | --- |
| Member, guild-wide | `@everyone` and the member's roles |
| Role, guild-wide | The requested role and `@everyone` |
| Member, channel or thread | Roles and the applicable overwrites, including the member overwrite |
| Role, channel or thread | Only the role and `@everyone` with their overwrites |

The channel methods exist on threads and forum posts as well. According to
Discord, the parent channel's overwrites are used there. The channel query
needs access to the target channel (`VIEW_CHANNEL`, plus `CONNECT` for voice
and stage channels). `implicit=True` (default) leaves the implicit masking
to Discord; for the member query Discord does not apply it to bot members.
A role mask is not what a person with that role effectively has: other
roles, member overwrites and member-specific restrictions are not included.

## Member count per role

```python
counts = await guild.fetch_role_member_counts()
count = counts.get(role.id)
```

`counts` maps numeric role IDs to their member counts. `@everyone` is
deliberately not included. A missing key stays distinguishable from an
explicitly sent count of `0`. The numbers come from Discord, not from
counting the member cache.

## Message search

```python
page = await guild.search_messages(
    'backup', channel_id=[channel.id], has=['file'], limit=10, offset=0,
)
if page.retry_after is None:
    for message in page.messages:
        print(message.jump_url)
```

- `Guild.search_messages` makes **one** GET request. Discord requires
  `READ_MESSAGE_HISTORY` and gates the route behind the application's
  privileged Message Content intent. The method returns a
  `MessageSearchPage` and passes Discord errors on.
- The optional filter names match the Discord API (see
  `MessageSearchFilters`). Multiple values, e.g. `channel_id=[1, 2]`, go out
  as repeated query keys. `limit` accepts 1–25 and `offset` 0–9975.
  `include_nsfw` is only sent when given explicitly.
- HTTP 202 with code `110000` means: no search index yet. Then
  `total_results is None` and `retry_after` is set in seconds (0 is
  possible too). The library does not retry on its own. The caller can ask
  again after the suggested time; with 0, wait briefly and cap the total
  waiting time.
- HTTP 200 with `total_results == 0` is different from 202. New messages
  can still show up only after a delay. Discord may return fewer messages
  than `limit`, and `total_results` is not exact while things change. So do
  not use the length of `messages` as the only stop condition for paging.
- The nested hit groups are flattened into a tuple of `Message`. If the
  channel is not cached, a `PartialMessageable` with the right guild and
  channel ID is created; thread metadata, if present, is in
  `message.channel.partial_data`. The search fetches no single channels and
  adds no search hits to the gateway cache. Separate thread member data from
  the search answer is not offered as a model.

## Verification

PowerShell or Git Bash, from the fork:

```powershell
py -m unittest -v test_guild_queries
py tools/live_test/run.py computed_permissions_and_role_counts guild_message_search_roundtrip
```

On 2026-12-05 Discord confirmed the four permission endpoints and returned
26 role counts without `@everyone`. In the final run the test message
created for it was found after 38.3 seconds and 11 queries; its deletion was
then confirmed through the message endpoint. Discord answered live without
HTTP 202. That case and uncached threads are checked offline against the
documented payloads.

Specification: [Guild and roles](https://docs.discord.com/developers/resources/guild#get-guild-role-member-counts),
[Channel permissions](https://docs.discord.com/developers/resources/channel#get-channel-member-permissions),
[Message search](https://docs.discord.com/developers/resources/message#search-guild-messages),
[Query parameters](https://docs.discord.com/developers/reference#array-query-strings).
