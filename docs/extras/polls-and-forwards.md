# Umfragen und Weiterleitungen

## Umfragen

```python
poll = discord.Poll('Wann passt es?', duration=24, multiple=True)
poll.add_answer(text='Samstag', emoji='✅').add_answer(text='Sonntag')
message = await channel.send(poll=poll)
```

- `duration` ist die Laufzeit in **ganzen Stunden** (1–768, Standard: 24).
  Die Frage umfasst höchstens 300 Zeichen, jede der bis zu zehn Antworten
  höchstens 55. Antwort-Emojis können Unicode oder benutzerdefinierte Emojis
  sein. In Serverkanälen braucht der Bot `send_messages` und `send_polls`
  (in Threads gelten zusätzlich die Thread-Rechte). Components V2 sind
  nicht kombinierbar.
- Der Entwurf bleibt nach dem Senden unverändert. `message.poll` ist die
  empfangene Umfrage mit `expires_at` (UTC), `answers` und ggf. `results`.
  Verwende die von Discord gelieferten `answer.id`-Werte, keine Listenindizes.
  `None` bei `message.poll` kann auch bedeuten, dass der Zugriff auf den
  Nachrichteninhalt fehlt. `poll.results is None` bedeutet „unbekannt“, nicht
  „keine Stimmen“. Der Stand ist erst bei `results.is_finalized` endgültig.
  Abstimmungsereignisse sind keine zuverlässige Quelle für die Auszählung.
- `await message.poll.fetch_voters(answer_id, limit=25, after=None)` liest eine
  Seite von `User`-Objekten (1–100). Für die nächste Seite setzt du `after`
  auf die ID des letzten Users. `await message.poll.end()` beendet eine eigene
  Umfrage und gibt eine **neue** `Message` zurück. Das Auszählen kann noch
  laufen; prüfe bei Bedarf den Stand erneut per `channel.fetch_message`.
  Discord erlaubt Bots keine Stimmabgabe und kein Bearbeiten der Umfrage.
- Senden ist hier über `Messageable.send(poll=...)` angebunden. Spezielle
  Schreibpfade wie Interaktionsantworten, Webhooks und der initiale Forum-Post
  gehören nicht zu diesem Stand.

```python
@client.event
async def on_raw_poll_vote_add(payload):
    log.info('Stimme für Antwort %s in Nachricht %s', payload.answer_id, payload.message_id)
```

`on_raw_poll_vote_remove` funktioniert genauso. Beide Events liefern ein
`RawPollVoteActionEvent` mit `user_id`, `message_id`, `channel_id`,
`answer_id` und optionaler `guild_id`. Der Nachrichten-Cache ist dafür nicht
erforderlich. Die Intents `guild_polls` (Bit 24) und `dm_polls` (Bit 25) sind
standardmäßig aktiv; `polls` schaltet beide. `message_content` betrifft
dagegen das Lesen des Umfrageobjekts und ist ein separater Intent.

## Weiterleitungen

```python
reference = source.to_reference(type=discord.MessageReferenceType.forward)
sent = await destination.send(reference=reference)
snapshot = sent.message_snapshots[0] if sent.message_snapshots else None
```

Die Bibliothek sendet Referenztyp 1 zusammen mit der Nachrichten- und
Kanal-ID der Quelle. Ohne expliziten Typ bleibt das bisherige Antwortverhalten
unverändert. Discord prüft Zugriff auf die Quelle und ihren Inhalt;
beispielsweise lassen sich Umfragen nicht weiterleiten. Fehlender Zugriff auf
den Inhalt wird als Discord-Fehler `160014` weitergegeben.

`message.message_snapshots` ist ein Tupel; normale Nachrichten haben ein
leeres Tupel. Der Snapshot ist eine von Discord gespeicherte Kopie ohne
Autor und keine zweite vollständige `Message`. `content`, `embeds`,
`attachments`, `components` und die weiteren Snapshot-Felder beziehen sich
auf den Zeitpunkt der Weiterleitung. Änderungen an der Quelle wirken sich
nicht darauf aus. `message.reference` zeigt auf die Quelle;
`message.flags.has_snapshot` bildet das Discord-Flag ab.

## Prüfung

- **Offline** (PowerShell oder Git Bash, im Fork): `py -m unittest -v test_poll_and_forward`.
  Enthält Server- und DM-Nutzlasten für beide Stimmenereignisse, fehlende
  versus leere Auszählung, REST-Pfade, JSON/Multipart und die Referenzmodelle.
- **Live, 05.12.2026** (PowerShell oder Git Bash, im Fork):
  `py tools/live_test/run.py poll_roundtrip forward_roundtrip`.
  Discord lieferte zwei Antworten, null Wähler, ein vorgezogenes Ablaufdatum
  und eine finale Auszählung. Die Weiterleitung enthielt genau einen Snapshot,
  dessen Text und Embed nach der Bearbeitung des Originals unverändert blieben.
  Menschliche Stimmabgaben und DM-Zustellung sind nur offline geprüft.

Spezifikation: [Umfragen](https://docs.discord.com/developers/resources/poll),
[Nachrichten und Referenzen](https://docs.discord.com/developers/resources/message#message-reference-object),
[Gateway-Stimmenereignisse](https://docs.discord.com/developers/events/gateway-events#message-poll-vote-add),
[Intents](https://docs.discord.com/developers/events/gateway#list-of-intents).
