"""Modelle für Umfrageentwürfe und von Discord empfangene Umfragen."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple, TYPE_CHECKING, Union

from . import utils
from .partial_emoji import PartialEmoji

if TYPE_CHECKING:
    from datetime import datetime
    from .emoji import Emoji
    from .message import Message
    from .types.message import PollPayload
    from .user import User

__all__ = ('Poll', 'PollAnswer', 'PollAnswerCount', 'PollResults')


@dataclass(frozen=True)
class PollAnswer:
    """Antwort mit optionalem Emoji; die ID wird erst von Discord vergeben."""

    text: Optional[str]
    emoji: Optional[PartialEmoji] = None
    id: Optional[int] = None


@dataclass(frozen=True)
class PollAnswerCount:
    """Stimmenzahl einer Antwort und eigene Stimmabgabe laut Discord."""

    id: int
    count: int
    me_voted: bool


@dataclass(frozen=True)
class PollResults:
    """Von Discord gemeldeter Zwischenstand oder abgeschlossene Auszählung."""

    is_finalized: bool
    answer_counts: Tuple[PollAnswerCount, ...]


class Poll:
    """Erstellt einen Umfrageentwurf mit Frage, Dauer in Stunden und Mehrfachauswahl.

    `question` hat 1–300 Zeichen, `duration` ist eine Ganzzahl von 1–768.
    Ungültige Werte lösen :exc:`ValueError` aus. Empfangene Umfragen haben
    ein Ablaufdatum statt einer Dauer und optional einen Ergebnisstand.
    """

    __slots__ = ('question', 'duration', 'multiple', 'layout_type', 'expires_at',
                 'results', '_answers', '_message')

    def __init__(self, question: str, *, duration: int = 24, multiple: bool = False):
        self.question = question
        self.duration = duration
        self.multiple = multiple
        self.layout_type = 1
        self.expires_at: Optional[datetime] = None
        self.results: Optional[PollResults] = None
        self._answers = ()
        self._message: Optional[Message] = None
        self._validate()

    def _validate(self) -> None:
        """Prüft Frage und Dauer vor dem Aufbau einer API-Anfrage; sonst ValueError."""
        if not isinstance(self.question, str) or not 1 <= len(self.question) <= 300:
            raise ValueError('Die Umfragefrage muss 1 bis 300 Zeichen haben.')
        if type(self.duration) is not int or not 1 <= self.duration <= 768:
            raise ValueError('Die Umfragedauer muss zwischen 1 und 768 ganzen Stunden liegen.')

    @property
    def answers(self) -> Tuple[PollAnswer, ...]:
        """Antworten als Tupel in der Reihenfolge der Umfrage."""
        return self._answers

    def add_answer(self, *, text: str, emoji: Optional[Union[str, Emoji, PartialEmoji]] = None) -> Poll:
        """Fügt Text (1–55 Zeichen) und optionales Emoji hinzu; gibt den Entwurf zurück.

        Ungültiger Text, mehr als zehn Antworten oder ein bereits gesendeter
        Entwurf lösen ValueError aus, ein falscher Emoji-Typ TypeError.
        """
        if self._message is not None or len(self._answers) >= 10:
            raise ValueError('Nur Umfrageentwürfe mit weniger als zehn Antworten sind erweiterbar.')
        if not isinstance(text, str) or not 1 <= len(text) <= 55:
            raise ValueError('Eine Umfrageantwort muss 1 bis 55 Zeichen haben.')
        if isinstance(emoji, str):
            emoji = PartialEmoji.from_string(emoji)
        elif emoji is not None and not isinstance(emoji, PartialEmoji):
            from .emoji import Emoji
            if not isinstance(emoji, Emoji):
                raise TypeError('emoji muss str, Emoji oder PartialEmoji sein.')
            emoji = PartialEmoji(name=emoji.name, id=emoji.id, animated=emoji.animated)
        if emoji is not None:
            if emoji.id is None and not emoji.name:
                raise ValueError('Ein Unicode-Emoji benötigt einen Namen.')
            emoji = PartialEmoji(name=emoji.name, id=emoji.id, animated=emoji.animated)
        self._answers += (PollAnswer(text, emoji),)
        return self

    def _to_dict(self) -> dict:
        """Serialisiert einen Entwurf ohne Antwort-IDs; ungültige Entwürfe: ValueError."""
        if self._message is not None or not self._answers:
            raise ValueError('Nur Umfrageentwürfe mit mindestens einer Antwort sind sendbar.')
        self._validate()
        answers = []
        for answer in self._answers:
            media = {'text': answer.text}
            if answer.emoji is not None:
                emoji = answer.emoji
                media['emoji'] = {'id': str(emoji.id)} if emoji.id is not None else {'name': emoji.name}
            answers.append({'poll_media': media})
        return {'question': {'text': self.question}, 'answers': answers,
                'duration': self.duration, 'allow_multiselect': self.multiple, 'layout_type': self.layout_type}

    @classmethod
    def _from_data(cls, message: Message, data: PollPayload, *, previous: Optional[Poll] = None) -> Poll:
        """Liest das API-Objekt; ein ausgelassenes Ergebnis überschreibt keinen bekannten Stand."""
        self = cls.__new__(cls)
        self._message = message
        self.question = data['question'].get('text')
        self.duration = None
        self.multiple = data['allow_multiselect']
        self.layout_type = data['layout_type']
        self.expires_at = utils.parse_time(data['expiry'])
        self._answers = tuple(
            PollAnswer(media.get('text'), PartialEmoji.from_dict(media['emoji']) if media.get('emoji') else None,
                       answer['answer_id'])
            for answer in data['answers'] for media in (answer['poll_media'],)
        )
        results = data.get('results')
        self.results = (
            PollResults(results['is_finalized'], tuple(
                PollAnswerCount(count['id'], count['count'], count['me_voted'])
                for count in results['answer_counts']
            ))
            if results is not None else previous.results if previous is not None else None
        )
        return self

    def _require_message(self) -> Message:
        """Liefert die zugehörige Nachricht; bei einem Entwurf ValueError."""
        if self._message is None:
            raise ValueError('Die Umfrage muss zuerst gesendet oder abgerufen werden.')
        return self._message

    async def fetch_voters(self, answer_id: int, *, limit: int = 25, after: Optional[int] = None) -> list[User]:
        """Liest eine Seite der Wähler einer Antwort mit ihrer Discord-ID.

        `limit` beträgt 1–100, `after` ist optional die ID des letzten Users.
        Bei ungültigen Werten oder bei einem Entwurf: ValueError. Discord-Fehler
        werden als HTTPException (oder Unterklasse) weitergegeben.
        """
        message = self._require_message()
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('limit muss zwischen 1 und 100 liegen.')
        if answer_id not in {answer.id for answer in self._answers}:
            raise ValueError('Die Antwort-ID gehört nicht zu dieser Umfrage.')
        state = message._state
        data = await state.http.get_poll_answer_voters(message.channel.id, message.id, answer_id,
                                                       limit=limit, after=after)
        return [state.store_user(user) for user in data['users']]

    async def end(self) -> Message:
        """Beendet eine eigene Umfrage und gibt die aktualisierte Nachricht zurück.

        Bei einem Entwurf: ValueError. Discord-Fehler (z. B. fremde Umfrage)
        werden als HTTPException (oder Unterklasse) weitergegeben.
        """
        message = self._require_message()
        state = message._state
        data = await state.http.expire_poll(message.channel.id, message.id)
        return state.create_message(channel=message.channel, data=data)
