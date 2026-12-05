"""Offline-Gegenproben gegen die dokumentierten Discord-Payloads."""

import io
import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord
from discord.http import HTTPClient, handle_message_parameters
from discord.state import ConnectionState


MESSAGE = {
    'id': '100', 'channel_id': '200', 'edited_timestamp': None, 'flags': 0,
    'type': 0, 'pinned': False, 'mention_everyone': False, 'tts': False, 'content': '',
    'author': {'id': '500', 'username': 'Beispiel'},
}
POLL = {
    'question': {'text': 'A oder B?'},
    'answers': [
        {'answer_id': 7, 'poll_media': {'text': 'A', 'emoji': {'id': None, 'name': '\u2705'}}},
        {'answer_id': 11, 'poll_media': {'text': 'B'}},
    ],
    'expiry': '2026-12-05T13:00:00+00:00',
    'allow_multiselect': True,
    'layout_type': 1,
}
VOTE = {'user_id': '500', 'channel_id': '200', 'message_id': '100', 'answer_id': 11}
SNAPSHOT = {'message': {'type': 0, 'content': 'Original', 'timestamp': '2026-12-05T11:00:00+00:00',
                        'edited_timestamp': None, 'mention_roles': ['300'],
                        'components': [{'type': 10, 'content': 'TextDisplay'}]}}


def create_draft() -> discord.Poll:
    """Erstellt einen gültigen Entwurf mit Unicode- und benutzerdefiniertem Emoji."""
    return (discord.Poll('A oder B?', duration=3, multiple=True)
            .add_answer(text='A', emoji='\u2705').add_answer(text='B', emoji='<:demo:123>'))


class PollTests(unittest.IsolatedAsyncioTestCase):
    """Prüft Serialisierung, Parser und delegierte REST-Anfragen ohne Netzwerk."""

    def setUp(self) -> None:
        """Stellt einen minimalen Nachrichtenkontext mit gemocktem Request bereit."""
        self.api = SimpleNamespace(request=AsyncMock())
        self.api.get_poll_answer_voters = HTTPClient.get_poll_answer_voters.__get__(self.api)
        self.api.expire_poll = HTTPClient.expire_poll.__get__(self.api)
        self.state = SimpleNamespace(http=self.api, store_user=lambda payload: int(payload['id']))
        self.channel = SimpleNamespace(id=200, guild=None)
        self.state.create_message = self.create_message

    def create_message(self, *, channel=None, data=None) -> discord.Message:
        """Erstellt eine echte Message aus dem Test-Payload, ohne HTTP auszuführen."""
        return discord.Message(state=self.state, channel=channel or self.channel,
                               data=deepcopy(data if data is not None else MESSAGE))

    def test_create_json(self) -> None:
        """Sendet ausschließlich Create-Felder im JSON."""
        draft = create_draft()
        payload = handle_message_parameters(poll=draft).payload
        self.assertEqual(payload['poll'], {
            'question': {'text': 'A oder B?'},
            'answers': [{'poll_media': {'text': 'A', 'emoji': {'name': '\u2705'}}},
                        {'poll_media': {'text': 'B', 'emoji': {'id': '123'}}}],
            'duration': 3, 'allow_multiselect': True, 'layout_type': 1,
        })
    def test_multipart(self) -> None:
        """Die Umfrage wird bei Dateiuploads im Feld payload_json eingebettet."""
        file = discord.File(io.BytesIO(b'test'), filename='test.txt')
        with handle_message_parameters(poll=create_draft(), file=file) as params:
            self.assertIsNone(params.payload)
            self.assertEqual(params.multipart[0]['name'], 'payload_json')
            self.assertEqual(json.loads(params.multipart[0]['value'])['poll']['duration'], 3)

    def test_poll_limits(self) -> None:
        """Prüft dokumentierte Höchstwerte, ungültige Dauer und Components V2."""
        draft = discord.Poll('x' * 300, duration=768)
        for _ in range(10):
            draft.add_answer(text='x' * 55)
        self.assertEqual(len(draft._to_dict()['answers']), 10)
        with self.assertRaises(ValueError):
            draft.add_answer(text='Überzählig')
        for question, duration in (('x' * 301, 1), ('Frage', 769), ('Frage', True)):
            with self.subTest(question=question[:10], duration=duration), self.assertRaises(ValueError):
                discord.Poll(question, duration=duration)
        with self.assertRaises(ValueError):
            handle_message_parameters(poll=discord.Poll('Ohne Antworten'))
        with self.assertRaises(ValueError):
            handle_message_parameters(poll=draft, flags=discord.MessageFlags(is_component_v2=True))

    def test_results_missing_vs_empty_and_partial_update(self) -> None:
        """Unterscheidet fehlende Auszählung von null Stimmen und hält den Cache aktuell."""
        msg = self.create_message()
        self.assertIsNone(msg.poll)
        msg._update({'poll': {**POLL, 'expiry': None}})
        self.assertIsNone(msg.poll.expires_at)
        self.assertEqual([answer.id for answer in msg.poll.answers], [7, 11])
        self.assertIsNone(msg.poll.results)
        msg._update({'poll': {**POLL, 'results': {'is_finalized': False, 'answer_counts': []}}})
        self.assertEqual(msg.poll.results.answer_counts, ())
        msg._update({'poll': POLL})
        msg._update({'content': 'Unabhängiges Update'})
        self.assertEqual(msg.poll.results.answer_counts, ())
        with self.assertRaises(ValueError):
            msg.poll._to_dict()

    async def test_voters_and_expiry_routes(self) -> None:
        """Prüft Pfade, Pagination, REST-Modelle und die Rückgabe des Umfrageendes."""
        msg = self.create_message(data={**MESSAGE, 'poll': POLL})
        self.api.request.return_value = {'users': [{'id': '500'}]}
        self.assertEqual(await msg.poll.fetch_voters(11, limit=1, after=499), [500])
        route = self.api.request.call_args.args[0]
        self.assertEqual(route.method, 'GET')
        self.assertTrue(route.url.endswith('/channels/200/polls/100/answers/11'))
        self.assertEqual(self.api.request.call_args.kwargs['params'], {'limit': 1, 'after': 499})
        with self.assertRaises(ValueError):
            await msg.poll.fetch_voters(1)
        with self.assertRaises(ValueError):
            await create_draft().end()
        self.api.request.return_value = {**MESSAGE, 'poll': {
            **POLL, 'results': {'is_finalized': True, 'answer_counts': [{'id': 11, 'count': 1, 'me_voted': False}]}
        }}
        ended = await msg.poll.end()
        route = self.api.request.call_args.args[0]
        self.assertEqual(route.method, 'POST')
        self.assertTrue(route.url.endswith('/channels/200/polls/100/expire'))
        self.assertEqual(ended.poll.results.answer_counts, (discord.PollAnswerCount(11, 1, False),))
        self.assertIsNone(msg.poll.results)

    def test_vote_gateway_dispatch(self) -> None:
        """Beide Parser verarbeiten Server- und DM-Payloads ohne Nachrichten-Cache."""
        state = SimpleNamespace(dispatch=Mock())
        for suffix in ('add', 'remove'):
            parser = getattr(ConnectionState, f'parse_message_poll_vote_{suffix}')
            for guild_id in (None, 300):
                with self.subTest(event=suffix, guild_id=guild_id):
                    data = {**VOTE, 'guild_id': str(guild_id)} if guild_id is not None else VOTE
                    parser(state, data)
                    name, payload = state.dispatch.call_args.args
                    self.assertEqual(name, f'raw_poll_vote_{suffix}')
                    self.assertIsInstance(payload, discord.RawPollVoteActionEvent)
                    self.assertEqual((payload.user_id, payload.channel_id, payload.message_id,
                                      payload.answer_id, payload.guild_id), (500, 200, 100, 11, guild_id))

    def test_intent_bits(self) -> None:
        """Prüft die unabhängigen Bits und den gemeinsamen Alias."""
        self.assertEqual(discord.Intents(guild_polls=True).value, 1 << 24)
        self.assertEqual(discord.Intents(dm_polls=True).value, 1 << 25)
        self.assertEqual(discord.Intents(polls=True).value, (1 << 24) | (1 << 25))
        self.assertTrue(discord.Intents.default().polls)

    def test_forward_reference_and_snapshot(self) -> None:
        """Prüft Alt-Referenzen, Wire-Typ, minimale Snapshots und unveränderte Rohdaten."""
        source = self.create_message()
        forward = source.to_reference(type=discord.MessageReferenceType.forward)
        self.assertEqual(source.to_reference(fail_if_not_exists=False).to_dict(),
                         {'message_id': 100, 'channel_id': 200, 'fail_if_not_exists': False})
        self.assertEqual(forward.to_dict(), {'message_id': 100, 'channel_id': 200, 'type': 1})
        self.assertEqual(source.message_snapshots, ())
        payload = {**MESSAGE, 'message_reference': {'type': 1, 'message_id': '999', 'channel_id': '200'},
                   'message_snapshots': [SNAPSHOT]}
        received = discord.Message(state=self.state, channel=self.channel, data=payload)
        self.assertEqual(payload['message_reference']['channel_id'], '200')
        self.assertEqual(received.reference.type, discord.MessageReferenceType.forward)
        self.assertIsNone(received.reference.resolved)
        snapshot, = received.message_snapshots
        self.assertEqual(snapshot.content, 'Original')
        self.assertEqual(snapshot.role_ids, (300,))
        self.assertIsInstance(snapshot.components[0], discord.TextDisplay)
        self.assertFalse(hasattr(snapshot, 'author'))


if __name__ == '__main__':
    unittest.main()
