"""Live-test scenarios. Each one proves a single claim against Discord.

Registered with ``@scenario(name)``; see harness.py for how they run. A
scenario returns ``Result(ok=True/False/None, detail=...)`` -- ``detail`` is
what a reader needs to judge the claim, not a generic "worked".
"""
from __future__ import annotations

import asyncio

import discord
from harness import Ctx, Result, scenario


@scenario('v2_separator_roundtrip')
async def v2_separator_roundtrip(ctx: Ctx) -> Result:
    """Send a Components V2 message with the renamed ``Separator`` and read it back."""
    sent = await ctx.send(components=[discord.ContainerV2(components=[
        discord.TextDisplay('live test: Separator'),
        discord.Separator(divider=True),
        discord.TextDisplay('-# below the separator'),
    ])])
    fetched = await ctx.channel.fetch_message(sent.id)
    kinds = [type(c).__name__ for c in fetched.components[0].components]
    ok = fetched.flags.is_component_v2 and kinds == ['TextDisplay', 'Separator', 'TextDisplay']
    return Result('v2_separator_roundtrip', ok, f'flag={fetched.flags.is_component_v2} children={kinds}')


@scenario('pins_permission_split')
async def pins_permission_split(ctx: Ctx) -> Result:
    """Pinning needs PIN_MESSAGES since 2026-02-23 -- MANAGE_MESSAGES alone is not enough.

    Expected with the test bot's roles: manage_messages=True, pin_messages=False
    -> 403 / code 50013. If the bot has pin_messages, pin/pins/unpin must work.
    """
    perms = ctx.channel.permissions_for(ctx.guild.me)
    msg = await ctx.send('live test: pin')
    pinned_before = await ctx.channel.pins()
    if not perms.pin_messages:
        try:
            await msg.pin()
        except discord.Forbidden as exc:
            ok = perms.manage_messages and exc.code == 50013
            return Result('pins_permission_split', ok,
                          f'manage_messages={perms.manage_messages}, pin_messages=False -> Forbidden {exc.code}; '
                          f'pins() read {len(pinned_before)} pins via the new paginated route')
        return Result('pins_permission_split', False, 'pin() succeeded without pin_messages -- split not enforced?')
    await msg.pin()
    after = await ctx.channel.pins()
    await msg.unpin()
    final = await ctx.channel.pins()
    ok = any(m.id == msg.id for m in after) and all(m.id != msg.id for m in final)
    return Result('pins_permission_split', ok, f'pin_messages=True: pinned and unpinned, pins {len(pinned_before)}->{len(after)}->{len(final)}')


@scenario('channel_obfuscated')
async def channel_obfuscated(ctx: Ctx) -> Result:
    """Channels the bot cannot see arrive as ``___hidden___`` with ChannelFlags.obfuscated."""
    chans = ctx.guild.channels
    hidden = [c for c in chans if getattr(c, 'flags', None) is not None and c.flags.obfuscated]
    named = [c for c in chans if c.name == '___hidden___']
    if not named:
        return Result('channel_obfuscated', None,
                      f'no hidden channel in this guild ({len(chans)} channels) -- nothing to prove')
    ok = {c.id for c in hidden} == {c.id for c in named}
    return Result('channel_obfuscated', ok,
                  f'{len(named)} named ___hidden___, {len(hidden)} with flag; types {sorted({type(c).__name__ for c in named})}')


@scenario('soundboard_request')
async def soundboard_request(ctx: Ctx) -> Result:
    """Gateway opcode 31 -> SOUNDBOARD_SOUNDS -> on_soundboard_sounds(list, guild)."""
    waiter = ctx.client.wait_for('soundboard_sounds', timeout=15, check=lambda s, g: g.id == ctx.guild.id)
    await ctx.client.ws.request_soundboard_sounds([ctx.guild.id])
    sounds, guild = await waiter
    return Result('soundboard_request', isinstance(sounds, list),
                  f'{len(sounds)} sounds for {guild.name}; first: {sounds[0].name!r}' if sounds else
                  f'0 sounds for {guild.name} (event arrived, list empty)')


@scenario('gateway_rate_limited')
async def gateway_rate_limited(ctx: Ctx) -> Result:
    """Two full member-chunk requests within 30 s -> RATE_LIMITED for the second one."""
    waiter = asyncio.ensure_future(ctx.client.wait_for('gateway_rate_limited', timeout=15))
    for i in range(3):
        await ctx.client.ws.request_chunks(ctx.guild.id, query='', limit=0, nonce=f'livetest{i}')
    try:
        opcode, retry_after, meta = await waiter
    except asyncio.TimeoutError:
        return Result('gateway_rate_limited', False, 'no RATE_LIMITED within 15 s after 3 requests')
    return Result('gateway_rate_limited', opcode == 8,
                  f'opcode={opcode} retry_after={retry_after:.1f}s meta_keys={sorted(meta)}')


# --- Modals (interactive: a human has to click and submit) -------------------

def _modal_a() -> discord.Modal:
    """TextDisplay + text input + radio group + checkbox group + checkbox (5 top-level)."""
    O = discord.GroupOption
    return discord.Modal(title='Lib-Test A', custom_id='livetest_modal_a', components=[
        discord.TextDisplay('Live-Test der neuen Modal-Komponenten. Bitte alles ausfüllen.'),
        discord.Label('Name', discord.TextInput(custom_id='name', placeholder='z. B. Frodo'),
                      description='TextInput in einem Label (ohne eigenes label)'),
        discord.Label('Farbe', discord.RadioGroup('farbe', [O('Rot', 'rot'), O('Blau', 'blau', default=True)])),
        discord.Label('Extras', discord.CheckboxGroup('extras', [O('Käse', 'kaese'), O('Salat', 'salat')],
                                                      min_values=0, required=False)),
        discord.Label('Einverstanden?', discord.Checkbox('ok')),
    ])


def _modal_b() -> discord.Modal:
    """User/role/channel select + string select + file upload, all inside Labels."""
    return discord.Modal(title='Lib-Test B', custom_id='livetest_modal_b', components=[
        discord.Label('Mitglied', discord.UserSelect('user', required=False)),
        discord.Label('Rolle', discord.RoleSelect('role', required=False)),
        discord.Label('Kanal', discord.ChannelSelect('channel', required=False)),
        discord.Label('Auswahl', discord.SelectMenu('wahl', options=[
            discord.SelectOption(label='Eins', value='1'), discord.SelectOption(label='Zwei', value='2')],
            max_values=2, required=False)),
        discord.Label('Datei', discord.FileUpload('datei', required=False, max_values=2, file_types=['image', '.pdf']),
                      description='Bild oder PDF, optional'),
    ])


def _describe(field) -> str:
    """One readable line per submitted input."""
    name = type(field).__name__
    if isinstance(field, discord.FileUpload):
        return f'{name} {field.custom_id}: {[a.filename for a in field.attachments]}'
    if hasattr(field, 'value') and not isinstance(field, discord.CheckboxGroup):
        return f'{name} {field.custom_id}: {field.value!r}'
    vals = field.values
    vals = [getattr(v, 'name', v) for v in vals] if vals else vals
    return f'{name} {field.custom_id}: {vals}'


@scenario('modals_interactive', interactive=True)
async def modals_interactive(ctx: Ctx) -> Result:
    """Post two buttons; each opens a modal with the new components. Waits for both submits."""
    client = ctx.client
    results: dict[str, list[str]] = {}
    done = asyncio.Event()
    errors: list[str] = []

    async def on_raw_button_click(interaction, button):
        if button.custom_id not in ('livetest_open_a', 'livetest_open_b'):
            return
        try:
            await interaction.respond_with_modal(_modal_a() if button.custom_id.endswith('a') else _modal_b())
        except discord.HTTPException as exc:  # Discord rejected the modal payload
            errors.append(f'{button.custom_id}: {exc.status} {exc.code} {exc.text}')
            done.set()

    async def on_modal_submit(interaction):
        if not interaction.custom_id.startswith('livetest_modal_'):
            return
        lines = [_describe(f) for f in interaction.fields]
        results[interaction.custom_id] = lines
        await interaction.respond('\n'.join(['Empfangen:'] + lines), hidden=True)
        if len(results) == 2:
            done.set()

    # Plain Client has no add_listener(); dispatch() looks up on_<event> via getattr.
    client.on_raw_button_click = on_raw_button_click
    client.on_modal_submit = on_modal_submit
    await ctx.send('**Lib-Live-Test:** Bitte beide Knöpfe drücken und die Formulare abschicken.',
                   components=[discord.ActionRow(
                       discord.Button(label='Modal A öffnen', custom_id='livetest_open_a', style=discord.ButtonStyle.blurple),
                       discord.Button(label='Modal B öffnen', custom_id='livetest_open_b', style=discord.ButtonStyle.blurple))])
    try:
        await asyncio.wait_for(done.wait(), timeout=600)
    except asyncio.TimeoutError:
        pass
    finally:
        del client.on_raw_button_click
        del client.on_modal_submit
    if errors:
        return Result('modals_interactive', False, 'Discord rejected: ' + '; '.join(errors), data={'results': results})
    if len(results) < 2:
        return Result('modals_interactive', None, f'only {len(results)} of 2 modals submitted within 10 min',
                      data={'results': results})
    return Result('modals_interactive', True, ' | '.join(' ; '.join(v) for v in results.values()), data={'results': results})
