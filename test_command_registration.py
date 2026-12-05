"""Offline checks for what goes to Discord when registering application commands.

Covers ``allow_dm`` (deprecated in favour of ``contexts``), user/message context
commands and the payload sent on sync. Values per Discord's docs
(``interactions/application-commands``, read 2026-12-05): contexts GUILD 0,
BOT_DM 1, PRIVATE_CHANNEL 2; ``dm_permission`` is deprecated.
"""

import unittest
import warnings
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
from discord.application_commands import MessageCommand, SlashCommand, UserCommand
from discord.ext import commands

GUILD = discord.InteractionContextType.guild
BOT_DM = discord.InteractionContextType.bot_dm


async def func(interaction, *args):
    """Dummy callback."""


def build(cls, **kwargs):
    """Build a command and return it together with the warnings raised while building."""
    extra = {'description': 'd'} if cls is SlashCommand else {}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        command = cls(name='probe', func=func, **extra, **kwargs)
    return command, [w for w in caught if issubclass(w.category, DeprecationWarning)]


class AllowDmTests(unittest.TestCase):
    """``allow_dm`` warns only when passed and otherwise follows ``contexts``."""

    def test_not_passed_no_warning(self) -> None:
        """Before 2026-12-05 every command warned, because the subclasses defaulted to ``True``."""
        for cls in (SlashCommand, UserCommand, MessageCommand):
            command, caught = build(cls)
            self.assertEqual(caught, [], cls.__name__)
            self.assertTrue(command.allow_dm)
            self.assertIs(command.to_dict()['dm_permission'], True)

    def test_explicit_value_kept_and_warned(self) -> None:
        """The CoC bot passes ``allow_dm=False``: same payload as before, still warned."""
        command, caught = build(SlashCommand, allow_dm=False)
        self.assertEqual(len(caught), 1)
        payload = command.to_dict()
        self.assertIs(payload['dm_permission'], False)
        self.assertIsNone(payload['contexts'])

    def test_follows_contexts(self) -> None:
        """``contexts=[guild]`` means no DMs; with ``bot_dm`` it means DMs."""
        command, caught = build(SlashCommand, contexts=[GUILD])
        self.assertEqual(caught, [])
        self.assertEqual(command.to_dict()['contexts'], [0])
        self.assertIs(command.to_dict()['dm_permission'], False)
        command, _ = build(SlashCommand, contexts=[GUILD, BOT_DM])
        self.assertIs(command.allow_dm, True)

    def test_from_api_no_warning(self) -> None:
        """Commands read back from Discord keep its ``dm_permission`` without warning."""
        data = {'id': '1', 'application_id': '2', 'type': 3, 'name': 'probe', 'version': '1',
                'dm_permission': False, 'contexts': [0], 'default_member_permissions': None}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            command = MessageCommand.from_dict(None, dict(data))
        self.assertEqual([w for w in caught if issubclass(w.category, DeprecationWarning)], [])
        self.assertIs(command.allow_dm, False)
        self.assertEqual(command.contexts, {GUILD})


class SubcommandDmTests(unittest.IsolatedAsyncioTestCase):
    """Check the global registration body after two decorators merge contexts."""

    async def test_merge_and_explicit_override_reach_http(self) -> None:
        """Exercise both decorator paths and retain an explicit False on the first child."""
        async def cog_callback(self, interaction):
            """Dummy Cog callback with the expected signature."""

        for use_cog in (False, True):
            for initial, added, override, expected_contexts, expected_dm in (
                ({}, [GUILD], {}, {0}, False),
                ({'allowed_contexts': [GUILD]}, [BOT_DM], {}, {0, 1}, True),
                ({'allowed_contexts': [GUILD]}, [BOT_DM], {'allow_dm': False}, {0, 1}, False),
            ):
                with self.subTest(cog=use_cog, initial=initial, added=added, override=override):
                    client = discord.Client()
                    client.app = SimpleNamespace(id=1, name='test')
                    client.http.request = AsyncMock(return_value=[])
                    if use_cog:
                        class ProbeCog(commands.Cog):
                            """Isolated Cog registry for one test case."""

                            __application_commands_by_type__ = {'chat_input': {}, 'message': {}, 'user': {}}

                        decorator = ProbeCog.slash_command
                        callback = cog_callback
                        client._application_commands_by_type = ProbeCog.__application_commands_by_type__
                    else:
                        decorator = client.slash_command
                        callback = func
                    with warnings.catch_warnings():
                        warnings.simplefilter('ignore', DeprecationWarning)
                        decorator(name='first', base_name='probe', **initial, **override)(callback)
                        decorator(name='second', base_name='probe', allowed_contexts=added)(callback)
                    await client._sync_commands()
                    request = client.http.request.await_args
                    self.assertEqual(request.args[0].method, 'PUT')
                    payload, = request.kwargs['json']
                    self.assertEqual(set(payload['contexts']), expected_contexts)
                    self.assertIs(payload['dm_permission'], expected_dm)


class SyncCompareTests(unittest.TestCase):
    """The startup sync must see Discord's stored copy as unchanged - and real changes as changes.

    Discord's answers were measured live on 2026-12-05 (``tools/live_test``): guild commands come
    back without ``contexts``/``dm_permission`` but with ``guild_id``; global commands registered
    without ``integration_types`` come back with ``[0]``.
    """

    def remote(self, command, *, guild: bool, **changes) -> dict:
        """Discord's copy of *command* as measured, plus *changes*."""
        data = dict(command.to_dict(), id='1', application_id='2', version='1')
        if guild:
            data.update(guild_id='3', contexts=None, integration_types=None)
            data.pop('dm_permission', None)
        else:
            data.setdefault('dm_permission', True)
            data['integration_types'] = [0]
        data.update(changes)
        return data

    def test_unchanged_is_equal(self) -> None:
        """Plain, ``contexts=[guild]`` and ``allow_dm=False`` - global and guild."""
        for kwargs in ({}, {'contexts': [GUILD]}, {'allow_dm': False}):
            command, _ = build(SlashCommand, **kwargs)
            self.assertTrue(command == self.remote(command, guild=False), kwargs)
            self.assertTrue(command == self.remote(command, guild=True), kwargs)

    def test_real_changes_detected(self) -> None:
        """Description, contexts, dm_permission and integration types still count as changes."""
        command, _ = build(SlashCommand, contexts=[GUILD])
        self.assertFalse(command == self.remote(command, guild=False, description='alt'))
        self.assertFalse(command == self.remote(command, guild=True, description='alt'))
        self.assertFalse(command == self.remote(command, guild=False, contexts=[0, 1]))
        plain, _ = build(SlashCommand)
        self.assertFalse(plain == self.remote(plain, guild=False, dm_permission=False))
        self.assertFalse(plain == self.remote(plain, guild=False, integration_types=[0, 1]))


class ContextCommandTests(unittest.TestCase):
    """User and message context commands could not be built or serialised before 2026-12-05."""

    def test_message_command_builds(self) -> None:
        """``MessageCommand.__init__`` referenced ``inntegration_types`` (NameError) since 2024-11-05."""
        command, _ = build(MessageCommand)
        self.assertEqual(command.to_dict()['type'], 3)

    def test_user_command_serialises(self) -> None:
        """``UserCommand`` without ``name_localizations`` crashed in ``to_dict`` (None.to_dict())."""
        command, _ = build(UserCommand)
        payload = command.to_dict()
        self.assertEqual(payload['type'], 2)
        self.assertEqual(payload['name_localizations'], command.name_localizations.to_dict())


if __name__ == '__main__':
    unittest.main()
