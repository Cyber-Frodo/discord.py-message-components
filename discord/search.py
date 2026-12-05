"""Suchfilter und Ergebnisse der serverweiten Discord-Nachrichtensuche."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Optional, Sequence, Tuple, TYPE_CHECKING

from typing_extensions import TypedDict

from .errors import InvalidArgument, InvalidData

if TYPE_CHECKING:
    from .guild import Guild
    from .message import Message

__all__ = ('MessageSearchFilters', 'MessageSearchPage')


class MessageSearchFilters(TypedDict, total=False):
    """Optionale Discord-Filter; die Namen entsprechen den offiziellen Query-Parametern."""

    min_id: int
    max_id: int
    slop: int
    channel_id: Sequence[int]
    author_type: Sequence[str]
    author_id: Sequence[int]
    mentions: Sequence[int]
    mentions_role_id: Sequence[int]
    mention_everyone: bool
    replied_to_user_id: Sequence[int]
    replied_to_message_id: Sequence[int]
    pinned: bool
    has: Sequence[str]
    embed_type: Sequence[str]
    embed_provider: Sequence[str]
    link_hostname: Sequence[str]
    attachment_filename: Sequence[str]
    attachment_extension: Sequence[str]
    sort_by: Literal['timestamp', 'relevance']
    sort_order: Literal['asc', 'desc']
    include_nsfw: bool


_ARRAY_FILTERS = frozenset({
    'channel_id', 'author_type', 'author_id', 'mentions', 'mentions_role_id', 'replied_to_user_id',
    'replied_to_message_id', 'has', 'embed_type', 'embed_provider', 'link_hostname',
    'attachment_filename', 'attachment_extension',
})
_BOOLEAN_FILTERS = frozenset({'mention_everyone', 'pinned', 'include_nsfw'})


def _search_params(
    content: Optional[str], limit: int, offset: int, filters: MessageSearchFilters,
) -> list[tuple[str, str]]:
    """Baut Query-Paare; Typfehler, unbekannte Filter und ungültige Seitengrößen: InvalidArgument."""
    for key, value, low, high in (('limit', limit, 1, 25), ('offset', offset, 0, 9975)):
        if type(value) is not int or not low <= value <= high:
            raise InvalidArgument(f'{key} muss eine Ganzzahl zwischen {low} und {high} sein.')
    params = [('limit', str(limit)), ('offset', str(offset))]
    if content is not None:
        if not isinstance(content, str) or len(content) > 1024:
            raise InvalidArgument('content muss Text mit höchstens 1024 Zeichen sein.')
        params.append(('content', content))
    for key, value in filters.items():
        if key not in MessageSearchFilters.__annotations__:
            raise InvalidArgument(f'Unbekannter Suchfilter: {key}')
        if key in _ARRAY_FILTERS:
            if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
                raise InvalidArgument(f'{key} erwartet eine Sequenz von Filterwerten.')
            params.extend((key, str(item)) for item in value)
        elif key in _BOOLEAN_FILTERS:
            if type(value) is not bool:
                raise InvalidArgument(f'{key} erwartet einen booleschen Wert.')
            params.append((key, str(value).lower()))
        else:
            params.append((key, str(value)))
    return params


@dataclass(frozen=True)
class MessageSearchPage:
    """Suchseite oder vorläufige Indexierungsantwort.

    Bei HTTP 202 gibt es keine Trefferzahl und keine Nachrichten.
    `retry_after` enthält die empfohlene Wartezeit in Sekunden. Bei einer
    fertigen Seite ist `retry_after` dagegen `None`.
    """

    messages: Tuple[Message, ...]
    total_results: Optional[int]
    doing_deep_historical_index: Optional[bool]
    documents_indexed: Optional[int] = None
    retry_after: Optional[float] = None

    @classmethod
    def _from_data(cls, guild: Guild, data: dict[str, Any]) -> MessageSearchPage:
        """Liest die offizielle Erfolgs- oder Indexierungsantwort; unbekannte Antworten: InvalidData."""
        if data.get('code') == 110000 and 'retry_after' in data:
            return cls((), None, None, data.get('documents_indexed'), float(data['retry_after']))
        if 'messages' not in data or 'total_results' not in data:
            raise InvalidData('Discord lieferte keine erkannte Nachrichtensuchantwort.')

        from .channel import PartialMessageable
        from .enums import ChannelType, try_enum

        state = guild._state
        threads = {int(entry['id']): entry for entry in data.get('threads', ())}
        channels = {}
        messages = []
        for entries in data['messages']:
            for entry in entries:
                channel_id = int(entry['channel_id'])
                if channel_id not in channels:
                    channel = guild.get_channel(channel_id)
                    if channel is None:
                        raw = threads.get(channel_id, {})
                        kind = try_enum(ChannelType, raw['type']) if 'type' in raw else None
                        channel = PartialMessageable(state, channel_id, kind, guild_id=guild.id, partial_data=raw)
                    channels[channel_id] = channel
                messages.append(state.create_message(channel=channels[channel_id], data=entry))
        return cls(tuple(messages), data['total_results'], data.get('doing_deep_historical_index'),
                   data.get('documents_indexed'))
