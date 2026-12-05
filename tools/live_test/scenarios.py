"""Live-test scenarios. Each one proves a single claim against Discord.

Registered with ``@scenario(name)``; see harness.py for how they run. A
scenario returns ``Result(ok=True/False/None, detail=...)`` -- ``detail`` is
what a reader needs to judge the claim, not a generic "worked".
"""
from __future__ import annotations

import asyncio
from base64 import b64decode
from io import BytesIO
from uuid import uuid4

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


@scenario('poll_roundtrip')
async def poll_roundtrip(ctx: Ctx) -> Result:
    """Prüft Anlegen, Lesen, Wählerliste, Sofortende und Ergebnisnachricht auf Discord."""
    draft = discord.Poll('Lib-Live-Test: Umfrage', duration=1, multiple=True)
    draft.add_answer(text='A').add_answer(text='B', emoji='\u2705')
    sent = await ctx.send(poll=draft)
    fetched = await ctx.channel.fetch_message(sent.id)
    poll = fetched.poll
    assert poll is not None, 'GET lieferte keine Umfrage.'

    def is_result(message: discord.Message) -> bool:
        """Erkennt ausschließlich die Ergebnisnachricht der gerade erstellten Umfrage."""
        return (message.type == discord.MessageType.poll_result
                and message.channel.id == sent.channel.id
                and message.reference is not None
                and message.reference.message_id == sent.id)

    waiter = asyncio.ensure_future(ctx.client.wait_for('message', check=is_result, timeout=20))
    try:
        voters = await poll.fetch_voters(poll.answers[0].id)
        ended = await poll.end()
        ctx.to_delete.insert(0, await waiter)
    finally:
        waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)
    confirmed = await ctx.channel.fetch_message(sent.id)
    assert confirmed.poll is not None and ended.poll is not None
    original_expiry = poll.expires_at
    expiry = confirmed.poll.expires_at
    ok = (sent.poll is not None and poll.question == draft.question and poll.multiple
          and [answer.text for answer in poll.answers] == ['A', 'B']
          and poll.answers[1].emoji.name == draft.answers[1].emoji.name
          and not voters and confirmed.poll.results is not None and confirmed.poll.results.is_finalized
          and ended.id == confirmed.id == sent.id
          and expiry is not None and original_expiry is not None and expiry < original_expiry)
    return Result('poll_roundtrip', ok,
                  f'Antworten={len(poll.answers)}, Wähler={len(voters)}, Ablauf vorgezogen={expiry != original_expiry}, '
                  f'finalisiert={confirmed.poll.results.is_finalized if confirmed.poll.results else None}')


@scenario('forward_roundtrip')
async def forward_roundtrip(ctx: Ctx) -> Result:
    """Prüft Referenztyp, Snapshot und unveränderten Inhalt nach Bearbeitung der Quelle."""
    source = await ctx.send('Lib-Live-Test: Original', embed=discord.Embed(title='Original-Embed'))
    reference = source.to_reference(type=discord.MessageReferenceType.forward)
    forward = await ctx.send(reference=reference)
    await source.edit(content='Lib-Live-Test: Bearbeitet')
    updated = await ctx.channel.fetch_message(source.id)
    fetched = await ctx.channel.fetch_message(forward.id)
    snapshots = fetched.message_snapshots
    ok = (updated.content == 'Lib-Live-Test: Bearbeitet' and fetched.reference is not None
          and fetched.reference.type == discord.MessageReferenceType.forward
          and fetched.reference.message_id == source.id and fetched.reference.channel_id == source.channel.id
          and fetched.flags.has_snapshot and len(snapshots) == 1
          and snapshots[0].content == 'Lib-Live-Test: Original'
          and len(snapshots[0].embeds) == 1 and snapshots[0].embeds[0].title == 'Original-Embed')
    return Result('forward_roundtrip', ok,
                  f'Snapshots={len(snapshots)}, Flag={fetched.flags.has_snapshot}, '
                  f'Quelle geändert={updated.content == "Lib-Live-Test: Bearbeitet"}')


@scenario('primary_guild_readback')
async def primary_guild_readback(ctx: Ctx) -> Result:
    """Vergleicht den optionalen REST-Wert mit dem öffentlichen User-Modell."""
    members = [member for member in ctx.guild.members if not member.bot]
    members.sort(key=lambda member: member.primary_guild is None or not member.primary_guild.identity_enabled)
    sample = [ctx.client.user, *members[:3]]
    present = 0
    displayed = 0
    for candidate in sample:
        raw = await ctx.client.http.get_user(candidate.id)
        user = discord.User(state=ctx.client._connection, data=raw)
        value = raw.get('primary_guild')
        if value is None:
            assert user.primary_guild is None
            continue
        present += 1
        guild_id = value.get('identity_guild_id')
        assert user.primary_guild == discord.PrimaryGuild(
            int(guild_id) if guild_id is not None else None, value.get('identity_enabled'),
            value.get('tag'), value.get('badge'),
        )
        displayed += value.get('identity_enabled') is True
    return Result('primary_guild_readback', True,
                  f'User={len(sample)}, Identitätsobjekte={present}, sichtbar={displayed}')


@scenario('role_colors_readback')
async def role_colors_readback(ctx: Ctx) -> Result:
    """Erstellt und bearbeitet nur eine temporäre Rolle und prüft das Löschen per GET."""
    enhanced = 'ENHANCED_ROLE_COLORS' in ctx.guild.features
    original = discord.RoleColors(0x3498DB, 0xD35400 if enhanced else None)
    reason = 'Discord-Lib: temporärer Rollenfarben-Test'
    role = await ctx.guild.create_role(name='Lib-Live-Test: Rollenfarbe', colors=original,
                                       permissions=discord.Permissions.none(), reason=reason)
    try:
        assert role.colors == original and role.colour.value == original.primary_color
        await role.edit(name='Lib-Live-Test: Rollenfarbe umbenannt', reason=reason)
        reread = next(item for item in await ctx.guild.fetch_roles() if item.id == role.id)
        assert reread.colors == original, 'Umbenennen hat die Farbe verändert.'
        await role.edit(colour=discord.Colour(0x2ECC71), reason=reason)
        reread = next(item for item in await ctx.guild.fetch_roles() if item.id == role.id)
        assert reread.colors == discord.RoleColors(0x2ECC71), 'Neue Einzelfarbe fehlt.'
    finally:
        await role.delete(reason=reason)
        assert all(item.id != role.id for item in await ctx.guild.fetch_roles()), 'Testrolle noch vorhanden.'
    return Result('role_colors_readback', True, f'Anlegen, Umbenennen, Setzen und Löschen bestätigt; Verlauf={enhanced}')


@scenario('voice_channel_info_readback')
async def voice_channel_info_readback(ctx: Ctx) -> Result:
    """Fordert flüchtige Kanalinfos rein lesend an und prüft das Antwortsignal."""
    waiter = asyncio.ensure_future(ctx.client.wait_for(
        'channel_info', timeout=8, check=lambda guild_id, _entries: guild_id == ctx.guild.id,
    ))
    try:
        await ctx.guild.request_voice_channel_info()
        _, entries = await waiter
        ok = isinstance(entries, list) and all(int(entry['id']) > 0 for entry in entries)
        return Result('voice_channel_info_readback', ok, f'CHANNEL_INFO: {len(entries)} Einträge.')
    finally:
        waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@scenario('voice_channel_status_roundtrip')
async def voice_channel_status_roundtrip(ctx: Ctx) -> Result:
    """Setzt und leert den Status eines temporären Kanals; prüft Push und Opcode 43."""
    reason = 'Discord-Lib: temporärer Sprachkanalstatus-Test'
    channel = await ctx.guild.create_voice_channel('Lib-Live-Test: Sprachstatus', reason=reason)
    wanted = 'Lib-Live-Test: bereit'

    async def set_and_wait(value: str | None) -> str | None:
        """Setzt den Status und wartet höchstens acht Sekunden auf die bestätigte Änderung."""
        waiter = asyncio.ensure_future(ctx.client.wait_for(
            'voice_channel_status_update', timeout=8,
            check=lambda cached, _before, _after: cached.id == channel.id,
        ))
        try:
            await channel.set_status(value, reason=reason)
            cached, _before, after = await waiter
            assert cached.status == after, 'Cache und bestätigter Gateway-Wert weichen ab.'
            return after
        finally:
            waiter.cancel()
            await asyncio.gather(waiter, return_exceptions=True)

    async def read_status() -> str | None:
        """Liest den Status des Testkanals unabhängig über Opcode 43 zurück."""
        waiter = asyncio.ensure_future(ctx.client.wait_for(
            'channel_info', timeout=8, check=lambda guild_id, _entries: guild_id == ctx.guild.id,
        ))
        try:
            await ctx.guild.request_voice_channel_info()
            _, entries = await waiter
            matching = next((entry for entry in entries if int(entry['id']) == channel.id), None)
            assert matching is not None, 'Opcode 43 lieferte den Testkanal nicht.'
            return matching.get('status') or None
        finally:
            waiter.cancel()
            await asyncio.gather(waiter, return_exceptions=True)

    try:
        assert await set_and_wait(wanted) == wanted
        assert await read_status() == wanted, 'Opcode 43 bestätigte den gesetzten Status nicht.'
        cleared = await set_and_wait(None)
        assert cleared is None, f'Discord lieferte beim Löschen {cleared!r} statt None.'
        assert await read_status() is None, 'Opcode 43 meldete nach dem Löschen weiter einen Status.'
    finally:
        await channel.delete(reason=reason)
        try:
            await ctx.client.fetch_channel(channel.id)
        except discord.NotFound:
            pass
        else:
            raise AssertionError('Temporärer Sprachkanal noch vorhanden.')
    return Result('voice_channel_status_roundtrip', True,
                  'Status gesetzt und geleert: 2 Gateway-Events; Opcode 43 bestätigt; Kanal gelöscht.')


@scenario('computed_permissions_and_role_counts')
async def computed_permissions_and_role_counts(ctx: Ctx) -> Result:
    """Liest die vier Berechtigungsrouten und prüft Rollen-Mengen ohne Änderungen."""
    guild = ctx.guild
    member = guild.me
    everyone = guild.default_role
    server_member = await guild.fetch_member_permissions(member.id)
    server_role = await guild.fetch_role_permissions(everyone.id)
    channel_member = await ctx.channel.fetch_member_permissions(member.id)
    channel_role = await ctx.channel.fetch_role_permissions(everyone.id, implicit=False)
    counts = await guild.fetch_role_member_counts()
    assert server_role == everyone.permissions, 'Discord berechnet @everyone anders als die gespeicherte Basisrolle.'
    assert server_member.administrator == member.guild_permissions.administrator
    assert channel_member.view_channel == ctx.channel.permissions_for(member).view_channel
    expected_role = everyone.permissions
    allow, deny = ctx.channel.overwrites_for(everyone).pair()
    expected_role.handle_overwrite(allow.value, deny.value)
    assert channel_role == expected_role, 'Kanalmaske passt nicht zur Basisrolle und ihrem Overwrite.'
    assert everyone.id not in counts and all(isinstance(value, int) and value >= 0 for value in counts.values())
    roles = [role for role in member.roles if role.id != everyone.id]
    assert roles and all(counts.get(role.id, 0) >= 1 for role in roles), 'Bot-Rolle fehlt in den Mitgliederzahlen.'
    return Result('computed_permissions_and_role_counts', True,
                  f'4 Rechteabfragen und Rollenanzahlen bestätigt; {len(counts)} Rollen ohne @everyone.')


@scenario('guild_message_search_roundtrip')
async def guild_message_search_roundtrip(ctx: Ctx) -> Result:
    """Findet eine frische Testnachricht per Discord-Suche und bestätigt ihre Löschung."""
    marker = f'libtest{uuid4().hex}'
    message = await ctx.channel.send(marker)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 90
    attempts = 0
    indexing_responses = 0
    found = False
    try:
        while (remaining := deadline - loop.time()) > 0:
            page = await asyncio.wait_for(ctx.guild.search_messages(
                marker, channel_id=[ctx.channel.id], author_id=[ctx.client.user.id], limit=5, pinned=False,
            ), timeout=remaining)
            attempts += 1
            if page.retry_after is not None:
                indexing_responses += 1
            if any(hit.id == message.id and hit.channel.id == ctx.channel.id and hit.content == marker
                   for hit in page.messages):
                found = True
                assert page.total_results is not None and page.total_results >= 1
                break
            delay = max(page.retry_after or 0, min(attempts, 4))
            if delay >= deadline - loop.time():
                break
            await asyncio.sleep(delay)
    finally:
        await message.delete()
        try:
            await ctx.channel.fetch_message(message.id)
        except discord.NotFound:
            pass
        else:
            raise AssertionError('Such-Testnachricht ist noch abrufbar.')
    return Result('guild_message_search_roundtrip', found,
                  f'Treffer={found}, Abfragen={attempts}, HTTP 202={indexing_responses}, Löschung bestätigt.')


@scenario('attachment_metadata_roundtrip')
async def attachment_metadata_roundtrip(ctx: Ctx) -> Result:
    """Ändert einen von zwei hochgeladenen Anhängen und vergleicht IDs und Dateibytes."""
    images = (
        b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC'),
        b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYPgPAAEDAQAIicLsAAAAAElFTkSuQmCC'),
    )
    message = await ctx.channel.send('Lib-Live-Test: Anhangsmetadaten', files=[
        discord.File(BytesIO(images[0]), filename='rot.png', description='Original'),
        discord.File(BytesIO(images[1]), filename='blau.png', description='Unverändert'),
    ])
    try:
        first_id, second_id = (item.id for item in message.attachments)
        assert not any(item.is_spoiler() for item in message.attachments)
        await message.edit_attachment(first_id, description='Neu', spoiler=True)
        fetched = await ctx.channel.fetch_message(message.id)
        first, second = fetched.attachments
        assert (first.id, second.id) == (first_id, second_id)
        assert first.description == 'Neu' and first.is_spoiler(), (
            f'Metadaten nach Setzen: Beschreibung={first.description!r}, Spoiler={first.is_spoiler()}, '
            f'Flags={first.flags.value}.'
        )
        assert second.description == 'Unverändert' and not second.is_spoiler()
        await fetched.edit_attachment(first_id, spoiler=False)
        cleared = await ctx.channel.fetch_message(message.id)
        assert cleared.attachments[0].description == 'Neu' and not cleared.attachments[0].is_spoiler()
        await cleared.edit_attachment(first_id, description=None)
        confirmed = await ctx.channel.fetch_message(message.id)
        first, second = confirmed.attachments
        assert (first.id, second.id) == (first_id, second_id)
        assert first.description in (None, '') and not first.is_spoiler(), f'Beschreibung nach Löschen={first.description!r}.'
        assert second.description == 'Unverändert' and not second.is_spoiler()
        assert tuple(await asyncio.gather(first.read(), second.read())) == images
    finally:
        await message.delete()
        try:
            await ctx.channel.fetch_message(message.id)
        except discord.NotFound:
            pass
        else:
            raise AssertionError('Anhang-Testnachricht ist noch abrufbar.')
    return Result('attachment_metadata_roundtrip', True,
                  'Beschreibung und Spoiler gesetzt und entfernt; 2 IDs und beide Dateiinhalte unverändert.')


@scenario('audit_modern_actions_readback')
async def audit_modern_actions_readback(ctx: Ctx) -> Result:
    """Liest vorhandene Audit-Einträge; erzeugt keine Rechte-, Positions- oder Kanaländerungen."""
    actions = discord.AuditLogAction
    count = 0
    present = []
    for action in (actions.channel_position_update, actions.role_position_update,
                   actions.voice_channel_status_create, actions.voice_channel_status_delete):
        entries = [entry async for entry in ctx.guild.audit_logs(limit=5, action=action)]
        for entry in entries:
            assert entry.action is action
            assert entry.category is not None
            _target = entry.target
            if entry.extra is not None and action.value in (16, 33):
                assert entry.extra.count is None or entry.extra.count >= 0
            elif entry.extra is not None:
                assert entry.extra.channel is not None
        if entries:
            present.append(action.value)
            count += len(entries)
    if not present:
        return Result('audit_modern_actions_readback', None, 'Keine vorhandenen Audit-Einträge für die vier IDs.')
    return Result('audit_modern_actions_readback', True, f'{count} Einträge gelesen; belegte Typen={present}.')


@scenario('message_actor_readback')
async def message_actor_readback(ctx: Ctx) -> Result:
    """Sucht in vorhandenen Systemnachrichten nach einem Akteur; loggt nur Zähler."""
    channel = ctx.guild.system_channel
    if channel is None:
        return Result('message_actor_readback', None, 'Testserver hat keinen Systemkanal.')
    examined = 0
    actors = 0
    async for message in channel.history(limit=40):
        if message.type != discord.MessageType.new_member:
            continue
        examined += 1
        if message.actor is not None:
            assert message.actor.id != message.author.id
            actors += 1
    return Result('message_actor_readback', True if actors else None,
                  f'Beitrittsnachrichten={examined}, davon mit abweichendem actor={actors}.')


# --- Modals (interactive: a human has to click and submit) -------------------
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
