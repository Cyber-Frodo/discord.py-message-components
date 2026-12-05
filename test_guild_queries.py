"""Offline-Gegenproben für Rechte, Rollenstatistik und Discord-Nachrichtensuche."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from yarl import URL

import discord
from discord.http import HTTPClient
from discord.state import ConnectionState


MESSAGE = {
    'id': '101', 'channel_id': '201', 'type': 0, 'edited_timestamp': None, 'flags': 0,
    'pinned': False, 'mention_everyone': False, 'tts': False, 'content': 'Beispiel',
    'author': {'id': '501', 'username': 'Beispiel'},
}


class GuildQueryTests(unittest.IsolatedAsyncioTestCase):
    """Prüft öffentliche Methoden bis zu Request-URL und JSON-Antwort."""

    def setUp(self) -> None:
        """Stellt echte HTTP-Routen ohne Netz sowie einen kleinen Nachrichten-Cache bereit."""
        self.api = SimpleNamespace(request=AsyncMock())
        for endpoint in ('get_channel_member_permissions', 'get_channel_role_permissions',
                         'get_guild_member_permissions', 'get_guild_role_permissions',
                         'get_guild_role_member_counts', 'search_guild_messages'):
            setattr(self.api, endpoint, getattr(HTTPClient, endpoint).__get__(self.api))
        self.state = SimpleNamespace(http=self.api, store_user=Mock())
        self.state.create_message = ConnectionState.create_message.__get__(self.state)
        self.guild = SimpleNamespace(id=301, _state=self.state)
        self.channel = SimpleNamespace(id=201, guild=self.guild, _state=self.state)
        self.guild.get_channel = {201: self.channel}.get
        self.state._get_guild = {301: self.guild}.get

    async def test_permission_routes(self) -> None:
        """Die vier GET-Routen erhalten ihre ID und Kanal-Maskierung ohne lokale Neuberechnung."""
        self.api.request.return_value = {'permissions': str((1 << 10) | (1 << 60))}
        expectations = (
            (discord.Guild.fetch_member_permissions, self.guild, 501, {}, '/guilds/301/permissions/member/501', None),
            (discord.Guild.fetch_role_permissions, self.guild, 601, {}, '/guilds/301/permissions/role/601', None),
            (discord.abc.GuildChannel.fetch_member_permissions, self.channel, 501, {'implicit': False},
             '/channels/201/permissions/member/501', {'implicit': 'false'}),
            (discord.ThreadChannel.fetch_role_permissions, self.channel, 601, {},
             '/channels/201/permissions/role/601', {'implicit': 'true'}),
        )
        for method, owner, identifier, kwargs, path, params in expectations:
            with self.subTest(path=path):
                result = await method(owner, identifier, **kwargs)
                self.assertIsInstance(result, discord.Permissions)
                self.assertEqual(result.value, (1 << 10) | (1 << 60))
                route, = self.api.request.call_args.args
                self.assertTrue(route.url.endswith(path))
                self.assertEqual(route.method, 'GET')
                self.assertEqual(self.api.request.call_args.kwargs.get('params'), params)

    async def test_role_counts(self) -> None:
        """Rollen-IDs werden int; null Mitglieder werden weder weggelassen noch umgedeutet."""
        self.api.request.return_value = {'601': 7, '602': 0}
        self.assertEqual(await discord.Guild.fetch_role_member_counts(self.guild), {601: 7, 602: 0})
        route, = self.api.request.call_args.args
        self.assertTrue(route.url.endswith('/guilds/301/roles/member-counts'))
        self.assertEqual(route.method, 'GET')

    async def test_search_filters_and_models(self) -> None:
        """Prüft echte Query-Kodierung, gruppierte Suchtreffer und einen nicht gecachten Thread."""
        self.api.request.return_value = {
            'messages': [[MESSAGE], [{**MESSAGE, 'id': '102', 'channel_id': '202'}]],
            'threads': [{'id': '202', 'type': 11, 'name': 'Beispielthread'}],
            'total_results': 42, 'doing_deep_historical_index': False,
        }
        page = await discord.Guild.search_messages(
            self.guild, '\u00e4 & b', limit=3, offset=10, channel_id=[201, 202],
            has=['file', '-link'], mention_everyone=False, include_nsfw=True,
        )
        route, = self.api.request.call_args.args
        self.assertTrue(route.url.endswith('/guilds/301/messages/search'))
        encoded = URL(route.url).with_query(self.api.request.call_args.kwargs['params']).query
        self.assertEqual(encoded.getall('channel_id'), ['201', '202'])
        self.assertEqual(encoded.getall('has'), ['file', '-link'])
        self.assertEqual(encoded['content'], '\u00e4 & b')
        self.assertEqual(encoded['mention_everyone'], 'false')
        self.assertEqual(encoded['include_nsfw'], 'true')
        self.assertEqual(encoded['limit'], '3')
        self.assertEqual(encoded['offset'], '10')
        self.assertEqual(page.total_results, 42)
        self.assertIsNone(page.retry_after)
        self.assertIs(page.messages[0].channel, self.channel)
        self.assertIsInstance(page.messages[1].channel, discord.PartialMessageable)
        self.assertEqual(page.messages[1].channel.type, discord.ChannelType.public_thread)
        self.assertEqual(page.messages[1].channel.partial_data['name'], 'Beispielthread')
        self.assertIs(page.messages[1].guild, self.guild)

    async def test_indexing_is_not_empty_result(self) -> None:
        """Ein 202-Payload meldet Wartezeit, null Treffer dagegen eine fertige Seite."""
        self.api.request.return_value = {'message': 'Index unavailable', 'code': 110000,
                                         'documents_indexed': 0, 'retry_after': 0}
        page = await discord.Guild.search_messages(self.guild, 'Beispiel')
        self.assertIsNone(page.total_results)
        self.assertEqual(page.retry_after, 0)
        self.assertEqual(page.documents_indexed, 0)
        self.assertEqual(page.messages, ())
        self.api.request.assert_awaited_once()
        self.api.request.return_value = {'messages': [], 'total_results': 0, 'doing_deep_historical_index': True}
        page = await discord.Guild.search_messages(self.guild, 'Beispiel')
        self.assertEqual(page.total_results, 0)
        self.assertIsNone(page.retry_after)
        self.assertTrue(page.doing_deep_historical_index)

    async def test_bad_arguments(self) -> None:
        """Ungültige Parameter werden vor einer Anfrage abgewiesen."""
        for kwargs in ({'limit': 26}, {'offset': 9976}, {'content': 'X' * 1025},
                       {'has': 'file'}, {'pinned': 'false'}, {'foo': 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(discord.InvalidArgument):
                await discord.Guild.search_messages(self.guild, **kwargs)
        self.api.request.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
