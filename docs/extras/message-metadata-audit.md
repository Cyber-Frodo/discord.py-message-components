# Attachments, message actors and audit log

## Change the metadata of an existing attachment

```python
updated = await message.edit_attachment(
    message.attachments[0].id,
    description='Alt text',
    spoiler=True,
)
```

`edit_attachment` first fetches the message from Discord and then sends
all existing attachment IDs. The metadata is added only for the target ID.
The library neither uploads nor downloads file bytes and returns the
updated message.

A field that is not passed stays unchanged. `description=None` removes the
description, `spoiler=False` removes the spoiler. Discord accepts at most
1024 characters for the description. If the attachment ID is missing from
the freshly fetched message, no PATCH is sent.

For several changes in one request the full list can be given explicitly:

```python
first, second = message.attachments
await message.edit(attachments=[
    discord.AttachmentEdit(first.id, description='New'),
    second,
])
```

`Message.edit` and `PartialMessage.edit` follow Discord's semantics: if
`attachments` is passed, this list is the complete final set. With
`Message.edit(keep_existing_attachments=True, ...)` existing attachments
that are not named are added from the model. `attachments=[]` or `None`
removes all attachments in a normal edit. There is no atomic lock between
GET and PATCH: several writers to the same message must coordinate their
changes.

`Attachment.is_spoiler()` reads the Discord flag and, for payloads without
a flag mask, still falls back to the old `SPOILER_` prefix.
`Attachment.flags` returns the full bit field as `AttachmentFlags`.
Content-scan results can arrive later; an initially empty mask is not an
all-clear.

## Actor and author

`Message.author` stays the author. `Message.actor` is the optional user who
triggered a system message, e.g. the person who added a bot. If the field
is missing, the library does not substitute `author`. Omitted fields in
partial gateway updates do not change an actor that is already known.

## Audit log

| ID | Name | Extra data |
| --- | --- | --- |
| 16 | `channel_position_update` | `entry.extra.count`, if sent |
| 33 | `role_position_update` | `entry.extra.count`, if sent |
| 192 | `voice_channel_status_create` | `entry.extra.channel`, `entry.extra.status` |
| 193 | `voice_channel_status_delete` | `entry.extra.channel`; no new status |

The older names `voice_channel_status_update` and
`voice_channel_status_clear` stay aliases of the same enum values. Position
changes can be batched and have no single `entry.target`. A voice channel
that is not cached is returned as an `Object` with its ID.

## Verification

PowerShell or Git Bash, from the fork:

```powershell
py -m unittest -v test_message_metadata
py tools/live_test/run.py attachment_metadata_roundtrip audit_modern_actions_readback message_actor_readback
```

On 2026-12-05 a fresh GET and a CDN download confirmed setting and removing
description and spoiler. Both attachment IDs and both file contents stayed
unchanged. Afterwards the test message could no longer be fetched. The
audit sample held 9 entries of types 33, 192 and 193. Type 16 is proven
offline against its documented gateway payload. `actor` is also only checked
offline; the test guild has no system channel for reading it back.

Specification: [Attachment metadata and flags](https://docs.discord.com/developers/resources/message#attachment-object),
[Message object](https://docs.discord.com/developers/resources/message#message-object)
and [Audit log events and options](https://docs.discord.com/developers/resources/audit-log#audit-log-entry-object-audit-log-events).
