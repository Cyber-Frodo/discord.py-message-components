# Bot profile, invites, embed flags and interaction permissions

Six smaller Discord additions, built and checked on 2026-12-05. Field names,
values and routes were read from the official docs the same day
(`docs.discord.com/developers/...`). "Live" means a scenario in
`tools/live_test/scenarios.py` proved it against Discord; "offline" means only
the tests in `test_embed_app_flags.py` / `test_profile_invites_options.py`.

| Feature | Since (Discord) | Proof |
| --- | --- | --- |
| Bot guild profile: `avatar`, `banner`, `bio` | 2025-09-10 | live (bio offline - Discord never sends it back) |
| Invite `target_users` and `roles`, target user routes | 2026-01-13, 2025-09-18 | live, incl. CSV upload with 1001 IDs |
| `file_types` on `ATTACHMENT` options | 2026-08-05 | live (registered, read back, sync compare) |
| Embed flags and embed media flags | 2026-10-28 | live (`IS_ANIMATED`); `CONTAINS_*` offline |
| `flags_new` on applications | 2026-05-07 | live (value read; the test app has no bit above 30) |
| `app_permissions` on resolved channels | 2026-07-16 | live (interactive scenario, a person picked a channel) |

## Bot guild profile

```python
await guild.me.edit(avatar=png_bytes, banner=png_bytes, bio='Hello', nick='Bot')
await guild.me.edit(avatar=None, banner=None, bio=None)   # remove again
```

- Only for the client's own member. Passing `avatar`, `banner` or `bio` for
  another member raises `TypeError` **before** any request.
- `nick`, `avatar`, `banner` and `bio` go out together in **one**
  `PATCH /guilds/{id}/members/@me`. The own nickname used the deprecated
  `/members/@me/nick` route before; nicknames of *other* members are unchanged.
- `edit()` now returns the updated member for this path (it returned `None`
  for an own-nickname change before).
- Discord does not include `bio` in member objects, so it cannot be read back.
- **Fixed on the way:** `Member._update` ignored `avatar` and `banner`, so a
  guild avatar change arriving via `GUILD_MEMBER_UPDATE` never reached the
  cache. Both are now taken over when the key is present; a payload without
  them leaves the old value.

## Invites: target users and roles

```python
invite = await channel.create_invite(max_age=3600, target_users=[member], roles=[role])
await invite.add_target_users(other)            # one user  -> PUT    .../target-users/{id}
await invite.remove_target_users(*many)         # several   -> POST   .../target-users/bulk-delete
ids = await invite.fetch_target_users()         # CSV answer, parsed to List[int]
await invite.replace_target_users(users)        # CSV upload, processed as a background job
job = await invite.fetch_target_users_job_status()
```

- `create_invite(target_users=...)`: up to **1000** IDs go out as
  `target_user_ids`; more switch to a multipart upload of `target_users_file`
  (CSV, header `user_id`). Discord processes the file as a background job -
  check `fetch_target_users_job_status()`. Measured: 1001 IDs, job completed
  after about 30 s.
- `roles` needs `MANAGE_ROLES`; roles above the bot's own cannot be given.
- Bulk changes are split into requests of 1000 IDs. If one fails, the ones
  before it are already applied.
- New `Invite` attributes: `expires_at`, `target_type`, `target_user`,
  `flags` (`InviteFlags.is_guest_invite`), `role_ids` and the property `roles`
  (cached `Role` where possible, otherwise `Object`).
- `InviteTargetUsersJob.status`: `0` unspecified, `1` processing,
  `2` completed, `3` failed (`error_message` says why).

## `file_types` on attachment options

```python
SlashCommandOption(discord.OptionType.attachment, 'file', 'Image or PDF', file_types=['image', '.pdf'])
```

Groups `image`, `video`, `audio` or dot-prefixed extensions, at most 10.
Discord checks only the file name. Other option types raise `TypeError`.

> **Measured trap:** Discord returns `file_types` in **varying order**
> (`['.pdf', 'image']` in one run, `['image', '.pdf']` in the next). The
> startup sync therefore compares them sorted. An exact comparison would
> re-register the command on every start.

## Embed flags

`Embed.flags` (`EmbedFlags`) and `Embed.image_flags` / `Embed.video_flags`
(`EmbedMediaFlags`). Thumbnails have no flags in Discord's spec.

- **Read-only.** `to_dict()` - the payload used for sending and editing -
  leaves all flags out. `to_dict(include_read_only=True)` and `copy()` keep them.
- The `contains_*` flags come from Discord's content scan, which can finish
  **after** the message was sent; they then arrive in a `MESSAGE_UPDATE`.
  An empty mask is not an all-clear.
- Live: an embed with an animated GIF came back with `image.flags = 32`
  (`is_animated`).

## `flags_new` on applications

Discord keeps `flags` at 31 bits; bits above 30 only appear in the string
field `flags_new`. `AppInfo.flags`, `PartialAppInfo.flags` and the flags from
READY now prefer `flags_new` and fall back to `flags`.

## Interaction permissions and context

- `Interaction.app_permissions` is now set for every interaction that carries
  it, guild and DM. **Before**, it was never set in guilds (accessing it raised
  `AttributeError`) and always `None` in DMs.
- `ResolvedData.channel_app_permissions` maps resolved channel IDs to the
  app's `Permissions` in that channel. Channels without the field are left out;
  cached channel objects are not changed.
- **`Interaction.context`** was always the enum *class* (`try_enum` with
  swapped arguments). Fixed.
- **`InteractionContextType` values were shifted by one** (`guild = 1`,
  `bot_dm = 2`, `private_channel = 3`). Discord defines `GUILD = 0`,
  `BOT_DM = 1`, `PRIVATE_CHANNEL = 2`. A command registered with
  `contexts=[InteractionContextType.guild]` was sent to Discord as **BOT_DM**.
  Integer values passed directly were not affected.

Live on 2026-12-05 (`interaction_permissions_interactive`, a person picked a
channel in a channel select): `context` was `InteractionContextType.guild`,
`app_permissions` was set, and `channel_app_permissions` held exactly the
picked channel.
