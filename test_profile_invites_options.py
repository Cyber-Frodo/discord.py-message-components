"""Offline checks for the bot member profile, invite targets/roles and ``file_types`` on options.

Payload shapes from the official Discord docs (read 2026-12-05): ``resources/guild``
(Modify Current Member), ``resources/channel`` (Create Channel Invite),
``resources/invite`` (target user routes, invite object) and
``interactions/application-commands`` (``file_types``). The routes themselves are
proven live in ``tools/live_test/scenarios.py``.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
from discord.application_commands import SlashCommand, SlashCommandOption
from discord.http import HTTPClient, Route, _target_users_csv
from discord.member import Member


MEMBER = {'user': {'id': '42', 'username': 'bot', 'discriminator': '0', 'avatar': None},
          'roles': [], 'joined_at': None, 'deaf': False, 'mute': False}


def fake_http() -> SimpleNamespace:
    """An object with the real HTTPClient route builders and a mocked ``request``."""
    api = SimpleNamespace(request=AsyncMock(return_value=dict(MEMBER, nick='neu', avatar='abc', banner=None)))
    for name in ('edit_my_member', 'edit_member', 'create_invite', 'get_invite_target_users',
                 'add_invite_target_user', 'remove_invite_target_user', 'bulk_add_invite_target_users',
                 'bulk_remove_invite_target_users', 'replace_invite_target_users',
                 'get_invite_target_users_job_status'):
        setattr(api, name, getattr(HTTPClient, name).__get__(api))
    return api


class MemberProfileTests(unittest.IsolatedAsyncioTestCase):
    """``Member.edit`` with avatar/banner/bio on the own member."""

    def make_member(self, own: bool) -> Member:
        """A member whose ``_state.self_id`` matches (own) or not."""
        self.http = fake_http()
        state = SimpleNamespace(http=self.http, self_id=42 if own else 1,
                                store_user=lambda data: discord.User(state=state, data=data))
        guild = SimpleNamespace(id=7, get_role=lambda i: None)
        return Member(data=MEMBER, guild=guild, state=state)

    async def test_one_request_to_members_me(self) -> None:
        """nick + avatar + banner + bio go out together to PATCH /guilds/7/members/@me."""
        member = self.make_member(own=True)
        png = bytes.fromhex('89504e470d0a1a0a') + b'0' * 8
        result = await member.edit(nick='neu', avatar=png, banner=None, bio='hallo', reason='test')
        self.assertEqual(self.http.request.await_count, 1)
        route, = self.http.request.await_args.args
        kwargs = self.http.request.await_args.kwargs
        self.assertEqual((route.method, route.path), ('PATCH', '/guilds/{guild_id}/members/@me'))
        self.assertEqual(kwargs['json']['nick'], 'neu')
        self.assertTrue(kwargs['json']['avatar'].startswith('data:image/png;base64,'))
        self.assertIsNone(kwargs['json']['banner'])
        self.assertEqual(kwargs['json']['bio'], 'hallo')
        self.assertEqual(kwargs['reason'], 'test')
        self.assertIs(result, member)
        self.assertEqual((member.nick, member.guild_avatar), ('neu', 'abc'))

    async def test_profile_fields_only_for_own_member(self) -> None:
        """avatar/banner/bio on another member raise before any request."""
        member = self.make_member(own=False)
        with self.assertRaises(TypeError):
            await member.edit(bio='x')
        self.http.request.assert_not_awaited()

    def test_member_update_keeps_missing_avatar(self) -> None:
        """A gateway update without ``avatar`` keeps it, one with ``avatar`` replaces it."""
        member = self.make_member(own=True)
        member.guild_avatar = 'alt'
        member._update(dict(MEMBER))
        self.assertEqual(member.guild_avatar, 'alt')
        member._update(dict(MEMBER, avatar='neu', banner='b'))
        self.assertEqual((member.guild_avatar, member.guild_banner), ('neu', 'b'))


class InviteTests(unittest.IsolatedAsyncioTestCase):
    """Request shapes of the invite routes and the parsed invite fields."""

    async def test_create_with_targets_and_roles(self) -> None:
        """Up to 1000 IDs go out as JSON strings, together with role_ids."""
        api = fake_http()
        await api.create_invite(1, target_user_ids=[5, 6], role_ids=[9])
        payload = api.request.await_args.kwargs['json']
        self.assertEqual(payload['target_user_ids'], ['5', '6'])
        self.assertEqual(payload['role_ids'], ['9'])
        await api.create_invite(1)
        payload = api.request.await_args.kwargs['json']
        self.assertNotIn('target_user_ids', payload)
        self.assertNotIn('role_ids', payload)

    async def test_create_with_more_than_1000_uses_csv(self) -> None:
        """1001 IDs switch to multipart: payload_json + target_users_file, no JSON body."""
        api = fake_http()
        await api.create_invite(1, target_user_ids=list(range(1, 1002)))
        kwargs = api.request.await_args.kwargs
        self.assertNotIn('json', kwargs)
        names = [part['name'] for part in kwargs['form']]
        self.assertEqual(names, ['payload_json', 'target_users_file'])
        self.assertNotIn('target_user_ids', kwargs['form'][0]['value'])
        csv = kwargs['form'][1]['value'].read().decode()
        self.assertEqual(csv.splitlines()[0], 'user_id')
        self.assertEqual(len(csv.splitlines()), 1002)

    def test_csv_builder(self) -> None:
        """Header ``user_id``, one ID per line, trailing newline."""
        self.assertEqual(_target_users_csv([1, '22']).fp.read(), b'user_id\n1\n22\n')

    async def test_target_user_methods(self) -> None:
        """One user uses the single route, more use bulk; the CSV answer is parsed to ints."""
        api = fake_http()
        state = SimpleNamespace(http=api, store_user=lambda d: d, _get_guild=lambda i: None)
        invite = discord.Invite(state=state, data={'code': 'abc', 'roles': [{'id': '9', 'name': 'r'}],
                                                   'flags': 1, 'expires_at': None, 'target_type': 1})
        self.assertEqual(invite.role_ids, [9])
        self.assertTrue(invite.flags.is_guest_invite)
        self.assertIs(invite.target_type, discord.InviteTargetType.stream)
        self.assertEqual([r.id for r in invite.roles], [9])

        await invite.add_target_users(discord.Object(5))
        route = api.request.await_args.args[0]
        self.assertEqual((route.method, route.url.rsplit('/', 3)[-3:]), ('PUT', ['abc', 'target-users', '5']))
        await invite.remove_target_users(*(discord.Object(i) for i in range(2001)))
        calls = api.request.await_args_list[-3:]
        self.assertEqual([len(c.kwargs['json']['user_ids']) for c in calls], [1000, 1000, 1])
        self.assertTrue(all(c.args[0].url.endswith('/bulk-delete') for c in calls))

        api.request.return_value = 'user_id\n5\n6\n'
        self.assertEqual(await invite.fetch_target_users(), [5, 6])
        api.request.return_value = ''
        self.assertEqual(await invite.fetch_target_users(), [])
        api.request.return_value = {'status': 3, 'total_users': 2, 'processed_users': 1,
                                    'created_at': '2025-01-08T12:00:00.000000+00:00',
                                    'completed_at': None, 'error_message': 'Failed to parse CSV file'}
        job = await invite.fetch_target_users_job_status()
        self.assertEqual((job.status, job.error_message), (job.FAILED, 'Failed to parse CSV file'))


class FileTypesOptionTests(unittest.TestCase):
    """``file_types`` on ATTACHMENT options."""

    async def func(self, interaction, datei):
        """Dummy callback."""

    def test_payload_and_validation(self) -> None:
        """Sent only when set; rejected on other option types and above 10 entries."""
        option = SlashCommandOption(discord.OptionType.attachment, 'datei', 'd', file_types=['image', '.pdf'])
        self.assertEqual(option.to_dict()['file_types'], ['image', '.pdf'])
        self.assertNotIn('file_types', SlashCommandOption(discord.OptionType.attachment, 'datei', 'd').to_dict())
        with self.assertRaises(TypeError):
            SlashCommandOption(str, 'text', 'd', file_types=['image'])
        with self.assertRaises(ValueError):
            SlashCommandOption(discord.OptionType.attachment, 'datei', 'd', file_types=[f'.x{i}' for i in range(11)])

    def test_sync_compare_ignores_order(self) -> None:
        """Discord returns file_types in any order - the startup sync must still see 'unchanged'."""
        command = SlashCommand(name='probe', description='d', func=self.func, options=[
            SlashCommandOption(discord.OptionType.attachment, 'datei', 'd', file_types=['image', '.pdf'])])
        remote = command.to_dict()
        remote['options'][0]['file_types'] = ['.pdf', 'image']
        self.assertTrue(command == remote)
        remote['options'][0]['file_types'] = ['image']
        self.assertFalse(command == remote)


if __name__ == '__main__':
    unittest.main()
