# Modals — Label, file upload, radio, checkbox

Since 2025-08-25 Discord lays out modals differently: every input sits in a
**`Label`** (title + optional description), plain text goes into a
**`TextDisplay`**. The old layout (a `TextInput` with its own `label` inside an
`ActionRow`) still works, but Discord calls it deprecated.

**Status: built and proven live** on 2026-12-05 — both test modals below were
opened, filled in and submitted on a real guild, and every input arrived with
the expected value (including an uploaded image). Script:
`tools/live_test/run.py modals_interactive`.

## The components

| Class | Type | In a modal | After submit |
| --- | --- | --- | --- |
| `Label(label, component, description=None)` | 18 | top level, wraps **one** input | -- |
| `TextDisplay(content)` | 10 | top level, plain text | nothing submitted |
| `TextInput(custom_id=..., style=..., ...)` | 4 | inside a `Label` (leave `label=None`) | `.value` |
| `SelectMenu`, `UserSelect`, `RoleSelect`, `MentionableSelect`, `ChannelSelect` | 3, 5–8 | inside a `Label`; new `required=` | `.values` (strings, or resolved members/roles/channels) |
| `FileUpload(custom_id, min_values, max_values, required, file_types)` | 19 | inside a `Label` | `.values` (attachment ids), `.attachments` |
| `RadioGroup(custom_id, options, required)` | 21 | inside a `Label`, 2–10 options | `.value` (or `None`) |
| `CheckboxGroup(custom_id, options, min_values, max_values, required)` | 22 | inside a `Label`, 1–10 options | `.values` (`[]` if none) |
| `Checkbox(custom_id, default=False)` | 23 | inside a `Label`; **cannot be required** | `.value` (`True`/`False`) |
| `GroupOption(label, value, description=None, default=False)` | -- | option of `RadioGroup`/`CheckboxGroup` | -- |

A modal takes **at most 5 top-level components**. `file_types` accepts
`'image'`, `'video'`, `'audio'` or extensions like `'.pdf'` (only the
extension is checked).

## Example (the live-tested modal A)

```python
O = discord.GroupOption
modal = discord.Modal(title='Lib-Test A', custom_id='form_a', components=[
    discord.TextDisplay('Please fill in everything.'),
    discord.Label('Name', discord.TextInput(custom_id='name', placeholder='e.g. Frodo'),
                  description='TextInput inside a Label, no own label'),
    discord.Label('Colour', discord.RadioGroup('colour', [O('Red', 'red'), O('Blue', 'blue', default=True)])),
    discord.Label('Extras', discord.CheckboxGroup('extras', [O('Cheese', 'cheese'), O('Salad', 'salad')],
                                                  min_values=0, required=False)),
    discord.Label('Agree?', discord.Checkbox('ok')),
])
await interaction.respond_with_modal(modal)
```

Reading the answers — works the same for both layouts:

```python
async def on_modal_submit(interaction):
    name = interaction.get_field('name').value
    for field in interaction.fields:          # every input, TextDisplay left out
        print(type(field).__name__, field.custom_id)
    upload = interaction.get_field('file')
    for attachment in upload.attachments:     # resolved from the submit
        await attachment.save(attachment.filename)
```

## Pitfalls

> **`SelectMenu.values` turns numeric strings into `int`.**
> Options with `value='1'` and `value='2'` came back as `[2, 1]` in the live
> test. This is existing behaviour of the string select, not new — compare
> with `str(v)` if your values can be numeric.

> **Inside a `Label`, a `TextInput` must not have its own `label`.**
> `TextInput.to_dict()` therefore leaves out every field that is `None`
> (before: it sent `"label": null` and friends).

> **`disabled` is an error in a modal, `required` only exists there.**
> Selects send `disabled` only when `True` and `required` only when set, so
> the same object works in messages and modals.

## Bugs fixed on the way (2026-12-05)

| Bug | Effect before |
| --- | --- |
| `BaseSelect.values` compared types as `self.type.UserSelect` | `.values` of user/role/mentionable/channel selects raised `TypeError` — in messages too |
| `InteractionData.components` parsed everything as `ActionRow` | a submit with a `Label` broke |
| `TextInput.from_dict` set only the keys present | `.label` etc. raised `AttributeError` on submitted inputs |
| `TextDisplay.from_dict` required `content` | a submitted `TextDisplay` (only `type`, `id`) raised `KeyError` |
| `SelectMenu.from_dict` required `options` | a submitted string select raised `KeyError` |
| `BaseComponent.custom_id` length check `1 > length > 100` | never fired |
