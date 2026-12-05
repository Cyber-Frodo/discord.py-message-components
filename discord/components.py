# -*- coding: utf-8 -*-

"""
The MIT License (MIT)

Copyright (c) 2021-present mccoderpy

Permission is hereby granted, free of charge, to any person obtaining a
copy of this software and associated documentation files (the "Software"),
to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
"""
from __future__ import annotations

from . import utils, abc
from .enums import try_enum, ComponentType, ButtonStyle, TextInputStyle, ChannelType, SelectDefaultValueType
from .emoji import Emoji
from .partial_emoji import PartialEmoji
from .errors import InvalidArgument, URLAndCustomIDNotAlowed

from typing import (
    Any,
    Callable,
    Dict,
    Generic,
    Iterator,
    List,
    Optional,
    overload,
    Tuple,
    Type,
    TypeVar,
    TYPE_CHECKING,
    Union, Container,
)

from typing_extensions import Literal, Self, TypeAlias

if TYPE_CHECKING:
    from typing_extensions import ParamSpec
    from .types.message import (
        MessageComponent as Component,
        ActionRow as ActionRowPayload,
        Button as ButtonPayload,
        SelectMenu as SelectMenuPayload,
        SelectOption as SelectOptionPayload,
        SelectDefaultValue as SelectDefaultValuePayload,
        TextInput as TextInputPayload,
        Modal as ModalPayload,
        Section as SectionPayload,
        TextDisplay as TextDisplayPayload,
        Thumbnail as ThumbnailPayload,
        MediaGallery as MediaGalleryPayload,
        MediaGalleryItem as MediaGalleryItemPayload,
        File as FilePayload,
        Separator as SeparatorPayload,
        ContainerV2 as ContainerPayload,
        UnfurledMediaItemStructur as UnfurledMediaItemStructurPayload
    )
    from .role import Role
    from .user import User
    from .member import Member
    from .abc import GuildChannel, Messageable
    from .interactions import ComponentInteraction
    
    P = ParamSpec('P')
    Select: TypeAlias = Union['SelectMenu', 'UserSelect', 'RoleSelect', 'MentionableSelect', 'ChannelSelect']


__all__ = (
    'ActionRow',
    'Button',
    'SelectMenu',
    'SelectOption',
    'SelectDefaultValue',
    'TextInput',
    'UserSelect',
    'RoleSelect',
    'MentionableSelect',
    'ChannelSelect',
    'Modal',
    'Section',
    'TextDisplay',
    'Thumbnail',
    'UnfurledMediaItemStructur',
    'MediaGallery',
    'FileV2',
    'Separator',
    'Seperator',
    'ContainerV2',
    'Label',
    'FileUpload',
    'GroupOption',
    'RadioGroup',
    'CheckboxGroup',
    'Checkbox',
)

T = TypeVar('T')

class BaseComponentV2:
    """
    The base class for all V2-Components.
    """
    def __init__(self, id: int = None) -> None:
        self.id = int(id) if id is not None else None

    def __iter__(self):
        yield self

    @property
    def type(self) -> ComponentType:
        """:class:`~discord.ComponentType`: The type this component is of"""
        raise NotImplementedError()

    @property
    def id(self) -> int:
        """
        :class:`int`:

        A developer defined ID for this componentV2. **This must be unique per** :class:`~discord.BaseComponentV2`
        Max. 32-bit -> 10 digits long.
        """
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        self._id = int(value) if value is not None else None

    def to_dict(self)-> Dict[str, Any]:
        raise NotImplementedError

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> BaseComponentV2:
        raise NotImplementedError


class BaseComponent:
    """
    The base class for all components.
    """
    _custom_id: Union[str, int]
    _disabled: bool

    def __init__(
            self,
            custom_id: Union[str, int] = None,
            disabled: bool = False
    ) -> None:
        self.custom_id = int(custom_id) if custom_id and str(custom_id).isdigit() else custom_id
        self.disabled = disabled

    @property
    def type(self) -> ComponentType:
        """:class:`~discord.ComponentType`: The type this component is of"""
        raise NotImplementedError()

    @property
    def custom_id(self) -> Union[str, int]:
        """
        Union[:class:`str`, :class:`int`] (depending on whether it is completely numeric or not):

        A developer defined ID for this component. **This must be unique per** :class:`~discord.Message`/:class:`~discord.Modal`
        Max. 100 characters long.

        .. note::
            The custom ID is a good place to store any additional data.
            For example if you want to make a check in the callback whether the author is a specific user just store the user-id in the custom_id like

            .. code-block:: python3

                # The custom_id
                custom_id=f'some-prefix:{ctx.author.id}'

                # Now you can extract this information again in the callback by splitting it at the separator.
                _, author_id = custom_id.split(':')  # Note that the author_id is still a string here, not an integer!

            Of course, you can store any and as much data in it as you want. (As long as it does not exceed the max. length)
        """
        return self._custom_id

    @custom_id.setter
    def custom_id(self, value: Union[str, int]):
        length = len(str(value))
        # Was `1 > length > 100` -- a chained comparison that is never true,
        # so the check never fired (fixed 2026-12-05).
        if not 1 <= length <= 100:
            raise ValueError('The custom_id must be between 1 and 100 in length; got %s' % length)
        self._custom_id = value

    @property
    def disabled(self) -> bool:
        """:class:`bool`: Whether this component can be used or not. If :obj:`True` it is greyed out in the client."""
        return self._disabled

    @disabled.setter
    def disabled(self, value: bool):
        self._disabled = bool(value)

    def to_dict(self) -> Dict[str, Any]:
        raise NotImplementedError()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> BaseComponent:
        raise NotImplementedError()


class Button(BaseComponent):
    __slots__ = ('_label', '_custom_id', '_style', '_url', '_disabled', '_sku_id')

    def __init__(
            self,
            label: Optional[str] = None,
            custom_id: Optional[Union[str, int]] = None,
            style: Union[ButtonStyle, int] = ButtonStyle.grey,
            emoji: Union[PartialEmoji, Emoji, str] = None,
            url: Optional[str] = None,
            sku_id: Optional[int] = None,
            disabled: bool = False
    ) -> None:
        """
        Represents a :ddocs:`Discord-Button <interactions/message-components#button-object>`_ component.

        Parameters
        ----------
        label: Optional[:class:`str`]:
            Text that appears on the button, max 80 characters
        custom_id: Optional[Union[:class:`str`, :class:`int`]
            See :attr:`BaseComponent.custom_id`
        style: Optional[Union[:class:`ButtonStyle`, :class:`int`]]
            The :class:`~discord.ButtonStyle` the button should have, defaults to :attr:`~discord.ButtonStyle.grey`
        emoji: Optional[Union[:class:`~discord.PartialEmoji`, :class:`~discord.Emoji`, :class:`str`]]:
            An emoji that will be displayed on the left side of the button.
        url: Optional[:class:`str`]
            An URL for the button if it is of type :attr:`ButtonStyle.url`
        sku_id: Optional[:class:`int`]
            The purchasable SKU's identifier when using :attr:`ButtonStyle.Premium`. Note that a premium
            button can **only** have this attribute as well as :attr:`Button.disabled` set and can **not** have a
            custom_id, label, url or emoji.
        """
        super().__init__(custom_id=custom_id, disabled=disabled)
        self.style: ButtonStyle = try_enum(ButtonStyle, style)
        if self.style.Premium and not sku_id:
            raise InvalidArgument('An sku_id must be specified for premium buttons')
        elif sku_id and not self.style.Premium:
            raise InvalidArgument('sku_id can only be used with discord.ButtonStyle.premium')
        elif sku_id and any((label, custom_id, emoji, url,)):
            raise InvalidArgument('A premium button can only have parameters sku_id and (optionally) disabled')

        if not emoji and not label and not self.style.Premium:
            raise InvalidArgument('Non-premium buttons must have at least one of label or emoji set')
        elif self.style.url and not url:
            raise InvalidArgument('An url is required for url buttons')
        elif url and not self.style.url:
            self.style = ButtonStyle.url

        if url and custom_id:
            raise URLAndCustomIDNotAlowed(self.custom_id)
        elif not url and custom_id is None and not sku_id:
            raise InvalidArgument('A custom_id must be specified for non-url and non-premium buttons')

        self.url: Optional[str] = url
        self.label: str = label
        self.emoji = emoji
        self.sku_id = sku_id

    def __repr__(self) -> str:
        return f"<Button {', '.join(['%s=%s' % (k, str(v)) for k, v in self.__dict__.items()])}>"

    def __len__(self):
        if self.label:
            return len(self.label)
        return len(self.emoji)

    @property
    def type(self) -> ComponentType:
        return ComponentType.Button

    @property
    def style(self) -> ButtonStyle:
        """Optional[Union[:class:`~discord.ButtonStyle`, :class:`int`]]: The :class:`~discord.ButtonStyle` the button should have, defaults to :attr:`~discord.ButtonStyle.grey`"""
        return self._style

    @style.setter
    def style(self, value: Union[int, ButtonStyle]):
        if isinstance(value, int):
            value = ButtonStyle(value)
        self._style = value

    @property
    def label(self) -> Optional[str]:
        """Optional[:class:`str`]: Text that appears on the button, max 80 characters"""
        return self._label

    @label.setter
    def label(self, value: Optional[str]):
        if value and len(value) > 80:
            raise InvalidArgument('The max. length of Button labels is 80, got %s' % value)
        self._label = value

    @property
    def emoji(self) -> Optional[PartialEmoji]:
        """
        Optional[Union[:class:`~discord.PartialEmoji`, :class:`~discord.Emoji`, :class:`str`]]: An emoji that will be displayed on the left side of the button.
        """
        return getattr(self, '_emoji', None)

    @emoji.setter
    def emoji(self, value: Optional[Union[PartialEmoji, Emoji, str]]):
        if isinstance(value, Emoji):
            self._emoji = PartialEmoji(name=value.name, animated=value.animated, id=value.id)
        elif isinstance(value, PartialEmoji):
            self._emoji = value
        elif isinstance(value, str):
            if value[0] == '<':
                self._emoji = PartialEmoji.from_string(value)
            else:
                self._emoji = PartialEmoji(name=value)

    @property
    def url(self) -> Optional[str]:
        """
        Optional[:class:`str`]: An URL for the button if it is of type :attr:`ButtonStyle.url`
        """
        return getattr(self, '_url', None)

    @url.setter
    def url(self, value: Optional[str]):
        if value and not value.startswith(('http://', 'https://', 'discord://')):
            raise ValueError(f'"{value}" is not a valid protocol. Only http(s) or discord protocol is supported')
        self._url = value

    @property
    def sku_id(self) -> Optional[int]:
        """
        Optional[:class:`int`]: The purchasable SKU's identifier when :attr:`~Button.style` is set to :attr:`ButtonStyle.Premium`
        """
        return self._sku_id

    @sku_id.setter
    def sku_id(self, value: Optional[int]):
        self._sku_id = value

    @utils.deprecated('label setter')
    def set_label(self, label: str):
        """
        Sets the Label of the :class:`Button`

        label: :class:`str`
            The label to replace th old one with.

        Returns
        -------
        :class:`~discord.Button`
            The updated instance
        """
        self.label = label
        return self

    @utils.deprecated('url setter')
    def set_url(self, url: Optional[str]) -> Button:
        """
        Sets the url of the :class:`Button`

        url: Optional[:class:`str`]
            The url to replace the old one with

        Returns
        -------
        :class:`~discord.Button`
            The updated instance
        """
        self.url = url
        return self

    def update(self, **kwargs):
        self.__dict__.update((k, v) for k, v in kwargs.items() if k in self.__dict__.keys())
        return self

    @utils.deprecated('custom_id setter')
    def set_custom_id(self: Self, custom_id: Union[str, int]) -> Self:
        """
        Sets the custom_id of the :class:`Button`

        custom_id: Union[:class:`str`, :class:`int`]
            The custom_id to replace the old one with

        Returns
        --------
        :class:`~discord.Button`
            The updated instance
        """
        if self.url:
            raise URLAndCustomIDNotAlowed(custom_id)
        if len(custom_id) > 100:
            raise InvalidArgument(
                'The maximum length of Button-custom_id\'s are 100; your one is %s long. (%s Characters to long)' % (len(custom_id), len(custom_id) - 100))
        if isinstance(custom_id, str) and custom_id.isdigit():
            self.custom_id = int(custom_id)
        else:
            self.custom_id = custom_id
        return self

    def disable_if(self: Self, check: Union[bool, Callable[[P, ...], bool]], *args: P.args, **kwargs: P.kwargs) -> Self:
        """
        Disables the :class:`~discord.Button` if the passed ``check`` returns :obj:`True` and return itself.

        Parameters
        ----------
        check: Union[:class:`bool`, Callable[[Any, ...], :class:`bool` ]]
            Could be an :class:`bool` or usually any :obj:`~typing.Callable` that returns a :class:`bool`
        *args: Any
            Positional arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`
        **kwargs: Any
            Keyword-only arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`

        Returns
        -------
        :class:`~discord.Button`
            The updated instance
         """
        if callable(check):
            check = check(*args, **kwargs)

        if not isinstance(check, bool):
            raise AttributeError(
                'The check must bee a bool or any callable that returns one. Not {0.__class__.__name__}'.format(check)
            )

        if check is True:
            self.disabled = True
        return self

    def set_style_if(self: Self, check: Union[bool, Callable[P, bool]], style: ButtonStyle, *args: P.args, **kwargs: P.kwargs) -> Self:
        """
        Sets the style of the :class:`~discord.Button` to the specified one if the specified ``check`` returns :obj:`True`.

        Parameters
        ----------
        check: Union[:class:`bool`, Callable[[Any, ...], :class:`bool`]]
            Could be an :class:`bool` or usually any :obj:`~typing.Callable` that returns a :class:`bool`
        style: discord.ButtonStyle
            The style the :class:`Button` should have when the ``check`` returns True
        *args: Any
            Positional arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`
        **kwargs: Any
            Keyword-only arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`

        Returns
        -------
        :class:`~discord.Button`
            The updated instance
        """
        if callable(check):
            check = check(*args, **kwargs)

        if not isinstance(check, bool):
            raise AttributeError(
                'The check must bee a bool or any callable that returns one. Not {0.__class__.__name__}'.format(check)
            )

        if check is True:
            self.style = style
        return self

    def to_dict(self) -> ButtonPayload:
        base = {
            'type': 2,
            'style': int(self.style),
            'disabled': self.disabled
        }
        if self.label:
            base['label'] = self.label
        if self.custom_id is not None:
            base['custom_id'] = str(self.custom_id)
        elif self.url:
            base['url'] = self.url
        if self.emoji:
            base['emoji'] = self.emoji.to_dict()
        if self.sku_id:
            base['sku_id'] = str(self.sku_id)
        return base
    
    @classmethod
    def from_dict(cls, data: ButtonPayload) -> Button:
        emoji = data.pop('emoji', None)
        if emoji and isinstance(emoji, dict):
            emoji = PartialEmoji.from_dict(emoji)
        return cls(
            emoji=emoji,
            label=data.get('label'),
            custom_id=data.get('custom_id'),
            style=data['style'],
            url=data.get('url'),
            disabled=data.get('disabled', False),
            sku_id=data.get('sku_id'),
        )


class SelectOption:
    """
    A class that represents an option for a :class:`SelectMenu`

    Attributes
    ----------
    label: :class:`str`
        the user-facing name of the option, max 25 characters
    value: :class:`str`
        the dev-define value of the option, max 100 characters
    description: Optional[:class:`str`] = None
        an additional description of the option, max 50 characters
    emoji: Union[:class:`PartialEmoji`, :class:`Emoji`, :class:`str`] = None
        an Emoji that will be shown on the left side of the option.
    default: Optional[:class:`bool`] = False
        will render this option as selected by default

    Raises
    ------
    :exc:`ValueError`
        One of ``label``, ``value`` or ``description`` is too long.
    """
    def __init__(
            self,
            label: str,
            value: str,
            description: Optional[str] = None,
            emoji: Union[PartialEmoji, Emoji, str] = None,
            default: bool = False
    ) -> None:
        if len(label) > 100:
            raise ValueError('The maximum length of the label is 100 characters.')
        self.label: str = label
        if len(value) > 100:
            raise ValueError('The maximum length of the value is 100 characters.')
        self.value: str = value
        if description and len(description) > 100:
            raise ValueError('The maximum length of the description is 100 characters.')
        self.description: Optional[str] = description
        if isinstance(emoji, PartialEmoji):
            self.emoji = emoji
        elif isinstance(emoji, Emoji):
            self.emoji: Optional[PartialEmoji] = PartialEmoji(name=emoji.name, animated=emoji.animated, id=emoji.id)
        elif isinstance(emoji, str):
            if emoji[0] == '<':
                self.emoji: Optional[PartialEmoji] = PartialEmoji.from_string(emoji)
            else:
                self.emoji: Optional[PartialEmoji] = PartialEmoji(name=emoji)
        else:
            self.emoji = None
        self.default: bool = default

    def __repr__(self):
        return f"<SelectOption {', '.join(['%s=%s' % (k, v) for (k, v) in self.__dict__.items()])}>"

    def set_default(self, value: bool):
        self.default = value
        return self

    def to_dict(self) -> SelectOptionPayload:
        base = {
            'label': str(self.label),
            'value': str(self.value),
            'default': bool(self.default)
        }
        if self.description:
            base['description'] = str(self.description)
        if self.emoji:
            base['emoji'] = self.emoji.to_dict()
        return base

    @classmethod
    def from_dict(cls, data: SelectOptionPayload) -> SelectOption:
        emoji = data.pop('emoji', None)
        if emoji:
            emoji = PartialEmoji.from_dict(emoji)
        return cls(
            label=data['label'],
            value=data['value'],
            description=data.get('description'),
            emoji=emoji,
            default=data.get('default', False)
        )


class BaseSelect(BaseComponent):
    __slots__ = ('_custom_id', '_placeholder', '_min_values', '_max_values', '_disabled', '_values', '_interaction')
    _interaction: Optional[ComponentInteraction]

    def __init__(
            self,
            custom_id: Union[str, int],
            placeholder: Optional[str] = None,
            min_values: int = 1,
            max_values: int = 1,
            disabled: bool = False,
            required: Optional[bool] = None,
    ) -> None:
        super().__init__(custom_id=custom_id, disabled=disabled)
        # Only meaningful in a Modal (inside a Label); None = Discord's default (True).
        self.required: Optional[bool] = required
        self.placeholder: Optional[str] = placeholder
        self.min_values: int = min_values
        self.max_values: int = max_values

    @property
    def placeholder(self) -> Optional[str]:
        """Optional[:class:`str`]: Custom placeholder text if nothing is selected, max. 100 characters."""
        return self._placeholder

    @placeholder.setter
    def placeholder(self, value: str):
        if value and len(value) > 150:
            raise AttributeError(
                'The maximum length of a the placeholder is 100 characters; your one is %d long (%d to long).' %
                (len(value), len(value) - 100)
            )
        self._placeholder = value

    @property
    def min_values(self) -> int:
        """:class:`int`: The minimum number of items that must be chosen; default 1, min. 0, max. 25."""
        return self._min_values

    @min_values.setter
    def min_values(self, value: int):
        if 25 < value < 0:
            raise ValueError('The minimum number of elements to be selected must be between 1 and 25.')
        self._min_values = value

    @property
    def max_values(self) -> int:
        """:class:`int`: The maximum number of items that can be chosen; default 1, max. 25."""
        return self._max_values

    @max_values.setter
    def max_values(self, value: int):
        if 25 < value <= 0:
            raise ValueError('The maximum number of elements to be selected must be between 0 and 25.')
        self._max_values = value

    @utils.cached_property
    def values(self) -> Optional[List[Any]]:
        """Resolved objects of the chosen values (members/users, roles, channels).

        ``None`` unless the select came with an interaction. Values Discord did
        not resolve are left out.
        """
        if not hasattr(self, '_values'):
            return None
        interaction = self._interaction
        resolved = interaction.data.resolved
        guild = interaction.guild

        # Fixed 2026-12-05: this used `if self.type.UserSelect:` etc. -- attribute
        # access on an enum *value*, which is never the comparison it looks like.
        # No branch matched, `getter` stayed None and every user/role/
        # mentionable/channel select raised TypeError on `.values`.
        def user(v):
            member = guild.get_member(v) if guild else None
            return member or (resolved.members.get(v) if resolved else None) or (resolved.users.get(v) if resolved else None)

        def role(v):
            return (resolved.roles.get(v) if resolved else None) or (guild.get_role(v) if guild else None)

        def channel(v):
            found = guild.get_channel(v) if guild else None
            return found or (resolved.channels.get(v) if resolved else None) or interaction._state.get_channel(v)

        kind = self.type
        if kind == ComponentType.UserSelect:
            getters = (user,)
        elif kind == ComponentType.RoleSelect:
            getters = (role,)
        elif kind == ComponentType.MentionableSelect:
            getters = (role, user)
        elif kind == ComponentType.ChannelSelect:
            getters = (channel,)
        else:
            return list(self._values)

        values = []
        for _id in self._values:
            for getter in getters:
                obj = getter(int(_id))
                if obj is not None:
                    values.append(obj)
                    break
        return values

    def update(self: Self, **kwargs) -> Self:
        self.__dict__.update((k, v) for k, v in kwargs.items() if k in self.__dict__.keys())
        return self

    @utils.deprecated('custom_id setter')
    def set_custom_id(self: Self, custom_id: Union[str, int]) -> Self:
        """
        Set the custom_id of the Select

        Parameters
        ----------
        custom_id: Union[:class:`str`, :class:`int`]
            The custom_id to replace the old one with

        Returns
        -------
        Union[:class:`.SelectMenu`, :class:`.UserSelect`, :class:`.RoleSelect`, :class:`.MentionableSelect`, :class:`.ChannelSelect`]
            The instance with the updated custom_id
        """
        self.custom_id = custom_id
        return self

    def disable_if(self: Self, check: Union[bool, Callable[[P, ...], bool]], *args: P.args, **kwargs: P.kwargs) -> Self:
        """
        Disables the Select if the passed ``check`` returns :obj:`True` and returns itself.


        Parameters
        ----------
        check: Union[:class:`bool`, Callable[[Any, ...], :class:`bool` ]]
            Could be an :class:`bool` or usually any :obj:`~typing.Callable` that returns a :class:`bool`
        *args: Any
            Positional arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`
        **kwargs: Any
            Keyword-only arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`

        Returns
        -------
        Union[:class:`SelectMenu`, :class:`UserSelect`, :class:`RoleSelect`, :class:`MentionableSelect`, :class:`ChannelSelect`]
            The updated instance
        """
        if callable(check):
            check = check(*args, **kwargs)

        if not isinstance(check, bool):
            raise AttributeError(
                'The check must bee a bool or any callable that returns one. Not {0.__class__.__name__}'.format(check)
            )

        if check is True:
            self.disabled = True
        return self

    def to_dict(self) -> SelectMenuPayload:
        base = {
            'type': self.type.value,
            'custom_id': str(self.custom_id),
            'min_values': self.min_values,
            'max_values': self.max_values,
            'placeholder': self.placeholder,
        }
        # `disabled` is an error inside a Modal, `required` only exists there.
        # Send each only when set, so the same object works in both places.
        if self.disabled:
            base['disabled'] = True
        if self.required is not None:
            base['required'] = self.required
        return base

    @classmethod
    def from_dict(cls: Type[T], data: SelectMenuPayload) -> T:
        return cls(
            custom_id=data['custom_id'],
            placeholder=data.get('placeholder'),
            min_values=data.get('min_values', 1),
            max_values=data.get('max_values', 1),
            disabled=data.get('disabled', False)
        )


class SelectMenu(BaseSelect):
    __slots__ = ('_custom_id', '_options', '_placeholder', '_min_values', '_max_values', '_disabled', '_values', '_interaction')

    def __init__(
            self,
            custom_id: Union[str, int],
            options: List[SelectOption],
            placeholder: Optional[str] = None,
            min_values: int = 1,
            max_values: int = 1,
            disabled: bool = False,
            required: Optional[bool] = None
    ) -> None:
        """
        Represents a `Select-Menu <https://discord.com/developers/docs/interactions/message-components#select-menus>`_

        Parameters
        ----------
        custom_id: Union[:class:`str`, :class:`int`]
            A developer-defined identifier for the :class:`SelectMenu`, max. 100 characters
        options: List[:class:`SelectOption`]
            A :class:`list` of options to choose from, max. 25
        placeholder: Optional[:class:`str`]
            Custom placeholder text if nothing is selected, max. 100 characters
        min_values: Optional[:class:`int`]
            The minimum number of items that must be chosen; default 1, min. 0, max. 25
        max_values: Optional[:class:`int`]
            The maximum number of items that can be chosen; default 1, max. 25
        disabled: Optional[:class:`bool`]
            Disables the SelectMenu, default :obj:`False`
        """
        super().__init__(
            custom_id=custom_id,
            placeholder=placeholder,
            min_values=min_values,
            max_values=max_values,
            disabled=disabled,
            required=required
        )
        self.options = options

    def __repr__(self):
        return f"<SelectMenu {', '.join(['%s=%s' % (k, v) for k, v in self.__dict__.items()])}>"

    @property
    def type(self) -> ComponentType:
        return ComponentType.StringSelect

    @property
    def options(self) -> List[SelectOption]:
        """
        List[:class:`.SelectOption`]: A :class:`list` of options to choose from, max. 25.

        .. note::
            This must include at least the amount of :attr:`~SelectMenu.min_values`/:attr:`~SelectMenu.max_values`
        """
        return getattr(self, '_options', [])

    @options.setter
    def options(self, options: List[SelectOption]):
        if self.min_values > len(options) > min(self.max_values, 25):
            raise InvalidArgument('At least %d options must be provided and max. amount of options is 25', self.min_values)
        for index, o in enumerate(options):
            if not isinstance(o, SelectOption):
                raise InvalidArgument('At SelectMenu.options[%d]: options must be a list of discord.SelectOption, got %s' % (index, o.__class__.__name__))
        self._options = list(options)

    @utils.cached_property
    def all_option_values(self) -> Iterator[Union[int, str]]:
        """
        All values of the :attr:`options` of the SelectMenu.

        .. warning::
            If the :attr:`~discord.SelectOption.value` is a number it is returned as an :class:`int`, otherwise as :class:`str`!

        .. note::
            This is equal to

            .. code-block:: python3

                for option in self.options:
                    if option.value.isdigit():
                        yield int(option.value)
                    else:
                        yield option.value

        """
        for option in self.options:
            if option.value.isdigit():
                yield int(option.value)
            else:
                yield option.value

    @utils.cached_property
    def values(self) -> List[Union[int, str]]:
        """
        The values of the :attr:`options` that were selected

        .. note::
            This only exists if the :class:`SelectMenu` is passed as an argument in an interaction.

        .. warning::
            If the :attr:`~discord.SelectOption.value` is a number it is returned as an :class:`int`, otherwise as :class:`str`!

        Raises
        ------
        TypeError
            The SelectMenu was not passed as an argument for an interaction-callback

        Returns
        --------
        List[Union[:class:`int`, :class:`str`]]
            A list containing the values of the selected options
        """
        values = []
        try:
            _values = self._values
        except AttributeError:
            raise TypeError('You only can use this when the SelectMenu was passed as an argument in an interaction-callback')
        for value in _values:
            if value.isdigit():
                values.append(int(value))
            else:
                values.append(value)
        return values

    @utils.cached_property
    def not_selected(self) -> List[Union[int, str]]:
        """
        The options that were **not** selected

        .. note::
            This only exists if the :class:`SelectMenu` is passed as a parameter in an interaction.

        .. warning::
            If the :attr:`~discord.SelectOption.value` is a number it is returned as an :class:`int`, otherwise as :class:`str`!

        Raises
        ------
        TypeError
            The SelectMenu was not passed as an argument for an interaction-callback

        Returns
        --------
        List[Union[:class:`int`, :class:`str`]]
            A list containing the values of all **not** selected options
        """
        values = self.values
        return [value for value in self.all_option_values if value not in values]

    def to_dict(self) -> Dict[str, Any]:
        base = super().to_dict()
        base['options'] = [o.to_dict() for o in self.options]
        return base

    @classmethod
    def from_dict(cls, data:SelectMenuPayload) -> SelectMenu:
        return cls(
            custom_id=data['custom_id'],
            # A submitted select (modal) carries no options -- only 'values'.
            options=[SelectOption.from_dict(o) for o in data.pop('options', [])],
            min_values=data.pop('min_values', 1),
            max_values=data.pop('max_values', 1),
            disabled=data.pop('disabled', False),
            required=data.get('required'),
            placeholder=data.get('placeholder'),
        )


class Modal:
    """
    Represents a `Modal <https://discord.com/developers/docs/interactions/receiving-and-responding#interaction-response-object-modal>`_

    Parameters
    ----------
    custom_id: :class:`str`
        A developer-defined identifier for the component, max 100 characters
    title: :class:`str`
        The title of the popup modal, max 45 characters
    components: List[Union[:class:`Label`, :class:`TextDisplay`, :class:`ActionRow`, List[:class:`TextInput`], :class:`TextInput`]]
        Between 1 and 5 (inclusive) top-level components.

        - **Current layout (since 2025-08-25):** :class:`Label` (wrapping one input) and
          :class:`TextDisplay` (plain text).
        - **Legacy layout:** a :class:`TextInput` or a list of them is wrapped into an
          :class:`ActionRow`, as before. Discord still accepts it but calls it deprecated.

    .. versionchanged:: 2.0
        Accepts :class:`Label` and :class:`TextDisplay`.
    """
    def __init__(
            self,
            title: str,
            custom_id: str,
            components: List[Union['Label', 'TextDisplay', ActionRow, List[TextInput], TextInput]]
    ) -> None:
        self.title: str = title
        self.custom_id: str = custom_id
        _components = []
        for c in components:
            if isinstance(c, list):
                c = ActionRow(*c)
            elif isinstance(c, TextInput):
                c = ActionRow(c)
            _components.append(c)
        self.components: List[Union['Label', 'TextDisplay', ActionRow]] = _components

    def to_dict(self) -> ModalPayload:
        components = []
        for c in self.components:
            data = c.to_dict()
            # ActionRow.to_dict() returns a list (one row), the others a dict.
            if isinstance(data, list):
                components.extend(data)
            else:
                components.append(data)
        return {
            'custom_id': self.custom_id,
            'title': self.title,
            'components': components
        }

    @classmethod
    def from_dict(cls, data: ModalPayload) -> Modal:
        return cls(
            custom_id=data['custom_id'],
            title=data['title'],
            components=[
                _component_factory(a) for a in data['components']
            ]
        )


class TextInput(BaseComponent):
    def __init__(
            self,
            label: Optional[str] = None,
            custom_id: str = None,
            style: Union[TextInputStyle, Literal[1, 2]] = 1,
            min_length: Optional[int] = None,
            max_length: Optional[int] = None,
            required: Optional[bool] = True,
            value: Optional[str] = None,
            placeholder: Optional[str] = None,
            id: Optional[int] = None
    ) -> None:
        """
        Represents a `TextInput <https://discord.com/developers/docs/interactions/message-components#text-inputs>`_

        .. versionchanged:: 2.0
            ``label`` is optional. Discord deprecated the Text Input's own label in favour of
            wrapping the input in a :class:`Label` -- inside a :class:`Label` leave it ``None``.

        Parameters
        ----------
        label: Optional[:class:`str`]
            The label for this component, max 45 characters. Only for the legacy layout
            (Text Input in an :class:`ActionRow`).
        custom_id: Union[:class:`str`, :class:`int`]
            A developer-defined identifier for the input, max 100 characters
        style: Optional[Union[:class:`TextInputStyle`, :class:`int`]] = TextInputStyle.short
            The Style of the TextInput; so single- or multi-line
        min_length: Optional[:class:`int`]
            The minimum input length for a text input, min 0, max 4000
        max_length: Optional[:class:`int`]
            The maximum input length for a text input, min 1, max 4000
        required: Optional[:class:`bool`] = True
            Whether this component is required to be filled, default True
        value: Optional[:class:`str`]
            A pre-filled value for this component, max 4000 characters
        placeholder: Optional[:class:`str`]
            Custom placeholder text if the input is empty, max 100 characters
        id: Optional[:class:`int`]
            Optional numeric component id (32 bit)
        """
        if custom_id is None:
            raise TypeError('TextInput needs a custom_id')
        super().__init__(custom_id=custom_id)
        self.label: Optional[str] = label
        self.style: Union[TextInputStyle, Literal[1, 2]] = try_enum(TextInputStyle, style)
        self.min_length: Optional[int] = min_length
        self.max_length: Optional[int] = max_length
        self.required: bool = required
        self.value: Optional[str] = value
        self.placeholder: Optional[str] = placeholder
        self.id: Optional[int] = id

    def __str__(self) -> str:
        return self.value or ''

    def __repr__(self) -> str:
        return f"<TextInput {', '.join(['%s=%s' % (k, str(v)) for k, v in self.__dict__.items()])}>"

    @property
    def type(self) -> ComponentType:
        return ComponentType.TextInput

    def to_dict(self) -> TextInputPayload:
        # None values are left out: Discord rejects `label: null` inside a Label.
        data = {
            'type': 4,
            'custom_id': self.custom_id,
            'style': int(self.style),
            'label': self.label,
            'min_length': self.min_length,
            'max_length': self.max_length,
            'required': self.required,
            'value': self.value,
            'placeholder': self.placeholder,
            'id': self.id,
        }
        return {k: v for k, v in data.items() if v is not None}

    @classmethod
    def from_dict(cls, data: TextInputPayload) -> TextInput:
        # Goes through __init__ so that every attribute exists. A submitted
        # Text Input inside a Label carries no 'label' -- the old version
        # left the attribute unset and `.label` raised AttributeError.
        return cls(
            label=data.get('label'),
            custom_id=data['custom_id'],
            style=data.get('style', 1),
            min_length=data.get('min_length'),
            max_length=data.get('max_length'),
            required=data.get('required', True),
            value=data.get('value'),
            placeholder=data.get('placeholder'),
            id=data.get('id'),
        )


class Label:
    """A labelled container for exactly one input in a :class:`Modal` (component type 18).

    Since 2025-08-25 this is how modal inputs are laid out: the Label carries
    the title and description, the child carries the input. Allowed children:
    :class:`TextInput`, :class:`SelectMenu`, :class:`UserSelect`, :class:`RoleSelect`,
    :class:`MentionableSelect`, :class:`ChannelSelect`, :class:`FileUpload`,
    :class:`RadioGroup`, :class:`CheckboxGroup`, :class:`Checkbox`.

    Parameters
    ----------
    label: :class:`str`
        Title shown above the input, max 45 characters.
    component:
        The single input inside this Label.
    description: Optional[:class:`str`]
        Smaller text below the title, max 100 characters.
    id: Optional[:class:`int`]
        Optional numeric component id.

    .. versionadded:: 2.0
    """
    TYPE = ComponentType.Label

    def __init__(self, label: str, component: Any, description: Optional[str] = None, id: Optional[int] = None) -> None:
        self.label: str = label
        self.component = component
        self.description: Optional[str] = description
        self.id: Optional[int] = id

    def __repr__(self) -> str:
        return f'<Label label={self.label!r} component={self.component!r}>'

    def __iter__(self):
        # Iterating a Label yields its input -- like an ActionRow yields its
        # children -- so ModalSubmitInteraction.fields works for both layouts.
        yield self.component

    @property
    def type(self) -> ComponentType:
        return ComponentType.Label

    def to_dict(self) -> Dict[str, Any]:
        data = {'type': 18, 'label': self.label, 'component': self.component.to_dict()}
        if self.description is not None:
            data['description'] = self.description
        if self.id is not None:
            data['id'] = self.id
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Label':
        # In a modal submit only 'type', 'id' and 'component' are present.
        return cls(label=data.get('label'), component=_component_factory(data['component']),
                   description=data.get('description'), id=data.get('id'))


class FileUpload(BaseComponent):
    """File picker in a :class:`Modal` (component type 19). Must sit inside a :class:`Label`.

    After submit, :attr:`values` holds the attachment ids; the attachments
    themselves are in :attr:`attachments` (taken from the interaction's
    resolved data by :class:`ModalSubmitInteraction`).

    Parameters
    ----------
    custom_id: :class:`str`
        Developer-defined id, max 100 characters.
    min_values: Optional[:class:`int`]
        0-10, Discord's default 1.
    max_values: Optional[:class:`int`]
        1-10, Discord's default 1.
    required: Optional[:class:`bool`]
        Discord's default ``True``.
    file_types: Optional[List[:class:`str`]]
        Up to 10 filters: ``'image'``, ``'video'``, ``'audio'`` or an extension like ``'.pdf'``.
        Only the file extension is checked.

    .. versionadded:: 2.0
    """

    def __init__(self, custom_id: str, min_values: Optional[int] = None, max_values: Optional[int] = None,
                 required: Optional[bool] = None, file_types: Optional[List[str]] = None,
                 id: Optional[int] = None) -> None:
        super().__init__(custom_id=custom_id)
        self.min_values: Optional[int] = min_values
        self.max_values: Optional[int] = max_values
        self.required: Optional[bool] = required
        self.file_types: Optional[List[str]] = file_types
        self.id: Optional[int] = id
        self.values: List[int] = []
        self.attachments: List[Any] = []

    def __repr__(self) -> str:
        return f'<FileUpload custom_id={self.custom_id!r} values={self.values}>'

    @property
    def type(self) -> ComponentType:
        return ComponentType.FileUpload

    def to_dict(self) -> Dict[str, Any]:
        data = {'type': 19, 'custom_id': str(self.custom_id), 'min_values': self.min_values,
                'max_values': self.max_values, 'required': self.required,
                'file_types': self.file_types, 'id': self.id}
        return {k: v for k, v in data.items() if v is not None}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FileUpload':
        new = cls(custom_id=data['custom_id'], min_values=data.get('min_values'), max_values=data.get('max_values'),
                  required=data.get('required'), file_types=data.get('file_types'), id=data.get('id'))
        new.values = [int(v) for v in data.get('values', [])]
        return new


class GroupOption:
    """One option of a :class:`RadioGroup` or :class:`CheckboxGroup`.

    Parameters
    ----------
    label: :class:`str`
        Visible text, max 100 characters.
    value: :class:`str`
        Value submitted when chosen, max 100 characters.
    description: Optional[:class:`str`]
        Extra line below the label, max 100 characters.
    default: :class:`bool`
        Pre-selected.

    .. versionadded:: 2.0
    """

    def __init__(self, label: str, value: str, description: Optional[str] = None, default: bool = False) -> None:
        self.label: str = label
        self.value: str = value
        self.description: Optional[str] = description
        self.default: bool = default

    def __repr__(self) -> str:
        return f'<GroupOption label={self.label!r} value={self.value!r}>'

    def to_dict(self) -> Dict[str, Any]:
        data = {'label': self.label, 'value': self.value}
        if self.description is not None:
            data['description'] = self.description
        if self.default:
            data['default'] = True
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'GroupOption':
        return cls(label=data['label'], value=data['value'], description=data.get('description'),
                   default=data.get('default', False))


class RadioGroup(BaseComponent):
    """Single choice in a :class:`Modal` (component type 21). Must sit inside a :class:`Label`.

    After submit, :attr:`value` holds the chosen option's value, or ``None``.

    Parameters
    ----------
    custom_id: :class:`str`
        Developer-defined id, max 100 characters.
    options: List[:class:`GroupOption`]
        2-10 options.
    required: Optional[:class:`bool`]
        Discord's default ``True``.

    .. versionadded:: 2.0
    """

    def __init__(self, custom_id: str, options: List[GroupOption] = None, required: Optional[bool] = None,
                 id: Optional[int] = None) -> None:
        super().__init__(custom_id=custom_id)
        self.options: List[GroupOption] = list(options or [])
        self.required: Optional[bool] = required
        self.id: Optional[int] = id
        self.value: Optional[str] = None

    def __repr__(self) -> str:
        return f'<RadioGroup custom_id={self.custom_id!r} value={self.value!r}>'

    @property
    def type(self) -> ComponentType:
        return ComponentType.RadioGroup

    def to_dict(self) -> Dict[str, Any]:
        data = {'type': 21, 'custom_id': str(self.custom_id), 'options': [o.to_dict() for o in self.options],
                'required': self.required, 'id': self.id}
        return {k: v for k, v in data.items() if v is not None}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'RadioGroup':
        new = cls(custom_id=data['custom_id'], options=[GroupOption.from_dict(o) for o in data.get('options', [])],
                  required=data.get('required'), id=data.get('id'))
        new.value = data.get('value')
        return new


class CheckboxGroup(BaseComponent):
    """Multiple choice in a :class:`Modal` (component type 22). Must sit inside a :class:`Label`.

    After submit, :attr:`values` holds the chosen values (``[]`` if none).

    Parameters
    ----------
    custom_id: :class:`str`
        Developer-defined id, max 100 characters.
    options: List[:class:`GroupOption`]
        1-10 options.
    min_values: Optional[:class:`int`]
        0-10, Discord's default 1. Must be at least 1 unless ``required=False``.
    max_values: Optional[:class:`int`]
        1-10, Discord's default: number of options.
    required: Optional[:class:`bool`]
        Discord's default ``True``.

    .. versionadded:: 2.0
    """

    def __init__(self, custom_id: str, options: List[GroupOption] = None, min_values: Optional[int] = None,
                 max_values: Optional[int] = None, required: Optional[bool] = None, id: Optional[int] = None) -> None:
        super().__init__(custom_id=custom_id)
        self.options: List[GroupOption] = list(options or [])
        self.min_values: Optional[int] = min_values
        self.max_values: Optional[int] = max_values
        self.required: Optional[bool] = required
        self.id: Optional[int] = id
        self.values: List[str] = []

    def __repr__(self) -> str:
        return f'<CheckboxGroup custom_id={self.custom_id!r} values={self.values}>'

    @property
    def type(self) -> ComponentType:
        return ComponentType.CheckboxGroup

    def to_dict(self) -> Dict[str, Any]:
        data = {'type': 22, 'custom_id': str(self.custom_id), 'options': [o.to_dict() for o in self.options],
                'min_values': self.min_values, 'max_values': self.max_values, 'required': self.required,
                'id': self.id}
        return {k: v for k, v in data.items() if v is not None}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CheckboxGroup':
        new = cls(custom_id=data['custom_id'], options=[GroupOption.from_dict(o) for o in data.get('options', [])],
                  min_values=data.get('min_values'), max_values=data.get('max_values'),
                  required=data.get('required'), id=data.get('id'))
        new.values = list(data.get('values', []))
        return new


class Checkbox(BaseComponent):
    """A single yes/no box in a :class:`Modal` (component type 23). Must sit inside a :class:`Label`.

    Cannot be required (Discord); for "must accept" use a :class:`CheckboxGroup`
    with one option. After submit, :attr:`value` is ``True`` or ``False``.

    Parameters
    ----------
    custom_id: :class:`str`
        Developer-defined id, max 100 characters.
    default: :class:`bool`
        Starts checked.

    .. versionadded:: 2.0
    """

    def __init__(self, custom_id: str, default: bool = False, id: Optional[int] = None) -> None:
        super().__init__(custom_id=custom_id)
        self.default: bool = default
        self.id: Optional[int] = id
        self.value: Optional[bool] = None

    def __repr__(self) -> str:
        return f'<Checkbox custom_id={self.custom_id!r} value={self.value!r}>'

    @property
    def type(self) -> ComponentType:
        return ComponentType.Checkbox

    def to_dict(self) -> Dict[str, Any]:
        data = {'type': 23, 'custom_id': str(self.custom_id)}
        if self.default:
            data['default'] = True
        if self.id is not None:
            data['id'] = self.id
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Checkbox':
        new = cls(custom_id=data['custom_id'], default=data.get('default', False), id=data.get('id'))
        new.value = data.get('value')
        return new


class SelectDefaultValue:
    def __init__(self, id: Union[int, str, abc.Snowflake], type: Union[SelectDefaultValueType, str] = None) -> None:
        """
        A default value for a :class:`UserSelect`, :class:`RoleSelect`, :class:`MentionableSelect` or :class:`ChannelSelect`

        .. note::
            As all of those select types except :class:`MentionableSelect` accept only one type of value,
            you can for those just use instances of the mentioned type or
            a :class:`int`/:class:`str`/:class:`discord.Object` and the library will convert them to default values for you.
            However, this might be slower than just providing instances of this class.

        Parameters
        ----------
        id: Union[:class:`int`, :class:`str`, :class:`discord.Object`]
            The ID of a user, role, or channel
        type: Optional[:class:`SelectDefaultValueType`]
            The type of the value that ``id`` represents.
            If not passed, it will be tried to be inferred from the type of ``id``. (Must be not an int/str then)
        """
        self.id: int = getattr(id, 'id', int(id))
        self.type: SelectDefaultValueType = try_enum(SelectDefaultValueType, type) or SelectDefaultValueType.from_type(
            id
        )

    def to_dict(self) -> SelectDefaultValuePayload:
        return {
            'type': str(self.type),
            'id': str(self.id)
        }

    @classmethod
    def from_dict(cls, data: SelectDefaultValuePayload) -> SelectDefaultValue:
        return cls(
            id=data['id'],
            type=data['type']
        )


class UserSelect(BaseSelect):
    """
    Very similar to :class:`SelectMenu` but you can select from a list of :class:`~discord.Member`/:class:`~discord.User`

    .. note::
        :attr:`~SelectMenu.options` can't be set for this type.
        But you can set :attr:`~UserSelect.default_values` to a list of :class:`~discord.Member`/:class:`~discord.User`
        to set the default values.

        .. seealso::
            :class:`SelectDefaultValue`
    """
    __slots__ = BaseSelect.__slots__ + ('_default_values',)

    def __init__(
            self,
            custom_id: Union[str, int],
            placeholder: Optional[str] = None,
            min_values: int = 1,
            max_values: int = 1,
            disabled: bool = False,
            default_values: Optional[List[Union[User, Member, abc.Snowflake, int, str, SelectDefaultValue]]] = None,
            required: Optional[bool] = None
    ) -> None:
        super().__init__(
            custom_id=custom_id,
            placeholder=placeholder,
            min_values=min_values,
            max_values=max_values,
            disabled=disabled,
            required=required
        )
        self.default_values = default_values

    @property
    def default_values(self) -> Optional[List[SelectDefaultValue]]:
        """List[:class:`SelectDefaultValue`]: A list of values to select by default,
        must be within the range of :attr:`~UserSelect.min_values` and :attr:`~UserSelect.max_values`
        """
        return getattr(self, '_default_values', None)

    @default_values.setter
    def default_values(self, values: Optional[List[Union[Member, User, abc.Snowflake, int, str]]]):
        if not values:
            self._default_values = None
            return
        self._default_values = [
            (v if isinstance(v, SelectDefaultValue) else SelectDefaultValue(v, SelectDefaultValueType.user))
            for v in values
        ]

    @property
    def type(self) -> ComponentType:
        return ComponentType.UserSelect

    @utils.cached_property
    def values(self) -> Optional[List[Union[Member, User]]]:
        """
        The members/users that were selected

        .. note::
            This only exists if the :class:`UserSelect` is passed as a parameter in an interaction.

        Returns
        --------
        List[Union[:class:`Member`, :class:`User`]]
            A list of selected members or user if the member is not found
        """
        return super().values

    def to_dict(self) -> SelectMenuPayload:
        base = super().to_dict()
        if self.default_values:
            base['default_values'] = [v.to_dict() for v in self.default_values]
        return base

    @classmethod
    def from_dict(cls, data: SelectMenuPayload) -> UserSelect:
        return cls(
            custom_id=data['custom_id'],
            placeholder=data.get('placeholder'),
            min_values=data.get('min_values', 1),
            max_values=data.get('max_values', 1),
            disabled=data.get('disabled', False),
            required=data.get('required'),
            default_values=[SelectDefaultValue.from_dict(v) for v in data.get('default_values', [])]
        )


class RoleSelect(BaseSelect):
    """
    Very similar to :class:`SelectMenu` but you can select from a list of :class:`~discord.Role`

    .. note::
        :attr:`~discord.SelectMenu.options` can't be set for this type.
        But you can set :attr:`~RoleSelect.default_values` to a list of :class:`~discord.Role`
        to set the default values.

        .. seealso::
            :class:`SelectDefaultValue`
    """
    __slots__ = BaseSelect.__slots__ + ('_default_values',)

    def __init__(
            self,
            custom_id: Union[str, int],
            placeholder: Optional[str] = None,
            min_values: int = 1,
            max_values: int = 1,
            disabled: bool = False,
            default_values: Optional[List[Union[User, Member, abc.Snowflake, int, str, SelectDefaultValue]]] = None,
            required: Optional[bool] = None
    ) -> None:
        super().__init__(
            custom_id=custom_id,
            placeholder=placeholder,
            min_values=min_values,
            max_values=max_values,
            disabled=disabled,
            required=required
        )
        self.default_values = default_values

    @property
    def default_values(self) -> Optional[List[SelectDefaultValue]]:
        """List[:class:`SelectDefaultValue`]: A list of roles to select by default, must be within the range of
        :attr:`~RoleSelect.min_values` and :attr:`~RoleSelect.max_values`
        """
        return getattr(self, '_default_values', None)

    @default_values.setter
    def default_values(self, values: Optional[List[Union[Role, abc.Snowflake, int, str]]]):
        if not values:
            self._default_values = None
            return
        self._default_values = [
            (v if isinstance(v, SelectDefaultValue) else SelectDefaultValue(v, SelectDefaultValueType.role))
            for v in values
        ]

    @property
    def type(self) -> ComponentType:
        return ComponentType.RoleSelect

    @utils.cached_property
    def values(self) -> Optional[List[Role]]:
        """
        The roles that were selected

        .. note::
            This only exists if the :class:`RoleSelect` is passed as a parameter in an interaction.

        Returns
        --------
        List[:class:`Role`]
            A list of selected roles
        """
        return super().values

    def to_dict(self) -> SelectMenuPayload:
        base = super().to_dict()
        if self.default_values:
            base['default_values'] = [v.to_dict() for v in self.default_values]
        return base

    @classmethod
    def from_dict(cls, data: SelectMenuPayload) -> RoleSelect:
        return cls(
            custom_id=data['custom_id'],
            placeholder=data.get('placeholder'),
            min_values=data.get('min_values', 1),
            max_values=data.get('max_values', 1),
            disabled=data.get('disabled', False),
            required=data.get('required'),
            default_values=[SelectDefaultValue.from_dict(v) for v in data.get('default_values', [])]
        )


class MentionableSelect(BaseSelect):
    """
    Very similar to :class:`SelectMenu` but you can select from a list of both
    :class:`~discord.Member`/:class:`~discord.User` and :class:`~discord.Role`

    .. note::
        :attr:`~SelectMenu.options` can't be set for this type.
        But you can set :attr:`~MentionableSelect.default_values` to a list of
        :class:`~discord.Member`/:class:`~discord.User`/:class:`~discord.Role` to set the default values.

        .. seealso::
            :class:`SelectDefaultValue`
    """
    __slots__ = BaseSelect.__slots__ + ('_default_values',)

    def __init__(
            self,
            custom_id: Union[str, int],
            placeholder: Optional[str] = None,
            min_values: int = 1,
            max_values: int = 1,
            disabled: bool = False,
            default_values: Optional[List[Union[User, Member, Role, SelectDefaultValue]]] = None,
            required: Optional[bool] = None
    ) -> None:
        super().__init__(
            custom_id=custom_id,
            placeholder=placeholder,
            min_values=min_values,
            max_values=max_values,
            disabled=disabled,
            required=required
        )
        self.default_values = default_values

    @property
    def default_values(self) -> Optional[List[SelectDefaultValue]]:
        """List[:class:`SelectDefaultValue`]: A list of values to select by default, must be within the range of
        :attr:`~MentionableSelect.min_values` and :attr:`~MentionableSelect.max_values`
        """
        return getattr(self, '_default_values', None)

    @default_values.setter
    def default_values(self, values: Optional[List[Union[User, Member, Role, SelectDefaultValue]]]):
        if not values:
            self._default_values = None
            return
        self._default_values = [
            (v if isinstance(v, SelectDefaultValue) else SelectDefaultValue(v)) for v in values
        ]

    @property
    def type(self) -> ComponentType:
        return ComponentType.MentionableSelect

    @utils.cached_property
    def values(self) -> Optional[List[Union[Member, User, Role]]]:
        """
        The members/users and roles that were selected

        .. note::
            This only exists if the :class:`MentionableSelect` is passed as a parameter in an interaction.

        Returns
        --------
        List[Union[:class:`Member`, :class:`User`, :class:`Role`]]
            A list of selected members/users and roles
        """
        return super().values

    def to_dict(self) -> SelectMenuPayload:
        base = super().to_dict()
        if self.default_values:
            base['default_values'] = [v.to_dict() for v in self.default_values]
        return base

    @classmethod
    def from_dict(cls, data: SelectMenuPayload) -> MentionableSelect:
        return cls(
            custom_id=data['custom_id'],
            placeholder=data.get('placeholder'),
            min_values=data.get('min_values', 1),
            max_values=data.get('max_values', 1),
            disabled=data.get('disabled', False),
            required=data.get('required'),
            default_values=[SelectDefaultValue.from_dict(v) for v in data.get('default_values', [])]
        )


class ChannelSelect(BaseSelect):
    """
    Very similar to :class:`SelectMenu` but you can select from a list of channels.

    For this type there is an additional parameter ``channel_types``
    which can be a list of :class:`ChannelType` (or the type itself like :class:`TextChannel` or :class:`StageChannel`)
    that specify
    from what channel types the user could choose.

    .. note::
        :attr:`~SelectMenu.options` can't be set for this type.
        But you can set :attr:`~ChannelSelect.default_values` to a list of channels to set as the default values.

        .. seealso::
            :class:`SelectDefaultValue`
    """
    __slots__ = BaseSelect.__slots__ + ('_channel_types', '_default_values')

    def __init__(
            self,
            custom_id: Union[str, int],
            channel_types: Optional[List[Union[ChannelType, abc.GuildChannel]]] = None,
            default_values: Optional[List[Union[abc.GuildChannel, abc.Snowflake, int, str, SelectDefaultValue]]] = None,
            placeholder: Optional[str] = None,
            min_values: int = 1,
            max_values: int = 1,
            disabled: bool = False,
            required: Optional[bool] = None
    ) -> None:
        super().__init__(
            custom_id=custom_id,
            placeholder=placeholder,
            min_values=min_values,
            max_values=max_values,
            disabled=disabled,
            required=required
        )
        self.channel_types = channel_types
        self.default_values = default_values

    @property
    def type(self) -> ComponentType:
        return ComponentType.ChannelSelect

    @property
    def channel_types(self) -> Optional[List[ChannelType]]:
        return getattr(self, '_channel_types', None)

    @channel_types.setter
    def channel_types(self, value: Optional[List[Union[ChannelType, abc.GuildChannel]]]):
        types = None
        if value is not None:
            types = []
            for c in value:
                if not isinstance(c, ChannelType):
                    types.append(ChannelType.from_type(c)[-1])
                else:
                    types.append(c)
        self._channel_types = types

    @property
    def default_values(self) -> Optional[List[abc.GuildChannel]]:
        """List[:class:`~discord.abc.GuildChannel`]:
        A list of channels to select by default, must be within the range of
        :attr:`~ChannelSelect.min_values` and :attr:`~ChannelSelect.max_values`
        """
        return getattr(self, '_default_values', None)

    @default_values.setter
    def default_values(self, values: Optional[List[Union[abc.GuildChannel, abc.Snowflake, int, str]]]):
        if not values:
            self._default_values = None
            return
        self._default_values = [
            (v if isinstance(v, SelectDefaultValue) else SelectDefaultValue(v, SelectDefaultValueType.channel))
            for v in values
        ]

    @utils.cached_property
    def values(self) -> Optional[List[Union[GuildChannel, Messageable]]]:
        """
        The channels that were selected

        .. note::
            This only exists if the :class:`ChannelSelect` is passed as a parameter in an interaction.

        Returns
        --------
        List[Union[:class:`GuildChannel`, :class:`Messageable`]]
            A list of selected channels
        """
        return super().values

    def to_dict(self) -> SelectMenuPayload:
        base = super().to_dict()
        if self.channel_types:
            base['channel_types'] = [int(t) for t in self.channel_types]
        if self.default_values:
            base['default_values'] = [v.to_dict() for v in self.default_values]
        return base

    @classmethod
    def from_dict(cls, data: SelectMenuPayload) -> ChannelSelect:
        return cls(
            custom_id=data['custom_id'],
            channel_types=[ChannelType(t) for t in data.get('channel_types', [])],
            placeholder=data.get('placeholder'),
            min_values=data.get('min_values', 1),
            max_values=data.get('max_values', 1),
            disabled=data.get('disabled', False),
            required=data.get('required'),
            default_values=[SelectDefaultValue.from_dict(v) for v in data.get('default_values', [])]
        )


class ActionRow(Generic[T]):
    """
    Represents an ActionRow-Part for the components of a :class:`~discord.Message` or :class:`Modal`.

    Attributes
    ----------
    components: List[Union[:class:`Button`, :ref:`Select <select-like-objects>`, :class:`TextInput`]]
        The components the :class:`~discord.ActionRow` holds.
        This could be up to **five** :class:`Button`, **one** :ref:`Select <select-like-objects>` like object
        or **one** :class:`TextInput`.
    """

    @overload
    def __init__(self, *components: Button) -> None: ...

    @overload
    def __init__(self, components: BaseSelect) -> None: ...

    @overload
    def __init__(self, components: TextInput) -> None: ...

    def __init__(self, *components: T) -> None:
        """
        Represents an ActionRow-Part for the components of a :class:`~discord.Message`.

        Parameters
        ----------
        *components: Union[:class:`Button`, :ref:`Select <select-like-objects>`, :class:`TextInput`]
            This could be up to **five** :class:`Button`, **one** :ref:`Select <select-like-objects>` like object
            or **one** :class:`TextInput`.
        """
        self.components: List[T] = list(components)

    @overload
    def __class_getitem__(cls, item: Type[Button]) -> ActionRow[Button]: ...

    @overload
    def __class_getitem__(cls, item: Tuple[Type[Button], ...]) -> ActionRow[Button, ...]: ...

    @overload
    def __class_getitem__(cls, item: Type[BaseSelect]) -> ActionRow[BaseSelect]: ...

    @overload
    def __class_getitem__(cls, item: Type[TextInput]) -> ActionRow[TextInput]: ...

    def __class_getitem__(cls, item: Type[T]) -> ActionRow[T]:
        return ActionRow(*item) if isinstance(item, tuple) else ActionRow(item)

    def __repr__(self) -> str:
        return f"<ActionRow components={self.components}>"

    def __iter__(self) -> Iterator[T]:
        for component in self.components:
            yield component

    @property
    def type(self) -> ComponentType:
        return ComponentType.ActionRow

    def to_dict(self) -> ActionRowPayload:
        # I know this looks complex but it just auto-wraps components in to a new ActionRow when users are too stupid to place them in different
        rows = []
        actual_row = []
        rows.append(actual_row)
        for c in self.components:
            max_rows_reached = len(rows) == 5
            if len(actual_row) >= 5:
                if not max_rows_reached:
                    if actual_row not in rows:
                        rows.append(
                            actual_row.copy()
                        )
                    else:
                        rows[rows.index(actual_row)] = actual_row.copy()
                    actual_row.clear()
                    rows.append(actual_row)
                else:
                    raise InvalidArgument('A message could only contain up to 5 ActionRows')

            t = c.type
            if t.ActionRow:
                raise ValueError('An ActionRow can not contain another ActionRow')
            elif t.Button:
                actual_row.append(c.to_dict())
            elif t.value > 2:
                if len(rows) >= 5:
                    raise ValueError(
                        'An ActionRow containing a %s cannot contain other components',
                        t.name
                    )
                if not actual_row:
                    rows[rows.index(actual_row)] = [c.to_dict()]
                    actual_row.clear()
                    rows.append(actual_row)
                else:
                    rows.append([c.to_dict()])

        max_rows_reached = len(rows) == 5
        if len(actual_row) > 0:
            if not max_rows_reached:
                if actual_row not in rows:
                    rows.append(
                        actual_row.copy()
                    )
                rows[rows.index(actual_row)] = actual_row.copy()
            else:
                raise InvalidArgument('A message could only contain up to 5 ActionRows')
        return [{'type': 1, 'components': components} for components in rows if len(components)]

    def __len__(self) -> int:
        return len(self.components)

    def __invert__(self) -> List[T]:
        return self.components

    def __getitem__(self, item: int) -> T:
        return self.components[item]

    def __setitem__(self, index: int, component: T) -> None:
        self.set_component_at(index, component)

    def add_component(self: Self, component: T) -> Self:
        """
        Adds a component to the :class:`~discord.ActionRow` and returns itself.

        Parameters
        ----------
        component: Union[:class:`Button`, :ref:`Select <select-like-objects>`, :class:`TextInput`]
            The component to add to the ActionRow.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        self.components.append(component)
        return self

    def insert_component_at(self: Self, index, component: T) -> Self:
        """
        Inserts a component before a specified index to the :class:`~discord.ActionRow` and returns itself.

        Parameters
        -----------
        index: :class:`int`
            The index of where to insert the component.
        component: Union[:class:`Button`, :ref:`Select <select-like-objects>`, :class:`TextInput`]
            The component to insert.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        self.components.insert(index, component)
        return self

    def set_component_at(self: Self, index: int, component: T) -> Self:
        """
        Modifies a component to the :class:`~discord.ActionRow` and returns itself.

        .. note::
            The index must point to a valid pre-existing component.

        Parameters
        ----------
        index: :class:`int`
            The index of the component to modify.
        component: Union[:class:`Button`, :ref:`Select <select-like-objects>`, :class:`TextInput`]
            The component to replace the old one with.

        Raises
        -------
        IndexError
            An invalid index was provided.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        try:
            self.components[index]
        except IndexError:
            raise IndexError('component index %d out of range' % index)
        self.components[index] = component
        return self

    def disable_component_at(self: Self, index: int) -> Self:
        """
        Disables the component at the specified position of the :class:`~discord.ActionRow` and returns itself.

        Parameters
        ----------
        index: :class:`int`
            The position of the component to be deactivated in the ActionRow.

        Raises
        ------
        :exc:`IndexError`
            The specified index is outside the length of the actionRow.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        try:
            component = self.components[index]
        except IndexError:
            raise IndexError(f'component index {index} out of range')
        component.disabled = True
        return self

    @overload
    def add_components(self: Self, *components: Button) -> Self: ...

    @overload
    def add_components(self: Self, components: BaseSelect) -> Self: ...

    @overload
    def add_components(self: Self, components: TextInput) -> Self: ...

    @overload
    def add_components(self: Self, components: TextDisplay) -> Self: ...

    def add_components(self: Self, *components: T) -> Self:
        """
        Adds multiple components to the :class:`~discord.ActionRow` and returns itself.

        Parameters
        ----------
        *components: Union[:class:`Button`, :ref:`Select <select-like-objects>`, :class:`TextInput`]
            The components to add to the Action Row.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        # Was `self.components.extend(*components)` since 2022 (upstream):
        # one component -> "not iterable", two -> "extend() takes exactly one
        # argument". Only a single list happened to work, so that form stays
        # accepted for backwards compatibility.
        if len(components) == 1 and isinstance(components[0], (list, tuple)):
            components = tuple(components[0])
        self.components.extend(components)
        return self

    def disable_all_components(self: Self) -> Self:
        """
        Disables all components in this :class:`~discord.ActionRow` and returns itself.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        [obj.__setattr__('disabled', True) for obj in self.components]
        return self

    def disable_all_components_if(self: Self, check: Union[bool, Callable[P, bool]], *args: P.args, **kwargs: P.kwargs) -> Self:
        """
        Disables all :attr:`components` in this :class:`~discord.ActionRow` if the passed ``check`` returns :obj:`True` and returns itself.

        Parameters
        ----------
        check: Union[:class:`bool`, Callable[[Any, ...], :class:`bool` ]]
            Could be an :class:`bool` or usually any :obj:`~typing.Callable` that returns a :class:`bool`
        *args: Any
            Positional arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`
        **kwargs: Any
            Keyword-only arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        if callable(check):
            check = check(*args, **kwargs)

        if not isinstance(check, bool):
            raise AttributeError(
                'The check must bee a bool or any callable that returns one. Not {0.__class__.__name__}'.format(check)
            )

        if check is True:
            [obj.__setattr__('disabled', True) for obj in self.components]
        return self

    def disable_all_buttons(self: Self) -> Self:
        """
        Disables any :class:`~discord.Button` in this :class:`~discord.ActionRow` and returns itself.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        [obj.__setattr__('disabled', True) for obj in self.components if isinstance(obj, Button)]
        return self

    def disable_all_buttons_if(self: Self, check: Union[bool, Callable[P, bool]], *args: P.args, **kwargs: P.kwargs) -> Self:
        """
        Disables any :class:`~discord.Button` in this :class:`~discord.ActionRow` if the passed ``check`` returns :obj:`True` and returns itself.

        Parameters
        ----------
        check: Union[:class:`bool`, Callable[[Any, ...], :class:`bool` ]]
            Could be an :class:`bool` or usually any :obj:`~typing.Callable` that returns a :class:`bool`
        *args: Any
            Positional arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`
        **kwargs: Any
            Keyword-only arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        if callable(check):
            check = check(*args, **kwargs)

        if not isinstance(check, bool):
            raise AttributeError(
                'The check must bee a bool or any callable that returns one. Not {0.__class__.__name__}'.format(check)
            )

        if check is True:
            [obj.__setattr__('disabled', True) for obj in self.components if isinstance(obj, Button)]
        return self

    def disable_all_select_menus(self: Self) -> Self:
        """
        Disables all :ref:`Select <select-like-objects>` like objects in this :class:`~discord.ActionRow` and returns itself.

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        [obj.__setattr__('disabled', True) for obj in self.components if isinstance(obj, BaseSelect)]
        return self

    def disable_all_select_menus_if(self: Self, check: Union[bool, Callable[P, bool]], *args: P.args, **kwargs: P.kwargs) -> Self:
        """
        Disables all :ref:`Select <select-like-objects>` like objects in this :class:`~discord.ActionRow`
        if the passed ``check`` returns :obj:`True` and returns itself.

        Parameters
        ----------
        check: Union[:class:`bool`, Callable[[Any, ...], :class:`bool` ]]
            Could be an :class:`bool` or usually any :obj:`~typing.Callable` that returns a :class:`bool`
        *args: Any
            Positional arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`
        **kwargs: Any
            Keyword-only arguments that should be passed in to the ``check`` if it is a :obj:`~typing.Callable`

        Returns
        -------
        :class:`~discord.ActionRow`
            The updated instance
        """
        if callable(check):
            check = check(*args, **kwargs)

        if not isinstance(check, bool):
            raise AttributeError(
                'The check must bee a bool or any callable that returns one. Not {0.__class__.__name__}'.format(check)
            )

        if check is True:
            [obj.__setattr__('disabled', True) for obj in self.components if isinstance(obj, SelectMenu)]
        return self

    @classmethod
    def from_dict(cls, data: ActionRowPayload) -> ActionRow:
        """
        Internal method to create a :class:`~discord.ActionRow` from the data given by discord.

        Parameters
        ----------
        data: :class:`dict`
            The raw data from the api.

        Returns
        -------
        :class:`~discord.ActionRow`
            The ActionRow created.
        """
        components = [_component_factory(component) for component in data.get('components', [])]
        return cls(*components)

class Section(BaseComponentV2):
    TYPE = ComponentType.Section

    def __init__(
        self,
        components: List['TextDisplay'],
        accessory: Union['Thumbnail', 'Button'],
        id: Optional[int] = None
    ) -> None:
        """
        Represents a Section block for V2 components.

        Parameters
        ----------
        components: List[:class:`TextDisplay`]
            1 to 3 TextDisplay components.
        accessory: Optional[:class:`Thumbnail`]
            Optional accessory (Thumbnail or Button).
        id: Optional[:class:`int`]
            Unique ID for the section.
        """
        super().__init__(id)
        if not isinstance(components, list) or not (1 <= len(components) <= 3) or not all(isinstance(c, TextDisplay) for c in components):
            raise ValueError('Section must contain 1 to 3 TextDisplay components')
        self.components = components
        self.accessory = accessory
        self.id = id

    def __repr__(self) -> str:
        return f'<Section components={self.components} accessory={self.accessory}>'

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> SectionPayload:
        payload = {
            'type': self.type.value,
            'components': [c.to_dict() for c in self.components],
        }
        if self.accessory:
            payload['accessory'] = self.accessory.to_dict()
        if self.id:
            payload['id'] = self.id
        return payload

    @classmethod
    def from_dict(cls, data: SectionPayload) -> 'Section':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        components = [_component_factory(component) for component in data.get('components')]
        accessory = _component_factory(data.get('accessory')) if data.get('accessory') else None
        return cls(
            components=components,
            accessory=accessory,
            id=data.get('id')
        )

class TextDisplay(BaseComponentV2):
    TYPE = ComponentType.TextDisplay

    def __init__(
        self,
        content: str,
        id: Optional[int] = None
    ) -> None:
        """
        Represents a TextDisplay block for V2 components.

        Parameters
        ----------
        content: :class:`str`
            The text content.
        id: Optional[:class:`int`]
            Unique ID for the TextDisplay.
        """
        super().__init__(id)
        self.content = content
        self.id = id

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> TextDisplayPayload:
        payload = {
            'type': self.type.value,
            'content': self.content
        }
        if self.id:
            payload['id'] = self.id
        return payload

    @classmethod
    def from_dict(cls, data: TextDisplayPayload) -> 'TextDisplay':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        return cls(
            # A TextDisplay echoed back in a modal submit has only 'type' and 'id'.
            content=data.get('content', ''),
            id=data.get('id')
        )

class Thumbnail(BaseComponentV2):
    TYPE = ComponentType.Thumbnail

    def __init__(
        self,
        media: Union[UnfurledMediaItemStructur, str],
        description: Optional[str] = None,
        spoiler: Optional[bool] = False,
        id: Optional[int] = None
    ) -> None:
        """
        Represents a Thumbnail block for V2 components.

        Parameters
        ----------
        media: Union[:class:`UnfurledMediaItemStructur`, :class:`str`]
            Media object or URL.
        description: Optional[:class:`str`]
            Description.
        spoiler: Optional[:class:`bool`]
            Whether the thumbnail is shown as spoiler.
        id: Optional[:class:`int`]
            Unique ID.
        """
        super().__init__(id)
        self.media = media
        self.description = description
        self.spoiler = spoiler
        self.id = id

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> ThumbnailPayload:
        payload = {
            'type': self.type.value,
            'media': self.media.to_dict() if isinstance(self.media, UnfurledMediaItemStructur) else UnfurledMediaItemStructur(url=self.media).to_dict()
        }
        if self.id:
            payload['id'] = self.id
        if self.description:
            payload['description'] = self.description
        if self.spoiler:
            payload['spoiler'] = self.spoiler
        return payload

    @classmethod
    def from_dict(cls, data: ThumbnailPayload) -> 'Thumbnail':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        return cls(
            media=UnfurledMediaItemStructur.from_dict(data.get('media')),
            description=data.get('description'),
            spoiler=data.get('spoiler', False),
            id=data.get('id')
        )


class UnfurledMediaItemStructur:
    def __init__(self, *, url: str) -> None:
        self.url =  url

        self.proxy_url: Optional[str] = None
        self.width: Optional[int] = None
        self.height: Optional[int] = None
        self.content_type: Optional[str] = None

    def to_dict(self) -> dict:
        return {'url': self.url}

    @classmethod
    def from_dict(cls, data: UnfurledMediaItemStructurPayload) -> UnfurledMediaItemStructur:
        obj = cls(url=data['url'])
        obj.proxy_url = data.get('proxy_url')
        obj.width = data.get('width')
        obj.height = data.get('height')
        obj.content_type = data.get('content_type')
        return obj


class MediaGalleryItemStructure:
    def __init__(
        self,
        media: Union['UnfurledMediaItemStructur', str],
        description: Optional[str] = None,
        spoiler: bool = False
    ) -> None:
        """
        Represents an item for MediaGallery.

        Parameters
        ----------
        media: Union[:class:`UnfurledMediaItemStructur`, :class:`str`]
            Media object or URL.
        description: Optional[:class:`str`]
            Description.
        spoiler: Optional[:class:`bool`]
            Whether the item is shown as spoiler.
        """
        self.media = media
        self.description = description
        self.spoiler = spoiler

    def to_dict(self) -> UnfurledMediaItemStructurPayload:
        payload = {
            'media': self.media.to_dict() if isinstance(self.media, UnfurledMediaItemStructur) else UnfurledMediaItemStructur(url=self.media).to_dict()
        }
        if self.description:
            payload['description'] = self.description
        if self.spoiler:
            payload['spoiler'] = self.spoiler
        return payload

    @classmethod
    def from_dict(cls, data: MediaGalleryItemPayload) -> 'MediaGalleryItemStructure':
        kwargs = {
            'media': UnfurledMediaItemStructur.from_dict(data.get('media'))
        }
        if 'description' in data:
            kwargs['description'] = data['description']
        if 'spoiler' in data:
            kwargs['spoiler'] = data['spoiler']

        return cls(**kwargs)

class MediaGallery(BaseComponentV2):
    TYPE = ComponentType.MediaGallery

    def __init__(
        self,
        items: List[MediaGalleryItemStructure],
        id: Optional[int] = None
    ) -> None:
        """
        Represents a MediaGallery component.

        Parameters
        ----------
        items: List[:class:`MediaGalleryItemStructure`]
            1 to 10 MediaGalleryItemStructure objects.
        id: Optional[:class:`int`]
            Unique ID.
        """
        super().__init__(id)
        if not (1 <= len(items) <= 10):
            raise ValueError('MediaGallery requires 1 to 10 items')
        self.items = items
        self.id = id

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> MediaGalleryItemPayload:
        payload = {
            'type': self.type.value,
            'items': [item.to_dict() for item in self.items]
        }
        if self.id:
            payload['id'] = self.id
        return payload

    @classmethod
    def from_dict(cls, data: MediaGalleryItemPayload) -> 'MediaGallery':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        return cls(
            items=[MediaGalleryItemStructure.from_dict(item) for item in data['items']],
            id=data.get('id')
        )

class FileV2(BaseComponentV2):
    TYPE = ComponentType.File

    def __init__(
        self,
        file: 'UnfurledMediaItemStructur',
        spoiler: bool = False,
        id: Optional[int] = None
    ) -> None:
        """
        Represents a File component for V2.

        Parameters
        ----------
        file: :class:`UnfurledMediaItemStructur`
            The file object.
        spoiler: Optional[:class:`bool`]
            Whether the file is shown as spoiler.
        id: Optional[:class:`int`]
            Unique ID.
        """
        super().__init__(id)
        self.file = file
        self.spoiler = spoiler
        self.id = id

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> FilePayload:
        payload = {
            'type': self.type.value,
            'file': self.file.to_dict() if isinstance(self.file, UnfurledMediaItemStructur) else UnfurledMediaItemStructur(url=self.file).to_dict()
        }
        if self.id:
            payload['id'] = self.id
        if self.spoiler:
            payload['spoiler'] = self.spoiler
        return payload

    @classmethod
    def from_dict(cls, data: FilePayload) -> 'FileV2':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        return cls(
            file=UnfurledMediaItemStructur.from_dict(data.get('file')),
            spoiler=data.get('spoiler', False),
            id=data.get('id')
        )

class Separator(BaseComponentV2):
    TYPE = ComponentType.Separator

    def __init__(
        self,
        divider: bool = True,
        spacing: int = 1,
        id: Optional[int] = None
    ) -> None:
        """
        Represents a Separator for V2 components.

        Parameters
        ----------
        divider: Optional[:class:`bool`]
            Whether a divider is shown.
        spacing: Optional[:class:`int`]
            Spacing (1 or 2).
        id: Optional[:class:`int`]
            Unique ID.
        """
        super().__init__(id)
        if not (1 <= spacing <= 2):
            raise ValueError('Spacing must be between 1 and 2')
        self.divider = divider
        self.spacing = spacing
        self.id = id

    def __repr__(self) -> str:
        return f'<Separator divider={self.divider} spacing={self.spacing}>'

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> SeparatorPayload:
        payload = {
            'type': self.type.value,
            'divider': self.divider,
            'spacing': self.spacing
        }
        if self.id:
            payload['id'] = self.id
        return payload

    @classmethod
    def from_dict(cls, data: SeparatorPayload) -> 'Separator':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        return cls(
            divider=data.get('divider', True),
            spacing=data.get('spacing', 1),
            id=data.get('id')
        )


# Until 2026-12-05 this class was only available as `Seperator` (typo from
# this fork). The old name stays as an alias so existing bots keep working.
Seperator = Separator

class ContainerV2(BaseComponentV2):
    TYPE = ComponentType.Container

    def __init__(
        self,
        components: List[Union['ActionRow', 'TextDisplay', 'Section', 'MediaGallery', 'Separator', 'FileV2']],
        accent_color: Optional[int] = None,
        spoiler: bool = False,
        id: Optional[int] = None
    ) -> None:
        """
        Represents a Container for V2 components.

        Parameters
        ----------
        components: List[Union[:class:`ActionRow`, :class:`TextDisplay`, :class:`Section`, :class:`MediaGallery`, :class:`Separator`, :class:`FileV2`]]
            The contained components.
        accent_color: Optional[:class:`int`]
            Accent color.
        spoiler: Optional[:class:`bool`]
            Whether the container is shown as spoiler.
        id: Optional[:class:`int`]
            Unique ID.
        """
        super().__init__(id)
        self.components = components
        self.accent_color = accent_color
        self.spoiler = spoiler
        self.id = id

    @property
    def type(self) -> ComponentType:
        return self.TYPE

    def to_dict(self) -> ContainerPayload:
        payload = {
            'type': self.type.value,
            'components': [c.to_dict() for c in self.components]
        }
        if self.id:
            payload['id'] = self.id
        if self.accent_color:
            payload['accent_color'] = self.accent_color
        if self.spoiler:
            payload['spoiler'] = self.spoiler
        return payload

    @classmethod
    def from_dict(cls, data: ContainerPayload) -> 'ContainerV2':
        if data['type'] != cls.TYPE.value:
            raise ValueError(f"Invalid type for {cls.__name__}. Expected {cls.TYPE.value}, got {data.get('type')}")
        return cls(
            components=[_component_factory(component) for component in data.get('components')],
            accent_color=data.get('accent_color'),
            spoiler=data.get('spoiler', False),
            id=data.get('id')
        )


def _component_factory(data: Union[ActionRowPayload, Component, ThumbnailPayload]) -> Union[ActionRow, BaseComponent, BaseComponentV2]:
    component_type = data.get('type')
    if component_type == 1:
        return ActionRow.from_dict(data)
    elif component_type == 2:
        return Button.from_dict(data)
    elif component_type == 3:
        return SelectMenu.from_dict(data)
    elif component_type == 4:
        return TextInput.from_dict(data)
    elif component_type == 5:
        return UserSelect.from_dict(data)
    elif component_type == 6:
        return RoleSelect.from_dict(data)
    elif component_type == 7:
        return MentionableSelect.from_dict(data)
    elif component_type == 8:
        return ChannelSelect.from_dict(data)
    elif component_type == 9:
        return Section.from_dict(data)
    elif component_type == 10:
        return TextDisplay.from_dict(data)
    elif component_type == 11:
        return Thumbnail.from_dict(data)
    elif component_type == 12:
        return MediaGallery.from_dict(data)
    elif component_type == 13:
        return FileV2.from_dict(data)
    elif component_type == 14:
        return Separator.from_dict(data)
    elif component_type == 17:
        return ContainerV2.from_dict(data)
    elif component_type == 18:
        return Label.from_dict(data)
    elif component_type == 19:
        return FileUpload.from_dict(data)
    elif component_type == 21:
        return RadioGroup.from_dict(data)
    elif component_type == 22:
        return CheckboxGroup.from_dict(data)
    elif component_type == 23:
        return Checkbox.from_dict(data)
    return None
