# Architecture — how the modules work together

What each of the 95 modules contains is listed in [module-map.md](module-map.md),
generated from the code. This page explains the **paths through them**: what
happens between `client.run()` and an `on_message`, between a button click and
your `on_click`, between `channel.send()` and Discord.

Every claim below names the function it comes from. Line numbers are left out
on purpose — they go stale with the next commit, function names rarely do.

Measured against commit `dd8c409` + this page, 2026-12-05.

## The layers

```
 your bot code
     │
 ext.commands ── Bot, Cog, Command, Context        ext.tasks ── Loop
     │  (Bot subclasses Client)                         (independent of the gateway)
     ▼
 client.Client ─────────────── owns ──────────────┐
     │ owns                                       │
     ▼                                            ▼
 state.ConnectionState  ◄── parse_* ──  gateway.DiscordWebSocket
     │  cache + dispatch                      (one per shard)
     │
     ├── models: guild, channel, member, message, role, interactions, components, ...
     │     every model keeps a reference to the ConnectionState (`self._state`)
     │     and calls REST through `self._state.http`
     ▼
 http.HTTPClient + Route ── aiohttp ──► https://discord.com/api/v10
     
 leaf modules used by all of the above:
 enums, flags, errors, utils, mixins, object, colour, permissions, types/*
```

Two consequences worth knowing:

- **Models never talk to the gateway directly.** A `Message` that you edit
  calls `self._state.http.edit_message(...)`. The *result* of the edit comes
  back later as a `MESSAGE_UPDATE` event through the gateway, which updates
  the cache. REST answer and gateway event are two separate paths.
- **`types/` is never executed at runtime** in the normal sense — the
  TypedDicts there only describe payloads for type checkers. Most imports of
  it sit under `if TYPE_CHECKING:` (see the *Type only* lines in the module
  map).

## Startup: from `run()` to `on_ready`

| Step | Where |
| --- | --- |
| `Client.run()` creates the event loop and calls `start()` | `client.Client.run`, `.start` |
| `login()` validates the token with `GET /users/@me` | `client.Client.login` → `http.HTTPClient.static_login` |
| `connect()` asks for the gateway URL and opens the WebSocket | `client.Client.connect` → `gateway.DiscordWebSocket.from_client` → `http.get_gateway(v=gateway_version)` |
| `HELLO` → heartbeat thread starts, `IDENTIFY` with token and `Intents` | `gateway.DiscordWebSocket.received_message`, `KeepAliveHandler`, `.identify` |
| `connect()` then loops over `ws.poll_event()` until the connection drops | `client.Client.connect` |
| `READY` → cache filled, guilds requested (member chunking if the intent allows it) | `state.ConnectionState.parse_ready` |
| after the last `GUILD_CREATE` (or a timeout): **application commands are synced**, then `on_ready` | `state.ConnectionState._delay_ready` → `client._request_sync_commands()` → `dispatch('ready')` |

⚠ **Command sync runs before `on_ready`**, and only if
`Client(sync_commands=True)` is set (default `False`, `client.Client.__init__`).
A bot that never sets it never registers new slash commands.

Disconnects are handled inside `Client.connect`: `ReconnectWebSocket` and
resumable close codes lead to a **resume** (session id + sequence), everything
else to a new identify with exponential backoff (`backoff.ExponentialBackoff`).

## From the gateway to `on_<event>`

```
DiscordWebSocket.received_message(msg)
  ├─ op DISPATCH, t = 'MESSAGE_CREATE'
  ├─ func = self._discord_parsers['MESSAGE_CREATE']      # = ConnectionState.parsers
  │     unknown t → log.info('Unknown event ...') and nothing else
  └─ func(data)  →  ConnectionState.parse_message_create(data)
                      ├─ builds Message, updates the cache
                      └─ self.dispatch('message', message)
                            └─ Client.dispatch('message', ...)
                                 ├─ resolves matching wait_for('message') futures
                                 ├─ runs listeners added with add_listener()
                                 └─ schedules Client.on_message (if defined) as a task
```

- `ConnectionState.parsers` is built once in `ConnectionState.__init__` from
  all methods named `parse_*` (name upper-cased → gateway event name).
- **Adding support for a new gateway event means adding one `parse_*` method.**
  The full table of handled events and what they dispatch is in
  [events-and-routes.md](events-and-routes.md).
- Every handler runs as its own task (`Client._schedule_event`). An exception
  in your handler goes to `on_error`; it does not stop the gateway.

## Interactions: slash commands, buttons, selects, modals

All interactions arrive as one gateway event, `INTERACTION_CREATE`, and are
split by type in `state.ConnectionState.parse_interaction_create`:

| Interaction type | What happens |
| --- | --- |
| Application command, autocomplete | command looked up **by id** (`Client._get_application_command`) → `SlashCommand._parse_arguments` converts the options → your callback |
| Component, button | `on_button_click` **and** `on_raw_button_click` |
| Component, select (types 3, 5, 6, 7, 8) | `on_selection_select` **and** `on_raw_selection_select` |
| Modal submit | `on_modal_submit` |

The non-raw events only fire when the message the component sits on is
**cached**. The raw ones always fire — that is why `custom_id` routing is
built on the raw ones.

### `custom_id` routing — the reason this fork exists

`Client.on_click(custom_id=...)` and `Cog.on_click(...)` compile the
`custom_id` into a regex and register a listener on `raw_button_click`
(`client.Client.on_click`, `ext.commands.bot.BotBase.add_interaction_listener`).
For every click, `pattern.match(str(custom_id))` decides; the match object is
stored on the interaction as `interaction.match`.

Because the routing lives in code and not in a `View` object in memory,
**buttons keep working after a restart**, on messages of any age.

⚠ `re.match` anchors only at the start. `custom_id='ticket'` also catches
`ticket_delete`. Always write `^ticket$`.

Cogs register these listeners in `Cog._inject` (on `add_cog`) and remove them
in `Cog._eject` — reloading an extension therefore swaps the handlers cleanly.

### Prefix commands

`ext.commands.Bot.on_message` → `process_commands` → `get_context` (prefix
match, `view.StringView` tokenizes) → `invoke` → checks, cooldowns, converters
→ your command. **This needs the Message Content intent** — without it
`message.content` is empty and no prefix ever matches. Messages that
@mention the bot, DMs and replies to the bot are the exceptions where content
is still delivered.

## REST: from `channel.send()` to Discord

```
TextChannel.send()  (abc.Messageable.send)
  └─ state.http.send_message(channel_id, ...)
       └─ HTTPClient.request(Route('POST', '/channels/{channel_id}/messages', channel_id=...))
            ├─ wait if the global rate limit is active   (_global_over)
            ├─ take the lock of this bucket               (_locks[route.bucket])
            ├─ up to 5 tries: 429 → sleep retry_after; 500/502 → sleep 1, 3, 5 ... s
            │     (not retried: 503 → DiscordServerError, 504 → plain HTTPException)
            └─ JSON → back to send(), which builds the Message
```

- `Route.bucket` is `channel_id:guild_id:path` — computed locally. The
  library does **not** read Discord's `X-RateLimit-Bucket` header, so two
  routes that share a bucket at Discord are tracked separately here. Rarely a
  problem at small scale, but it explains occasional 429 warnings in the log.
- `Route.BASE` is `https://discord.com/api/v10`; `Client(gateway_version=...)`
  changes REST **and** gateway version together.
- All routes: [events-and-routes.md](events-and-routes.md#rest-routes).

## Voice

```
VoiceChannel.connect()  (abc.Connectable.connect)
  └─ VoiceClient.connect()
       ├─ main gateway: op 4 VOICE_STATE_UPDATE   (Guild.change_voice_state)
       ├─ waits for VOICE_STATE_UPDATE + VOICE_SERVER_UPDATE
       │     → VoiceClient.on_voice_state_update / on_voice_server_update
       └─ DiscordVoiceWebSocket.from_client()   wss://<endpoint>/?v=8
            IDENTIFY (max_dave_protocol_version) → READY → UDP IP discovery
            → SELECT_PROTOCOL (aead_xchacha20_poly1305_rtpsize) → SESSION_DESCRIPTION
            → DAVE opcodes 21–31 (binary frames) set up the MLS group

sending:   AudioPlayer thread → opus.Encoder → DAVE encrypt_opus → transport encrypt → UDP
receiving: UDP → transport decrypt → sink.RawData (header split) → DAVE decrypt → opus.Decoder → Sink
```

Details, including what is built but **not yet proven against a real voice
channel**: [voice-dave.md](voice-dave.md).

## Where the fork additions plug in

| Addition | Touches | Page |
| --- | --- | --- |
| Components V2 | `components`, `types/message`, `message` (parsing), `abc.Messageable.send` (`IS_COMPONENTS_V2` flag) | [components-v2.md](components-v2.md) |
| Soundboard | `soundboard`, `guild` (methods), `http` (routes), `state` (4 parsers), `gateway` (`request_soundboard_sounds`) | [soundboard.md](soundboard.md) |
| Voice / DAVE | `voice_client`, `gateway` (voice socket), `sink` | [voice-dave.md](voice-dave.md) |
| Flags, enums, application emojis | `flags`, `enums`, `client`, `http` | [flags-and-enums.md](flags-and-enums.md) |

## Import order and cycles

`discord/__init__.py` imports almost every module with `from .x import *`.
Many models need each other (a `Message` has a `Member`, a `Member` a
`Guild`, a `Guild` messages ...). The library breaks those cycles two ways:

1. **Type-only imports** under `if TYPE_CHECKING:` — never run.
2. **Imports inside functions** (e.g. `from .http import json_or_text` inside
   `auto_updater.AutoUpdateChecker.request`) — run on first call.

When adding a module: import leaf modules (`enums`, `utils`, `errors`,
`flags`) at the top, models only inside functions or under `TYPE_CHECKING`.
`py tools/module_map.py` shows the result in the *Imports* / *Imported by*
lines.
