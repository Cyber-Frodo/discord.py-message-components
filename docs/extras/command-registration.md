# Registering application commands: sync, `allow_dm`, context commands

Fixed and measured on 2026-12-05. Live checks:
`context_commands_roundtrip` and the opt-in `subcommand_dm_roundtrip` in
`tools/live_test/scenarios.py`. Offline checks are in
`test_command_registration.py` and `test_client_shutdown.py`.

## The startup sync no longer re-uploads unchanged commands

With `Client(sync_commands=True)` the library compares each local command with
Discord's stored copy and only uploads differences. That comparison
(`ApplicationCommand.__eq__`) did not match what Discord actually stores:

| Discord's stored copy (measured) | Effect before |
| --- | --- |
| **Global** command registered without `integration_types` comes back with `integration_types: [0]` | every global command compared unequal - all were **bulk-overwritten on every start** |
| **Guild** command: `contexts` and `dm_permission` are not stored (missing / `null`) | a guild command with `contexts` made the comparison raise `TypeError` |
| `file_types` on options come back in varying order | see [profile-invites-flags.md](profile-invites-flags.md#file_types-on-attachment-options) |

The comparison now accepts Discord's default `integration_types` when none
were set, and skips `contexts`/`dm_permission` for guild commands (recognised
by `guild_id` in Discord's copy). Real changes - description, options,
contexts or integration types of a global command, `dm_permission` - are
still detected (offline test `test_real_changes_detected`).

Seen in production before the fix: a bot restarted hourly by systemd logged
"Detected 8 updated/new global application-commands, bulk overwriting them"
on **every** start, although nothing had changed.

## `allow_dm`

`allow_dm` is deprecated in favour of `contexts`
(`InteractionContextType`). Behaviour since 2026-12-05:

| You pass | `allow_dm` / sent `dm_permission` | Warning |
| --- | --- | --- |
| nothing | `True` (as before) | none - **before, every command warned**, because the decorators and subclasses passed `True` as their default |
| `contexts=[...]` | `True` only if `bot_dm` is in `contexts` | none |
| `allow_dm=True/False` | that value | `DeprecationWarning` |

Before, `contexts=[InteractionContextType.guild]` still sent
`dm_permission: true`; Discord then stored `false` itself because `contexts`
wins. Commands read back from Discord (`from_dict`) take its value without a
warning.

Subcommands belong to one top-level command. When their decorators add
contexts to that command, its implicit `allow_dm` is derived from the merged
set at serialization and comparison time. A legacy value explicitly set on a
subcommand is not erased by a later decorator that omits it. Offline tests
capture the actual global sync request body for both the Client and Cog
decorators, with and without a legacy override. Live, a global command with
two subcommands came back with `contexts: [0, 1]` and `dm_permission: true`,
compared equal at startup, and returned Not Found on GET after deletion.
Run `py tools/live_test/run.py subcommand_dm_roundtrip` from the fork
(PowerShell or Git Bash) to repeat this on the dedicated test application.

## User and message context commands

Both were unusable before 2026-12-05:

- `MessageCommand(...)` raised `NameError` (`inntegration_types`, a typo since
  upstream commit `5a37e75`, 2024-11-05).
- `UserCommand(...)` without `name_localizations` crashed in `to_dict()`, i.e.
  at registration.
- Reading either back from Discord (`from_dict`) raised `TypeError`
  ("got multiple values for keyword argument") because `contexts`,
  `integration_types` and `name_localizations` were passed twice.

Live: a user, a message and a slash command were registered on the test guild,
read back, parsed with `from_dict` and compared equal; then deleted.

## Clean logout on `close()`

`Client.close()` closed the HTTP session before the gateway. That aborted the
websocket (close code **1006**, logged as "attempting a reconnect" on every
shutdown) and left Discord with a resumable session. The gateway is now
closed first with code **1000**; the log reads "closed with 1000, cannot
reconnect".

The gateway reader can return while the close handshake is still in progress.
`Client.run()` now waits for an in-progress shutdown before cancelling its
remaining tasks, so a call from an event handler cannot lose HTTP cleanup
when the reader exits. Concurrent callers share the same shutdown task.
An offline regression reproduced the race; a subsequent test-guild run
closed with code 1000 and reported no unclosed HTTP session or connector.
