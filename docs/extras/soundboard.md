# Soundboard

Discord's soundboard — short clips members can play in a voice channel.
Upstream has no support for it; this fork implements it fully.

**Status: built, but not used by any bot.** The examples below are derived
from the code and have **never been measured against Discord**.

| File | Size |
| --- | --- |
| `discord/soundboard.py` | **245 lines, entirely new** |
| `discord/guild.py` | 6 methods (+246 lines including docstrings) |
| `discord/http.py` | 6 routes |
| `discord/state.py` | 5 gateway parsers (see *Gateway events*) |

## `SoundboardSound`

Inherits from `Hashable`, so it compares by ID and works as a dict key.

| Attribute | Type | |
| --- | --- | --- |
| `name` | `str` | display name |
| `sound_id` | `int` | Discord's ID |
| `volume` | `float` | 0.0 – 1.0 |
| `emoji_id` | `int` | for custom emoji |
| `emoji_name` | `str` | for unicode emoji |
| `guild_id` | `int` | owning guild |
| `available` | `bool` | usable (can flip when boost level drops) |
| `user` | `User` | who created it |
| `created_at` | `datetime` | derived from the snowflake |

## The six guild methods

```python
await guild.create_soundboard_sound(name, sound, volume=1.0,
                                    emoji_id=None, emoji_name=None,
                                    auto_trim=False)
await guild.update_soundboard_sound(...)
await guild.delete_soundboard_sound(sound_id)
await guild.get_soundboard_sound(sound_id)
await guild.all_soundboard_sound()        # all sounds of the guild
await guild.default_soundboard_sounds()   # Discord's built-in ones
```

`sound` accepts four forms: a **path** (`str` or `Path`), **raw bytes**, an
**open file object**, or a **base64 string** — including a `data:` URI.

## `auto_trim` — the actual value of this implementation

Discord limits soundboard clips to **5 seconds** and **512 KB**. Exceeding
either returns an API error that does not say which limit was hit.

`auto_trim=True` shortens the input beforehand:

```python
_auto_trim(input_path, max_duration_sec=5, max_size_bytes=512 * 1024)
```

- longer than 5 s → cut
- larger than 512 KB → bitrate reduced until it fits

> **`auto_trim` defaults to `False`, and that is deliberate.**
> Trimming silently alters the file. Someone uploading a 7-second clip
> without opting in should see Discord's error rather than quietly receive a
> truncated sound.

> **`pydub` is optional since 2026-08-25** (commit `b2c35dc`).
> Until then `soundboard.py` imported it at module level, so `import discord`
> failed without it -- in places that have nothing to do with sound. Now it is
> imported softly, like PyNaCl in `voice_client.py`; only `_auto_trim()` and
> `_encode_sound()` raise a readable `RuntimeError` when it is missing.
>
> `pydub` shells out to **ffmpeg** for every format except raw WAV. Without
> ffmpeg on `PATH`, uploads fail at runtime, not at import time.

## Gateway events

Needs the `GUILD_EXPRESSIONS` intent (bit 3) -- in this library `Intents.emojis`; there is no `emojis_and_stickers` alias.

| Event | Arguments | Gateway event |
| --- | --- | --- |
| `on_soundboard_create` | `sound, guild` | `GUILD_SOUNDBOARD_SOUND_CREATE` |
| `on_soundboard_update` | `sound, guild` | `GUILD_SOUNDBOARD_SOUND_UPDATE` |
| `on_soundboard_delete` | `sound_id` (`str`), `guild` | `GUILD_SOUNDBOARD_SOUND_DELETE` |
| `on_soundboard_sounds_update` | `sounds` (**list**), `guild` | `GUILD_SOUNDBOARD_SOUNDS_UPDATE` -- several sounds at once, e.g. when a boost level drops |
| `on_soundboard_sounds` | `sounds` (**list**), `guild` | `SOUNDBOARD_SOUNDS` -- the answer to `await client.ws.request_soundboard_sounds([guild_id, ...])` (gateway opcode 31) |

All five are dropped silently (DEBUG log) when the guild is not cached.

> **Fixed 2026-12-05 -- this could stop the whole client.**
> `GUILD_SOUNDBOARD_SOUNDS_UPDATE` carries `{guild_id, soundboard_sounds: [...]}`.
> The parser built **one** `SoundboardSound` from that wrapper, which raised
> `KeyError('name')` inside the gateway parser. `Client.connect()` does not
> catch `KeyError`, so the client stopped. Reproduced against the old code
> before the fix. Since then the event delivers a **list**, and
> `SOUNDBOARD_SOUNDS` (before: commented out, so the answer to opcode 31 was
> dropped as "Unknown event") is handled the same way.
>
> Second fix in the same place: `SoundboardSound` reads `guild.id` in its
> constructor, but create/update built it **before** the unknown-guild check.
>
> Tested offline with payloads in Discord's documented shape (3 of 3 events,
> 2 unknown guilds discarded). **Not yet seen live** -- Discord sends
> `GUILD_SOUNDBOARD_SOUNDS_UPDATE` rarely.

## Example

```python
# From a file, with an emoji, no automatic trimming
sound = await guild.create_soundboard_sound(
    name='Fanfare',
    sound='clips/fanfare.mp3',
    volume=0.6,
    emoji_name='🎺',
)
print(sound.sound_id, sound.available)

# With trimming, in case the source is too long
sound = await guild.create_soundboard_sound(
    name='Intro', sound=Path('long.wav'), auto_trim=True)
```

## To verify before first production use

1. **Does `create_soundboard_sound` even succeed?** None of this has ever
   run against Discord.
2. **Does the guild need boosting?** Discord scales the number of allowed
   sounds by boost level; exceeding it returns an API error.
3. **Is ffmpeg present on the target system?** Only needed for
   `auto_trim=True`.
