"""Offline checks for embed flags, ``flags_new`` and interaction permissions.

Payload shapes are taken from the official Discord docs (read 2026-12-05):
``resources/message`` (embed flags, embed media flags), ``resources/application``
(``flags_new``) and ``interactions/receiving-and-responding`` (``app_permissions``
on the interaction and on resolved channels).
"""

import unittest
from types import SimpleNamespace

import discord
from discord.interactions import BaseInteraction, ResolvedData


EMBED = {
    'type': 'rich', 'title': 'Probe', 'flags': (1 << 4) | (1 << 6),
    'image': {'url': 'https://example.invalid/a.gif', 'flags': 1 << 5},
    'thumbnail': {'url': 'https://example.invalid/t.png'},
    'video': {'url': 'https://example.invalid/v.mp4', 'flags': 0},
}

USER = {'id': '500', 'username': 'probe', 'discriminator': '0', 'avatar': None}


class EmbedFlagTests(unittest.TestCase):
    """Reading the read-only embed flags and keeping them out of request payloads."""

    def test_flags_are_read(self) -> None:
        """Embed and media flags come from the payload; missing fields give an empty mask."""
        embed = discord.Embed.from_dict(EMBED)
        self.assertTrue(embed.flags.contains_explicit_content)
        self.assertTrue(embed.flags.contains_gore_content)
        self.assertFalse(embed.flags.contains_self_harm_content)
        self.assertFalse(embed.flags.is_content_inventory_entry)
        self.assertTrue(embed.image_flags.is_animated)
        self.assertFalse(embed.video_flags.is_animated)
        plain = discord.Embed(title='neu')
        self.assertEqual(plain.flags.value, 0)
        self.assertEqual(plain.image_flags.value, 0)
        self.assertEqual(plain.video_flags.value, 0)

    def test_request_payload_has_no_flags(self) -> None:
        """``to_dict()`` (used for sending) drops all flags, the source dict stays untouched."""
        embed = discord.Embed.from_dict(EMBED)
        payload = embed.to_dict()
        self.assertNotIn('flags', payload)
        self.assertNotIn('flags', payload['image'])
        self.assertNotIn('flags', payload['video'])
        self.assertEqual(payload['image']['url'], EMBED['image']['url'])
        self.assertEqual(embed.image_flags.value, 1 << 5)  # stripping must not touch the embed
        self.assertNotIn('flags', discord.Embed(title='neu').to_dict())

    def test_copy_and_read_only_dict_keep_flags(self) -> None:
        """``copy()`` keeps flags; ``include_read_only=True`` returns them."""
        embed = discord.Embed.from_dict(EMBED)
        copied = embed.copy()
        self.assertEqual(copied.flags.value, embed.flags.value)
        self.assertEqual(copied.image_flags.value, 1 << 5)
        full = embed.to_dict(include_read_only=True)
        self.assertEqual(full['flags'], EMBED['flags'])
        self.assertEqual(full['image']['flags'], 1 << 5)


class ApplicationFlagTests(unittest.TestCase):
    """``flags_new`` carries bits above 30 as a string and wins over ``flags``."""

    def test_flags_new_wins(self) -> None:
        """The documented example (``flags_new`` = "8192") and a bit above 30."""
        self.assertEqual(discord.ApplicationFlags._from_application_data({'flags': 0, 'flags_new': '8192'}).value, 8192)
        high = (1 << 33) | (1 << 13)
        flags = discord.ApplicationFlags._from_application_data({'flags': 1 << 13, 'flags_new': str(high)})
        self.assertEqual(flags.value, high)

    def test_fallbacks(self) -> None:
        """Without ``flags_new`` the old field is used, without both the mask is empty."""
        self.assertEqual(discord.ApplicationFlags._from_application_data({'flags': 1 << 23}).value, 1 << 23)
        self.assertEqual(discord.ApplicationFlags._from_application_data({}).value, 0)


class InteractionPermissionTests(unittest.TestCase):
    """``app_permissions`` and ``context`` on the interaction and on resolved channels."""

    def setUp(self) -> None:
        """A state stub with just what ``BaseInteraction.__init__`` touches for a DM interaction."""
        self.state = SimpleNamespace(
            http=None, user=None,
            _get_guild=lambda guild_id: None,
            _get_private_channel=lambda channel_id: None,
            store_user=lambda data: discord.User(state=self.state, data=data),
        )

    def dm_payload(self, **fields) -> dict:
        """A component interaction from a DM, shaped like the documented interaction object."""
        payload = {
            'id': '1', 'application_id': '2', 'type': 3, 'token': 'x', 'version': 1,
            'channel_id': '300', 'channel': {'id': '300', 'type': 1, 'recipients': [USER]},
            'user': USER, 'context': 1, 'locale': 'de', 'app_permissions': str((1 << 15) | (1 << 14) | (1 << 17)),
            'authorizing_integration_owners': {'1': '500'}, 'entitlements': [],
        }
        payload.update(fields)
        return payload

    def test_context_is_enum_member(self) -> None:
        """Before the fix ``context`` was the enum class itself (``try_enum`` arguments swapped)."""
        interaction = BaseInteraction(state=self.state, data=self.dm_payload())
        self.assertIs(interaction.context, discord.InteractionContextType.bot_dm)
        self.assertEqual(interaction.authorizing_user_id, 500)
        self.assertIsNone(interaction.authorizing_guild_id)

    def test_context_values_match_discord(self) -> None:
        """Discord: GUILD 0, BOT_DM 1, PRIVATE_CHANNEL 2 - the fork had 1/2/3 until 2026-12-05."""
        ict = discord.InteractionContextType
        self.assertEqual((ict.guild.value, ict.bot_dm.value, ict.private_channel.value), (0, 1, 2))
        self.assertIs(ict.user_dm, ict.private_channel)

    def test_command_payload_contexts(self) -> None:
        """What goes to Discord when registering: ``contexts=[guild]`` must be ``[0]``, not BOT_DM."""
        from discord.application_commands import SlashCommand

        async def func(interaction):
            pass

        command = SlashCommand(name='probe', description='d', func=func,
                               contexts=[discord.InteractionContextType.guild])
        self.assertEqual(command.to_dict()['contexts'], [0])

    def test_app_permissions_in_dm(self) -> None:
        """DMs carry ``app_permissions`` too (attach files, embed links, mention everyone)."""
        interaction = BaseInteraction(state=self.state, data=self.dm_payload())
        perms = interaction.app_permissions
        self.assertTrue(perms.attach_files and perms.embed_links and perms.mention_everyone)
        missing = BaseInteraction(state=self.state, data=self.dm_payload(app_permissions=None))
        self.assertIsNone(missing.app_permissions)

    def test_without_authorizing_owners(self) -> None:
        """A payload without ``authorizing_integration_owners`` must not raise."""
        payload = self.dm_payload()
        del payload['authorizing_integration_owners']
        interaction = BaseInteraction(state=self.state, data=payload)
        self.assertIsNone(interaction.authorizing_user_id)

    def test_resolved_channel_app_permissions(self) -> None:
        """Per-channel ``app_permissions`` from resolved channels; channels without it are left out."""
        state = SimpleNamespace(get_channel=lambda channel_id: None)
        data = {'channels': {
            '10': {'id': '10', 'name': 'a', 'type': 0, 'permissions': '1024', 'app_permissions': str(1 << 11)},
            '11': {'id': '11', 'name': 'b', 'type': 0, 'permissions': '1024'},
        }}
        resolved = ResolvedData(state=state, data=data, guild=None)
        perms = resolved.channel_app_permissions
        self.assertEqual(set(perms), {10})
        self.assertTrue(perms[10].send_messages)
        self.assertFalse(perms[10].view_channel)


if __name__ == '__main__':
    unittest.main()
