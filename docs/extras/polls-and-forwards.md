# Polls and forwards

## Polls

```python
poll = discord.Poll('When does it suit you?', duration=24, multiple=True)
poll.add_answer(text='Saturday', emoji='✅').add_answer(text='Sunday')
message = await channel.send(poll=poll)
```

- `duration` is the run time in **whole hours** (1–768, default: 24).
  The question has at most 300 characters, each of the up to ten answers at
  most 55. Answer emojis can be unicode or custom emojis. In guild channels
  the bot needs `send_messages` and `send_polls` (in threads the thread
  permissions apply as well). Polls cannot be combined with Components V2.
- The draft stays unchanged after sending. `message.poll` is the received
  poll with `expires_at` (UTC), `answers` and, if present, `results`.
  Use the `answer.id` values Discord sent, not list indices.
  `message.poll` being `None` can also mean the bot lacks access to the
  message content. `poll.results is None` means "unknown", not "no votes".
  The counts are final only once `results.is_finalized` is set.
  Vote events are not a reliable source for counting.
- `await message.poll.fetch_voters(answer_id, limit=25, after=None)` fetches
  one page of `User` objects (1–100). For the next page set `after` to the ID
  of the last user. `await message.poll.end()` ends one of the bot's own polls
  and returns a **new** `Message`. Counting may still be running; if needed,
  read the state again with `channel.fetch_message`.
  Discord does not let bots vote or edit a poll.
- Sending is wired up through `Messageable.send(poll=...)`. Other write paths
  such as interaction responses, webhooks and the first post of a forum thread
  are not covered yet.

```python
@client.event
async def on_raw_poll_vote_add(payload):
    log.info('vote for answer %s in message %s', payload.answer_id, payload.message_id)
```

`on_raw_poll_vote_remove` works the same way. Both events deliver a
`RawPollVoteActionEvent` with `user_id`, `message_id`, `channel_id`,
`answer_id` and an optional `guild_id`. The message cache is not needed.
The intents `guild_polls` (bit 24) and `dm_polls` (bit 25) are on by
default; `polls` switches both. `message_content`, by contrast, governs
reading the poll object and is a separate intent.

## Forwards

```python
reference = source.to_reference(type=discord.MessageReferenceType.forward)
sent = await destination.send(reference=reference)
snapshot = sent.message_snapshots[0] if sent.message_snapshots else None
```

The library sends reference type 1 together with the source's message and
channel ID. Without an explicit type the previous reply behaviour is
unchanged. Discord checks access to the source and its content; polls, for
example, cannot be forwarded. Missing access to the content surfaces as
Discord error `160014`.

`message.message_snapshots` is a tuple; ordinary messages have an empty
tuple. A snapshot is a copy Discord stored, without an author, and not a
second full `Message`. `content`, `embeds`, `attachments`, `components` and
the other snapshot fields refer to the moment of forwarding. Later changes
to the source do not affect them. `message.reference` points to the source;
`message.flags.has_snapshot` mirrors the Discord flag.

## Verification

- **Offline** (PowerShell or Git Bash, in the fork): `py -m unittest -v test_poll_and_forward`.
  Covers guild and DM payloads for both vote events, missing versus empty
  counts, REST paths, JSON/multipart and the reference models.
- **Live, 2026-12-05** (PowerShell or Git Bash, in the fork):
  `py tools/live_test/run.py poll_roundtrip forward_roundtrip`.
  Discord returned two answers, zero voters, an expiry moved forward and a
  final count. The forward held exactly one snapshot whose text and embed
  stayed unchanged after the original was edited.
  Votes by a human and DM delivery are only checked offline.

Specification: [Polls](https://docs.discord.com/developers/resources/poll),
[Messages and references](https://docs.discord.com/developers/resources/message#message-reference-object),
[Gateway vote events](https://docs.discord.com/developers/events/gateway-events#message-poll-vote-add),
[Intents](https://docs.discord.com/developers/events/gateway#list-of-intents).
