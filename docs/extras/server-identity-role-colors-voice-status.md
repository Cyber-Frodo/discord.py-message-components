# Server-Tags, Rollenfarben und Sprachkanalstatus

## Server-Identität eines Users

`User.primary_guild` und `Member.primary_guild` liefern `PrimaryGuild` oder
`None`. Das Modell speichert die Server-ID (`identity_guild_id`), die
Sichtbarkeit (`identity_enabled`), das Kürzel (`tag`) und den Abzeichen-Hash
(`badge`). Eine vorhandene ID garantiert weder, dass der Tag angezeigt wird,
noch dass der Bot den Server im Cache hat.

```python
identity = member.primary_guild
if identity is not None and identity.identity_enabled is True:
    print(identity.tag)
```

Discord kann das gesamte Objekt weglassen oder explizit `null` senden. Im
Cache lässt ein ausgelassenes Feld einen früheren Wert unverändert; `null`
entfernt ihn. Ein geliefertes Objekt kann seinerseits `None`-Felder
enthalten. `False` und `None` bei `identity_enabled` sind unterschiedliche
Zustände. Die Bibliothek ändert die Nutzer-Identität nicht.

## Rollenfarben

```python
role = await guild.create_role(name='Beispiel', colors=discord.RoleColors(0x3498DB))
await role.edit(colors=discord.RoleColors(0x2ECC71))
print(role.colors.primary_color)
```

`Role.colors` (`colours`) liefert die drei RGB-Werte als unveränderliches
`RoleColors`-Objekt. `Role.colour` und `Role.color` bleiben als `Colour`-Ansicht
der Primärfarbe verfügbar. Die bisherigen Argumente `color=` und `colour=`
sind weiterhin gültig und setzen eine **einfarbige** Rolle. Ohne Farbargument
enthält die PATCH-Anfrage kein Farbfeld, sodass bestehende Verläufe erhalten
bleiben. `colors=` und die Legacy-Argumente sind nicht kombinierbar.

Verläufe erfordern `ENHANCED_ROLE_COLORS` in `guild.features`. Bei
holografischen Rollenfarben akzeptiert Discord nur die Kombination
`RoleColors(11127295, 16759788, 16761760)`. Der Wert 0 als Primärfarbe
bedeutet keine sichtbare Rollenfarbe.

## Flüchtige Sprachkanaldaten

```python
await channel.set_status('Bereit')
await channel.set_status(None)
await guild.request_voice_channel_info()
```

`VoiceChannel.set_status` verwendet die REST-Route und akzeptiert bis zu
500 Zeichen oder `None` zum Löschen. Discord verlangt
`set_voice_channel_status` und bei nicht verbundenem Bot zusätzlich
`manage_channels`. Die Methode ändert den Cache nicht optimistisch.
Discord hat beim Löschen live einen leeren String gesendet; die Bibliothek
normalisiert ihn für Cache und Event auf `None`.

- `on_voice_channel_status_update(channel, before, after)` liefert den
  zuletzt empfangenen Status eines gecachten Sprachkanals.
- `on_voice_channel_start_time_update(channel, before, after)` liefert den
  Beginn der Voice-Sitzung als UTC-`datetime` bzw. `None`.
- `Guild.request_voice_channel_info()` sendet Opcode 43. Die spätere
  Gateway-Antwort `on_channel_info(guild_id, entries)` enthält die
  Discord-Payloads der Kanäle. Vor dem Event aktualisiert die Bibliothek nur
  die mitgelieferten Felder der gecachten Sprachkanäle.
- Für Status- und Startzeit-Updates muss `Intents.guilds` aktiv sein.
  `VoiceChannel.status` und `VoiceChannel.voice_start_time` werden zuerst
  mit Daten aus Discord befüllt. `None` kann daher auch „unbekannt“ bedeuten.
  Der Sitzungsbeginn bezieht sich auf den Sprachkanal, nicht auf den
  Beitrittszeitpunkt eines bestimmten Members.

## Prüfung

PowerShell oder Git Bash, im Fork:

```powershell
py -m unittest -v test_guild_identity_colors_voice
py tools/live_test/run.py primary_guild_readback voice_channel_info_readback
py tools/live_test/run.py role_colors_readback voice_channel_status_roundtrip
```

Die erste Zeile mit dem Live-Runner liest nur; die zweite verwendet
kurzfristig erstellte Testobjekte und prüft ihre Löschung per API.

**Gemessen am 05.12.2026:** Die User-Stichprobe umfasste vier Antworten
mit zwei vorhandenen und sichtbaren Identitäten. Opcode 43 lieferte eine
`CHANNEL_INFO`-Antwort mit 34 Einträgen. Die einfarbige Testrolle ließ
sich anlegen, umbenennen und umfärben; der erneute REST-Abruf bestätigte
die Farbe. Der Testserver hatte `ENHANCED_ROLE_COLORS` nicht: Verläufe und
holografische Farben sind daher nur offline geprüft. Der Sprachkanalstatus
ließ sich setzen und löschen; beide Zustände wurden durch Gateway-Event
und erneute Anfrage über Opcode 43 bestätigt. Testrolle und Testkanal waren
nach der Löschung per API nicht mehr vorhanden. Der Startzeit-Parser ist
gegen die dokumentierte Nutzlast offline geprüft.

Offizielle Spezifikation: [User](https://docs.discord.com/developers/resources/user#user-object-user-primary-guild),
[Rollenfarben](https://docs.discord.com/developers/topics/permissions#role-object-role-colors-object),
[Sprachkanalstatus](https://docs.discord.com/developers/resources/channel#set-voice-channel-status)
und [Gateway-Kanalinfos](https://docs.discord.com/developers/events/gateway-events#channel-info).
