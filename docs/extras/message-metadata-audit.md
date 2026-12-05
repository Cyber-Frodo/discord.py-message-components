# Anhänge, Nachrichtenakteure und Audit-Log

## Metadaten eines vorhandenen Anhangs ändern

```python
updated = await message.edit_attachment(
    message.attachments[0].id,
    description='Alt-Text',
    spoiler=True,
)
```

`edit_attachment` liest die Nachricht zuerst von Discord und sendet dann
alle vorhandenen Anhang-IDs. Die Metadaten kommen nur bei der Ziel-ID hinzu.
Die Bibliothek lädt keine Dateibytes hoch oder herunter und gibt die
aktualisierte Nachricht zurück.

Ein nicht angegebenes Feld bleibt unverändert. `description=None`
entfernt die Beschreibung, `spoiler=False` entfernt den Spoiler. Discord
akzeptiert höchstens 1024 Zeichen für die Beschreibung. Fehlt die Anhang-ID
in der frisch gelesenen Nachricht, wird kein PATCH gesendet.

Bei mehreren Änderungen in einem Request kann die vollständige Liste
explizit angegeben werden:

```python
first, second = message.attachments
await message.edit(attachments=[
    discord.AttachmentEdit(first.id, description='Neu'),
    second,
])
```

`Message.edit` und `PartialMessage.edit` folgen der Discord-Semantik: Wenn
`attachments` angegeben wird, bestimmt diese Liste den gesamten
Endbestand. Mit `Message.edit(keep_existing_attachments=True, ...)`
werden nicht eigens genannte Bestandsanhänge aus dem Modell ergänzt.
`attachments=[]` oder `None` entfernt bei einem normalen Edit alle
Anhänge. Zwischen GET und PATCH gibt es keine atomare Sperre: Mehrere
Schreiber für dieselbe Nachricht müssen ihre Änderungen koordinieren.

`Attachment.is_spoiler()` liest das Discord-Flag und verwendet bei
Payloads ohne Flag-Maske weiter das bisherige Präfix `SPOILER_`.
`Attachment.flags` gibt das vollständige Bitfeld als `AttachmentFlags`
zurück. Ergebnisse der Inhaltsprüfung können nachträglich eintreffen;
eine zunächst leere Maske ist keine Entwarnung.

## Akteur und Autor

`Message.author` bleibt der Autor. `Message.actor` ist der optionale
User, der eine Systemnachricht ausgelöst hat, z. B. die Person, die einen
Bot hinzugefügt hat. Fehlt das Feld, liefert die Bibliothek kein
Ersatzobjekt aus `author`. Ausgelassene Felder in Gateway-Teilupdates
ändern einen bereits bekannten Akteur nicht.

## Audit-Log

| ID | Name | Ergänzende Daten |
| --- | --- | --- |
| 16 | `channel_position_update` | `entry.extra.count`, sofern geliefert |
| 33 | `role_position_update` | `entry.extra.count`, sofern geliefert |
| 192 | `voice_channel_status_create` | `entry.extra.channel`, `entry.extra.status` |
| 193 | `voice_channel_status_delete` | `entry.extra.channel`; kein neuer Status |

Die bisherigen Namen `voice_channel_status_update` und
`voice_channel_status_clear` bleiben Aliase derselben Enum-Werte.
Positionsänderungen können zusammengefasst sein und kein einzelnes
`entry.target` haben. Ein nicht gecachter Sprachkanal wird über seine ID
als `Object` zurückgegeben.

## Prüfung

PowerShell oder Git Bash, aus dem Fork:

```powershell
py -m unittest -v test_message_metadata
py tools/live_test/run.py attachment_metadata_roundtrip audit_modern_actions_readback message_actor_readback
```

Am 05.12.2026 bestätigten erneutes GET und CDN-Abruf das Setzen und
Entfernen von Beschreibung und Spoiler. Beide Anhang-IDs und beide
Dateiinhalte blieben unverändert. Die Testnachricht war anschließend
nicht mehr abrufbar. Die Audit-Stichprobe enthielt 9 Einträge der Typen
33, 192 und 193. Typ 16 ist anhand seiner dokumentierten Gateway-Nutzlast
offline belegt. `actor` ist ebenfalls offline geprüft; der Testserver hat
keinen Systemkanal für die lesende Gegenprobe.

Spezifikation: [Anhangsmetadaten und Flags](https://docs.discord.com/developers/resources/message#attachment-object),
[Nachrichtenobjekt](https://docs.discord.com/developers/resources/message#message-object)
und [Audit-Ereignisse und Optionen](https://docs.discord.com/developers/resources/audit-log#audit-log-entry-object-audit-log-events).
