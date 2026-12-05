# Server-Abfragen: Berechtigungen, Rollenstatistik und Nachrichtensuche

## Berechtigungen von Discord berechnen lassen

```python
server_permissions = await guild.fetch_member_permissions(member.id)
role_permissions = await guild.fetch_role_permissions(role.id)
channel_permissions = await channel.fetch_member_permissions(member.id)
channel_role_permissions = await channel.fetch_role_permissions(role.id, implicit=False)
```

Diese Methoden führen je eine GET-Anfrage aus und geben eine
`discord.Permissions`-Maske zurück. Anders als bei den lokalen Methoden
`Member.guild_permissions` und `channel.permissions_for(member)` ist das
Ergebnis nicht von gecachten Mitgliedern, Rollen oder Kanal-Overwrites abhängig.
Die Abfragen verändern keine Rechte.

| Ziel | Was Discord einbezieht |
| --- | --- |
| Mitglied, serverweit | `@everyone` und die Rollen des Mitglieds |
| Rolle, serverweit | Die angefragte Rolle und `@everyone` |
| Mitglied, Kanal oder Thread | Rollen und die anwendbaren Overwrites einschließlich des Mitglieder-Overwrites |
| Rolle, Kanal oder Thread | Nur Rolle und `@everyone` samt ihren Overwrites |

Die Kanalmethoden gibt es auch an Threads und Forenbeiträgen. Laut Discord
werden dort die Overwrites des übergeordneten Kanals verwendet. Die
Kanalabfrage benötigt Zugriff auf den Zielkanal (`VIEW_CHANNEL` und bei
Sprach- oder Bühnenkanälen zusätzlich `CONNECT`). `implicit=True`
(Voreinstellung) überlässt Discord die implizite Maskierung; bei der
Mitgliedsabfrage wendet Discord diese auf Bot-Mitglieder nicht an.
Eine Rollenmaske entspricht nicht den effektiven Rechten eines Menschen
mit dieser Rolle: andere Rollen, zugewiesene Mitglieder-Overwrites und
mitgliedsspezifische Einschränkungen sind nicht enthalten.

## Mitgliederzahl pro Rolle

```python
counts = await guild.fetch_role_member_counts()
count = counts.get(role.id)
```

`counts` ordnet numerische Rollen-IDs ihren Mitgliederzahlen zu.
`@everyone` ist absichtlich nicht enthalten. Ein fehlender Schlüssel bleibt
von einem ausdrücklich gelieferten Zähler `0` unterscheidbar. Die Daten
stammen von Discord und nicht aus einer Zählung des Member-Caches.

## Nachrichtensuche

```python
page = await guild.search_messages(
    'Sicherung', channel_id=[channel.id], has=['file'], limit=10, offset=0,
)
if page.retry_after is None:
    for message in page.messages:
        print(message.jump_url)
```

- `Guild.search_messages` macht **eine** GET-Anfrage. Discord verlangt
  `READ_MESSAGE_HISTORY` und beschränkt die Route über den privilegierten
  Message-Content-Intent der Anwendung. Die Methode gibt eine
  `MessageSearchPage` zurück und reicht Discord-Fehler weiter.
- Die optionalen Filternamen entsprechen der Discord-API (siehe
  `MessageSearchFilters`). Mehrfachwerte, z. B. `channel_id=[1, 2]`, werden
  als wiederholte Query-Schlüssel übertragen. `limit` akzeptiert 1–25 und
  `offset` 0–9975. `include_nsfw` wird nur bei ausdrücklicher Angabe gesendet.
- HTTP 202 mit Code `110000` bedeutet: Noch kein Suchindex. Dann ist
  `total_results is None` und `retry_after` in Sekunden gesetzt (auch 0
  ist möglich). Die Bibliothek wiederholt nicht automatisch. Der Aufrufer
  kann nach der vorgeschlagenen Zeit erneut anfragen; bei 0 kurz warten
  und eine Obergrenze für die Gesamtwartezeit setzen.
- HTTP 200 mit `total_results == 0` unterscheidet sich von 202. Neue
  Nachrichten können trotzdem erst verzögert auftauchen. Discord kann
  weniger Nachrichten liefern als `limit`, und `total_results` ist bei
  laufenden Änderungen nicht exakt. Verwende deshalb nicht die Länge von
  `messages` als alleiniges Abbruchkriterium für die Paginierung.
- Die verschachtelten Treffergruppen werden in ein Tupel von `Message`
  abgeflacht. Ist der Kanal nicht im Cache, wird ein `PartialMessageable`
  mit der richtigen Server- und Kanal-ID erstellt; wenn vorhanden, stehen
  die Thread-Metadaten an `message.channel.partial_data`. Die Suche lädt
  keine einzelnen Kanäle nach und hängt keine Suchtreffer an den Gateway-Cache an.
  Separate Thread-Mitgliederdaten aus der Suchantwort werden nicht als Modell angeboten.

## Prüfung

PowerShell oder Git Bash, aus dem Fork:

```powershell
py -m unittest -v test_guild_queries
py tools/live_test/run.py computed_permissions_and_role_counts guild_message_search_roundtrip
```

Am 05.12.2026 bestätigte Discord die vier Rechte-Endpunkte und lieferte
26 Rollenzähler ohne `@everyone`. Im finalen Lauf war die eigens angelegte
Testnachricht nach 38,3 Sekunden und 11 Abfragen auffindbar; danach wurde
die Löschung über den Nachrichten-Endpunkt bestätigt. Discord antwortete
live ohne HTTP 202. Dieser Fall und nicht gecachte Threads sind mit
dokumentierten Nutzlasten offline geprüft.

Spezifikation: [Server und Rollen](https://docs.discord.com/developers/resources/guild#get-guild-role-member-counts),
[Kanalrechte](https://docs.discord.com/developers/resources/channel#get-channel-member-permissions),
[Nachrichtensuche](https://docs.discord.com/developers/resources/message#search-guild-messages),
[Query-Parameter](https://docs.discord.com/developers/reference#array-query-strings).
