"""Offline-Gegenproben für Anhang-Metadaten, Nachrichtenakteure und Audit-Einträge."""

import io
import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
from discord.http import HTTPClient, handle_interaction_message_parameters, handle_message_parameters
from discord.state import ConnectionState


MESSAGE = {
    'id': '100', 'channel_id': '200', 'type': 0, 'edited_timestamp': None, 'flags': 0,
    'pinned': False, 'mention_everyone': False, 'tts': False, 'content': 'Beispiel',
    'author': {'id': '500', 'username': 'Beispiel', 'avatar': None},
}
ATTACHMENT = {'id': '300', 'filename': 'probe.png', 'size': 1, 'description': 'Original'}


class MessageMetadataTests(unittest.IsolatedAsyncioTestCase):
    """Prüft die Nachrichtenmodelle und die echte JSON-/Multipart-Erzeugung."""

    def setUp(self) -> None:
        """Stellt einen minimalen Nachrichtenkontext mit gemocktem Request bereit."""
        api = SimpleNamespace(request=AsyncMock())
        api.edit_message = HTTPClient.edit_message.__get__(api)
        self.state = SimpleNamespace(http=api, store_user=lambda payload: int(payload['id']))
        self.channel = SimpleNamespace(id=200, guild=None, fetch_message=AsyncMock())

    def create_message(self, **fields) -> discord.Message:
        """Erzeugt eine echte Message aus dem Minimal-Payload und den Testfeldern."""
        return discord.Message(state=self.state, channel=self.channel, data=deepcopy({**MESSAGE, **fields}))

    def test_attachment_flags_and_legacy_prefix(self) -> None:
        """Liest das Spoiler-Flag; Dateinamenpräfix gilt nur ohne Flags."""
        plain = discord.Attachment(state=self.state, data=ATTACHMENT)
        old = discord.Attachment(state=self.state, data={**ATTACHMENT, 'filename': 'SPOILER_probe.png'})
        changed = discord.Attachment(state=self.state, data={**ATTACHMENT, 'flags': (1 << 3) | (1 << 6)})
        explicit = discord.Attachment(state=self.state, data={**ATTACHMENT, 'filename': old.filename, 'flags': 0})
        self.assertFalse(plain.is_spoiler())
        self.assertTrue(old.is_spoiler())
        self.assertTrue(changed.is_spoiler())
        self.assertTrue(changed.flags.contains_gore_content)
        self.assertFalse(explicit.is_spoiler())
        self.assertEqual(plain.to_dict(), {'filename': 'probe.png', 'description': 'Original'})

    def test_metadata_parameters(self) -> None:
        """Unterscheidet ausgelassene, gelöschte und gesetzte Felder in beiden HTTP-Helfern."""
        retained = discord.Attachment(state=self.state, data=ATTACHMENT)
        edit = discord.AttachmentEdit(301, description=None, spoiler=False)
        expected = [{'id': '300'}, {'id': '301', 'description': None, 'is_spoiler': False}]
        items = [retained, edit]
        self.assertEqual(handle_message_parameters(attachments=items).payload['attachments'], expected)
        params = handle_interaction_message_parameters(
            type=discord.InteractionCallbackType.update_msg, attachments=items,
        )
        self.assertEqual(params.payload['data']['attachments'], expected)
        self.assertNotIn('attachments', handle_message_parameters().payload)
        self.assertEqual(handle_message_parameters(attachments=None).payload['attachments'], [])

    def test_metadata_and_new_file_in_multipart(self) -> None:
        """Benutzt Snowflake-IDs für Bestand und Upload-Index 0 für die neue Datei."""
        file = discord.File(io.BytesIO(b'x'), filename='neu.txt')
        with handle_message_parameters(attachments=[discord.AttachmentEdit(300, spoiler=True), file]) as params:
            data = json.loads(params.multipart[0]['value'])
            self.assertEqual([item['id'] for item in data['attachments']], ['300', 0])
            self.assertTrue(data['attachments'][0]['is_spoiler'])
            self.assertEqual(params.multipart[1]['name'], 'files[0]')

    def test_validation(self) -> None:
        """Lehnt ungültige Werte und doppelte Bestandsreferenzen vor dem Request ab."""
        for kwargs in ({'id': False}, {'id': 300, 'description': 'x' * 1025}, {'id': 300, 'spoiler': 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(discord.InvalidArgument):
                discord.AttachmentEdit(**kwargs)
        with self.assertRaises(discord.InvalidArgument):
            handle_message_parameters(attachments=[discord.AttachmentEdit(300), discord.AttachmentEdit(300)])

    async def test_edit_attachment_reads_fresh_snapshot(self) -> None:
        """Ein veraltetes Message-Objekt verliert keinen später hinzugekommenen Anhang."""
        original = self.create_message(attachments=[ATTACHMENT])
        sibling = {**ATTACHMENT, 'id': '301', 'filename': 'zweite.png'}
        fresh = self.create_message(attachments=[ATTACHMENT, sibling])
        self.channel.fetch_message.return_value = fresh
        self.state.http.request.return_value = {'attachments': [{**ATTACHMENT, 'flags': 8}, sibling]}
        result = await original.edit_attachment(300, spoiler=True)
        self.channel.fetch_message.assert_awaited_once_with(100)
        route, = self.state.http.request.call_args.args
        self.assertEqual(route.method, 'PATCH')
        self.assertTrue(route.url.endswith('/channels/200/messages/100'))
        self.assertEqual(self.state.http.request.call_args.kwargs['json']['attachments'],
                         [{'id': '300', 'is_spoiler': True}, {'id': '301'}])
        self.assertEqual([item.id for item in result.attachments], [300, 301])
        self.assertTrue(result.attachments[0].is_spoiler())
        with self.assertRaises(discord.InvalidArgument):
            await original.edit_attachment(302, spoiler=True)
        self.state.http.request.assert_awaited_once()

    async def test_keep_existing_replaces_reference(self) -> None:
        """Ein explizites Update kollidiert nicht mit seiner automatisch erhaltenen Referenz."""
        sibling = {**ATTACHMENT, 'id': '301'}
        msg = self.create_message(attachments=[ATTACHMENT, sibling])
        self.state.http.request.return_value = {}
        await msg.edit(keep_existing_attachments=True, attachments=[discord.AttachmentEdit(300, description='Neu')])
        payload = self.state.http.request.call_args.kwargs['json']['attachments']
        self.assertEqual({item['id']: item for item in payload},
                         {'300': {'id': '300', 'description': 'Neu'}, '301': {'id': '301'}})

    def test_message_actor(self) -> None:
        """Der optionale Akteur bleibt vom Autor getrennt und überlebt ausgelassene Update-Felder."""
        actor = {'id': '501', 'username': 'Akteur', 'avatar': None}
        msg = self.create_message(type=discord.MessageType.new_member.value, actor=actor)
        self.assertEqual((msg.author, msg.actor), (500, 501))
        msg._update({'content': 'Unabhängige Änderung'})
        self.assertEqual((msg.author, msg.actor), (500, 501))
        self.assertIsNone(self.create_message().actor)


class AuditMetadataTests(unittest.TestCase):
    """Prüft kategoriale Zuordnung, Optionen und den echten Gateway-Parser."""

    def test_position_and_voice_actions(self) -> None:
        """Vier IDs laufen bis zum öffentlichen Event; Positionsziele dürfen fehlen."""
        state = SimpleNamespace(_users={}, dispatch=Mock())
        channel = SimpleNamespace(id=200)
        guild = SimpleNamespace(_state=state, get_channel={200: channel}.get, get_role={}.get, get_member={}.get)
        state._get_guild = {400: guild}.get
        parse = ConnectionState.parse_guild_audit_log_entry_create.__get__(state)
        for identifier, options in ((16, {'count': '2'}), (33, {'count': '4'}),
                                    (192, {'channel_id': '200', 'status': 'Bereit'}), (193, {'channel_id': '200'})):
            with self.subTest(identifier=identifier):
                parse({'guild_id': '400', 'id': '900', 'action_type': identifier,
                       'user_id': None, 'target_id': None, 'options': options})
                event, event_guild, entry = state.dispatch.call_args.args
                self.assertEqual(event, 'audit_log_entry_create')
                self.assertIs(event_guild, guild)
                self.assertEqual(entry.action.value, identifier)
                self.assertEqual(entry.category.name, 'delete' if identifier == 193 else 'update')
                if identifier in (16, 33):
                    self.assertIsNone(entry.target)
                    self.assertEqual(entry.extra.count, int(options['count']))
                else:
                    self.assertIs(entry.target, channel)
                    self.assertIs(entry.extra.channel, channel)
                    self.assertEqual(entry.extra.status, options.get('status'))
        self.assertIs(discord.AuditLogAction.voice_channel_status_create, discord.AuditLogAction.voice_channel_status_update)
        self.assertIs(discord.AuditLogAction.voice_channel_status_delete, discord.AuditLogAction.voice_channel_status_clear)


if __name__ == '__main__':
    unittest.main()
