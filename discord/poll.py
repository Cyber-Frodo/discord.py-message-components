"""Models for poll drafts and polls received from Discord."""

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
    """An answer with an optional emoji; Discord assigns the ID when the poll is sent."""

    text: Optional[str]
    emoji: Optional[PartialEmoji] = None
    id: Optional[int] = None


@dataclass(frozen=True)
class PollAnswerCount:
    """Vote count of an answer and whether the bot voted for it, as reported by Discord."""

    id: int
    count: int
    me_voted: bool


@dataclass(frozen=True)
class PollResults:
    """Interim or final vote counts as reported by Discord."""

    is_finalized: bool
    answer_counts: Tuple[PollAnswerCount, ...]


class Poll:
    """Creates a poll draft with a question, a duration in hours and optional multiselect.

    `question` has 1-300 characters, `duration` is an integer from 1-768.
    Invalid values raise :exc:`ValueError`. Received polls have
    an expiry instead of a duration and optionally results.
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
        """Checks question and duration before building a request; raises ValueError otherwise."""
        if not isinstance(self.question, str) or not 1 <= len(self.question) <= 300:
            raise ValueError('The poll question must have 1 to 300 characters.')
        if type(self.duration) is not int or not 1 <= self.duration <= 768:
            raise ValueError('The poll duration must be a whole number of hours between 1 and 768.')

    @property
    def answers(self) -> Tuple[PollAnswer, ...]:
        """The answers as a tuple, in poll order."""
        return self._answers

    def add_answer(self, *, text: str, emoji: Optional[Union[str, Emoji, PartialEmoji]] = None) -> Poll:
        """Adds an answer text (1-55 characters) and an optional emoji; returns the draft.

        Invalid text, more than ten answers or a draft that was already sent
        raise ValueError; a wrong emoji type raises TypeError.
        """
        if self._message is not None or len(self._answers) >= 10:
            raise ValueError('Answers can only be added to drafts with fewer than ten answers.')
        if not isinstance(text, str) or not 1 <= len(text) <= 55:
            raise ValueError('A poll answer must have 1 to 55 characters.')
        if isinstance(emoji, str):
            emoji = PartialEmoji.from_string(emoji)
        elif emoji is not None and not isinstance(emoji, PartialEmoji):
            from .emoji import Emoji
            if not isinstance(emoji, Emoji):
                raise TypeError('emoji must be str, Emoji or PartialEmoji.')
            emoji = PartialEmoji(name=emoji.name, id=emoji.id, animated=emoji.animated)
        if emoji is not None:
            if emoji.id is None and not emoji.name:
                raise ValueError('A unicode emoji needs a name.')
            emoji = PartialEmoji(name=emoji.name, id=emoji.id, animated=emoji.animated)
        self._answers += (PollAnswer(text, emoji),)
        return self

    def _to_dict(self) -> dict:
        """Serialises a draft without answer IDs; invalid drafts raise ValueError."""
        if self._message is not None or not self._answers:
            raise ValueError('Only drafts with at least one answer can be sent.')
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
        """Reads the API object; omitted results do not overwrite known ones."""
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
        """Returns the message of the poll; raises ValueError for a draft."""
        if self._message is None:
            raise ValueError('The poll must be sent or fetched first.')
        return self._message

    async def fetch_voters(self, answer_id: int, *, limit: int = 25, after: Optional[int] = None) -> list[User]:
        """Fetches one page of voters for an answer, by its Discord answer ID.

        `limit` is 1-100, `after` is the optional ID of the last user of the previous page.
        Invalid values or a draft raise ValueError. Discord errors
        are raised as HTTPException (or a subclass).
        """
        message = self._require_message()
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('limit must be between 1 and 100.')
        if answer_id not in {answer.id for answer in self._answers}:
            raise ValueError('The answer ID does not belong to this poll.')
        state = message._state
        data = await state.http.get_poll_answer_voters(message.channel.id, message.id, answer_id,
                                                       limit=limit, after=after)
        return [state.store_user(user) for user in data['users']]

    async def end(self) -> Message:
        """Ends one of the bot's own polls and returns the updated message.

        A draft raises ValueError. Discord errors (e.g. someone else's poll)
        are raised as HTTPException (or a subclass).
        """
        message = self._require_message()
        state = message._state
        data = await state.http.expire_poll(message.channel.id, message.id)
        return state.create_message(channel=message.channel, data=data)
