"""Offline-Vertragstests für Server-Identitäten, Rollenfarben und Sprachkanalstatus."""

import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
from discord.gateway import DiscordWebSocket
from discord.http import HTTPClient
from discord.state import ConnectionState


USER = {'id': '100', 'username': 'Beispiel', 'avatar': None, 'global_name': 'Anzeigename'}
IDENTITY = {'identity_guild_id': '200', 'identity_enabled': False, 'tag': 'TEST', 'badge': 'beispiel'}
ROLE = {'id': '300', 'name': 'Beispielrolle', 'color': 1}
CHANNEL = {'id': '400', 'name': 'Sprachtest', 'position': 1, 'permission_overwrites': []}
GUILD_ID = 200
CHANNEL_ID = 400
START_TIME = 1796461200


class GuildIdentityTests(unittest.TestCase):
    """Prüft optionale Identität in User-, Member- und Cache-Payloads."""

    def test_nullable_and_disabled(self) -> None:
        """Unterscheidet fehlendes Objekt, explizites null und ausgeblendeten Tag."""
        for data in (USER, {**USER, 'primary_guild': None}):
            self.assertIsNone(discord.User(state=None, data=data).primary_guild)
        user = discord.User(state=None, data={**USER, 'primary_guild': IDENTITY})
        self.assertEqual(user.primary_guild, discord.PrimaryGuild(200, False, 'TEST', 'beispiel'))
        user._update({**USER, 'primary_guild': {key: None for key in IDENTITY}})
        self.assertEqual(user.primary_guild, discord.PrimaryGuild(None, None, None, None))

    def test_member_partial_user_update_and_copy(self) -> None:
        """Identitätsänderungen bleiben in Vorher/Nachher sichtbar; andere Felder bleiben erhalten."""
        user = discord.User(state=None, data={**USER, 'primary_guild': IDENTITY})
        state = SimpleNamespace(store_user=lambda _: user)
        member = discord.Member(state=state, guild=None, data={'user': USER})
        self.assertIs(member.primary_guild, user.primary_guild)
        before, after = member._update_inner_user({'id': '100', 'primary_guild': None})
        self.assertFalse(before.primary_guild.identity_enabled)
        self.assertIsNone(after.primary_guild)
        self.assertEqual(after.username, USER['username'])
        self.assertEqual(after.global_name, USER['global_name'])
        self.assertIsNone(member._update_inner_user({'id': '100'}))

    def test_cache_preserves_omissions(self) -> None:
        """Ein bestehender Nutzer übernimmt explizite Änderungen, aber keine ausgelassenen Felder."""
        state = SimpleNamespace(_users={})
        store = ConnectionState.store_user.__get__(state)
        user = store({**USER, 'primary_guild': IDENTITY})
        self.assertEqual(store(USER).primary_guild.identity_guild_id, 200)
        self.assertIs(store({**USER, 'primary_guild': None}), user)
        self.assertIsNone(user.primary_guild)


class RoleColorsTests(unittest.IsolatedAsyncioTestCase):
    """Prüft das Schreiben und Lesen beider Farbformate."""

    async def test_create_and_update(self) -> None:
        """Verläufe bleiben bei einer Namensänderung unangetastet; Legacy-Setter bleiben nutzbar."""
        colors = discord.RoleColors(0x102030, 0x405060)
        role_payload = {**ROLE, 'colors': {'primary_color': 0x102030, 'secondary_color': 0x405060,
                                          'tertiary_color': None, 'future_field': 1}}
        api = SimpleNamespace(request=AsyncMock(return_value=role_payload))
        api.create_role = HTTPClient.create_role.__get__(api)
        api.edit_role = HTTPClient.edit_role.__get__(api)
        guild = SimpleNamespace(id=GUILD_ID, _state=SimpleNamespace(http=api), _add_role=Mock())
        role = await discord.Guild.create_role(guild, colors=colors)
        self.assertEqual(role.colors, colors)
        self.assertEqual(role.color.value, 0x102030)
        self.assertEqual(api.request.call_args.args[0].method, 'POST')
        self.assertIn('colors', api.request.call_args.kwargs['json'])
        self.assertNotIn('color', api.request.call_args.kwargs['json'])
        await role.edit(name='Neu')
        self.assertEqual(api.request.call_args.args[0].method, 'PATCH')
        self.assertEqual(api.request.call_args.kwargs['json'], {'name': 'Neu'})
        await role.edit(colour=discord.Colour(0x123456), unicode_emoji=None)
        self.assertIsNone(api.request.call_args.kwargs['json']['unicode_emoji'])
        self.assertEqual(api.request.call_args.kwargs['json']['colors'],
                         {'primary_color': 0x123456, 'secondary_color': None, 'tertiary_color': None})

    async def test_payload_validation_and_legacy_response(self) -> None:
        """Prüft Legacy-Antworten, unzulässige Kombinationen und holografische Farben."""
        role = discord.Role(state=SimpleNamespace(), guild=None, data=ROLE)
        self.assertEqual(role.colors, discord.RoleColors(1))
        for colors in (discord.RoleColors(True), discord.RoleColors(-1), discord.RoleColors(1, 2, 3)):
            with self.subTest(colors=colors), self.assertRaises(discord.InvalidArgument):
                await role.edit(colors=colors)
        with self.assertRaises(discord.InvalidArgument):
            await role.edit(colors=discord.RoleColors(1), color=2)
        self.assertEqual(discord.RoleColors(11127295, 16759788, 16761760)._to_dict()['tertiary_color'], 16761760)


class VoiceChannelInfoTests(unittest.IsolatedAsyncioTestCase):
    """Prüft REST-Route, Gateway-Opcode und alle drei Parser."""

    def setUp(self) -> None:
        """Baut ein echtes Sprachkanalmodell mit gemocktem HTTP und Gateway."""
        self.api = SimpleNamespace(request=AsyncMock())
        self.api.set_voice_channel_status = HTTPClient.set_voice_channel_status.__get__(self.api)
        self.ws = SimpleNamespace(REQUEST_CHANNEL_INFO=43, send_as_json=AsyncMock())
        self.ws.request_channel_info = DiscordWebSocket.request_channel_info.__get__(self.ws)
        self.state = SimpleNamespace(dispatch=Mock(), http=self.api, _get_websocket=Mock(return_value=self.ws))
        self.guild = SimpleNamespace(id=GUILD_ID, _state=self.state)
        self.channel = discord.VoiceChannel(guild=self.guild, state=self.state, data=CHANNEL)
        self.guild.get_channel = {CHANNEL_ID: self.channel}.get
        self.state._get_guild = {GUILD_ID: self.guild}.get

    async def test_status_put(self) -> None:
        """Sendet Setzen und Löschen ohne vorzeitiges Überschreiben des lokalen Caches."""
        for value in ('x' * 500, None):
            await self.channel.set_status(value, reason='Offline-Test')
            route, = self.api.request.call_args.args
            self.assertEqual(route.method, 'PUT')
            self.assertTrue(route.url.endswith('/channels/400/voice-status'))
            self.assertEqual(self.api.request.call_args.kwargs, {'json': {'status': value}, 'reason': 'Offline-Test'})
        self.assertIsNone(self.channel.status)
        with self.assertRaises(discord.InvalidArgument):
            await self.channel.set_status('x' * 501)

    async def test_opcode(self) -> None:
        """Sendet die dokumentierte Anforderung; ohne WebSocket kommt ClientException."""
        await discord.Guild.request_voice_channel_info(self.guild)
        self.ws.send_as_json.assert_awaited_once_with({
            'op': 43, 'd': {'guild_id': '200', 'fields': ['status', 'voice_start_time']},
        })
        self.state._get_websocket.return_value = None
        with self.assertRaises(discord.ClientException):
            await discord.Guild.request_voice_channel_info(self.guild)

    def test_gateway_parsers(self) -> None:
        """Prüft neue Werte, leere Werte, fremde IDs und ausgelassene Felder."""
        base = {'id': '400', 'guild_id': '200'}
        status = ConnectionState.parse_voice_channel_status_update.__get__(self.state)
        start = ConnectionState.parse_voice_channel_start_time_update.__get__(self.state)
        channel_info = ConnectionState.parse_channel_info.__get__(self.state)
        status({**base, 'status': 'Bereit'})
        self.state.dispatch.assert_called_once_with('voice_channel_status_update', self.channel, None, 'Bereit')
        start({**base, 'voice_start_time': START_TIME})
        expected = datetime.fromtimestamp(START_TIME, timezone.utc)
        self.assertEqual(self.channel.voice_start_time, expected)
        self.channel._update(self.guild, CHANNEL)
        channel_info({'guild_id': '200', 'channels': [{'id': '400'}, {'id': '999', 'status': 'ignoriert'}]})
        self.assertEqual(self.channel.status, 'Bereit')
        self.assertEqual(self.channel.voice_start_time, expected)
        status({**base, 'status': ''})
        self.state.dispatch.assert_called_with('voice_channel_status_update', self.channel, 'Bereit', None)
        status({**base, 'status': 'Bereit'})
        channel_info({'guild_id': '200', 'channels': [{'id': '400', 'status': ''}]})
        self.assertIsNone(self.channel.status)
        entries = [{'id': '400', 'status': None, 'voice_start_time': None}]
        channel_info({'guild_id': '200', 'channels': entries})
        self.state.dispatch.assert_called_with('channel_info', GUILD_ID, entries)
        self.assertIsNone(self.channel.status)
        self.assertIsNone(self.channel.voice_start_time)
        start({**base, 'voice_start_time': START_TIME})
        start(base)
        self.state.dispatch.assert_called_with('voice_channel_start_time_update', self.channel, expected, None)
        self.state.dispatch.reset_mock()
        status({**base, 'guild_id': '999', 'status': 'unbekannt'})
        self.state.dispatch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
