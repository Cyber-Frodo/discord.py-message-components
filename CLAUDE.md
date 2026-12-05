# discord.py-message-components — Arbeitskontext

Eigener Fork von `mccoderpy/discord.py-message-components`, auf dem **ELYX** und
der **CoC-Bot** laufen. Diese Datei ist der Einstieg für eine neue Sitzung.

**Stand:** 05.12.2026 · Zahlen und Struktur unter `discord/` stehen
**generiert** in `docs/extras/module-map.md` — hier keine Zeilenzahlen pflegen,
sie veralten mit jedem Commit.

## Wo was steht

| Frage | Seite |
| --- | --- |
| Wie hängen die Module zusammen? Start, Gateway → `on_*`, `custom_id`, REST, Voice | `docs/extras/architecture.md` |
| Was steckt in Modul X, wer importiert es? | `docs/extras/module-map.md` (generiert) |
| Welches Gateway-Event wird verarbeitet, welche Route gibt es? | `docs/extras/events-and-routes.md` (generiert) |
| Was hat Discord seit 2025 geändert, was fehlt noch? | `docs/extras/discord-api-changes.md` |
| Umfragen, Stimmenereignisse und Weiterleitungen | `docs/extras/polls-and-forwards.md` |
| Server-Tags, Rollenfarben und Sprachkanalstatus | `docs/extras/server-identity-role-colors-voice-status.md` |
| Berechtigungen, Rollenstatistik und Nachrichtensuche | `docs/extras/server-queries.md` |
| Anhangsmetadaten, Nachrichtenakteure und Audit-Log | `docs/extras/message-metadata-audit.md` |
| Bot-Profil, Einladungsziele, `file_types`, Embed-Flags, Interaktionsrechte | `docs/extras/profile-invites-flags.md` |
| Befehls-Abgleich beim Start, `allow_dm`, Kontextbefehle, sauberes `close()` | `docs/extras/command-registration.md` |
| Eigene Erweiterungen | `docs/extras/README.md` und die vier Fachseiten |

**Englisch ist alles in `discord/` und `docs/`:** Docstrings, Fehlermeldungen in
`raise`, Kommentare, Fachseiten, dazu die `PURPOSE`-Zeilen in `tools/module_map.py`
(öffentliches Repo, englische Bibliothek; Docstrings landen in der Sphinx-Doku).
Deutsch bleiben diese Datei sowie bislang Testdateien und Live-Szenario-Texte.
Am 05.12.2026 mussten 151 Stellen in `discord/*.py` und vier Fachseiten
übersetzt werden – die Regel hieß vorher nur „die Doku ist englisch“, und
Docstrings galten offenbar nicht als Doku. Prüfweg vor jedem Commit:
`git diff --cached | grep '^+' | grep -E '[äöüß]'` (Soll: nur gewollte Beispiele).

## Dieser Ordner ist ein Git-Klon — aber nicht das, was Python lädt

- Remote `origin` = `github.com/Cyber-Frodo/discord.py-message-components`,
  Arbeitszweig und Standard-Branch **`developer-new-features`**.
  `dave-support` ist vollständig darin aufgegangen (0 eigene Commits, 05.12.2026).
- `upstream` = mccoderpy, letzter Commit **23.04.2025** — von dort kommt nichts mehr.
- **Geladen wird aus `site-packages`.** Eine Änderung hier wirkt erst nach:

  ```bash
  py -m pip install -U "git+https://github.com/Cyber-Frodo/discord.py-message-components.git@developer-new-features"
  ```

  ⚠ **Nie** den Installationsbefehl von mccoderpy benutzen — er ersetzt den
  Fork durch die Ursprungsfassung, und `ContainerV2` fehlt danach (der CoC-Bot
  stirbt erst zur Laufzeit).
- **Pi:** beide Bots laufen mit dem **globalen** Python 3.11,
  kein venv. Eine Installation trifft immer **beide**. Vorher Tar-Sicherung,
  dann Haupt-PC zuerst.

Welche Fassung wo liegt, prüft `/sync-lib` (Schritt 2).

## Die Fallen — mit Fundstelle

### Nie Python **in `discord/`** starten

`discord/types/` verschattet dann Pythons Standardmodul `types`
(`ImportError: cannot import name 'MappingProxyType'`). Aus dem Wurzelordner
des Repos oder von außen arbeiten. Testen gegen den Klon statt gegen die
installierte Fassung: `sys.path.insert(0, '<Pfad zum Klon>')` aus einem anderen
Verzeichnis.

### Eine Ausnahme in einem Gateway-Parser beendet den ganzen Client

`gateway.DiscordWebSocket.received_message` ruft `parse_*` ohne `try` auf, und
`Client.connect` fängt nur Verbindungsfehler. Ein `KeyError` in einem Parser
beendet `client.run()`. **Neue Parser deshalb gegen die dokumentierte
Nutzlast testen**, bevor sie installiert werden. Genau so ist es beim
Soundboard passiert (behoben 05.12.2026, `docs/extras/soundboard.md`).

### `Loop.next_iteration` ist eine Property ohne Setter

`ext/tasks/__init__.py`, 0 Treffer für `next_iteration.setter`. Eine Zuweisung
wirft `AttributeError` *vor* dem `try` in `Loop._loop()` — der Task endet, und
nichts steht im Log. Im CoC-Projekt sind daran alle vier Schleifen gestorben.

### `Asset` hat kein `.url`

`asset.py`, Klasse `Asset` ohne `def url`. Richtig ist `str(asset)`.

### Knöpfe über `custom_id` — und `re.match` verankert nur vorn

`Client.on_click` / `Cog.on_click` kompilieren die `custom_id` zu einem Regex.
`ticket` fängt auch `ticket_loeschen`. Immer `^…$`. Ablauf in
`architecture.md`, Abschnitt „custom_id routing“.

### `AutoModAction.to_dict()` ist kaputt

`automod.py`: `'type': int(self.type)` — `int()` auf dem Enum-Wert wirft
`TypeError`. Der **Konstruktor läuft durch**, der Fehler kommt erst beim
Serialisieren; jedes `guild.create_automod_rule()` stirbt. ELYX umgeht das über
`bot.http.edit_automod_rule` mit rohem Dict.

### Kein globaler Check für Slash-Befehle

`bot.add_check()` gilt nur für **Präfix**-Befehle. Slash-Befehle werten
`__commands_checks__` auf der Befehlsfunktion aus (`application_commands.py`,
`can_run()`). ELYX hängt darüber die Dashboard-Schalter an alle Befehle.

### Slash-Befehle werden nur mit `sync_commands=True` registriert

`Client(sync_commands=True)`, Standard `False`. Der Abgleich läuft **vor**
`on_ready` (`state.ConnectionState._delay_ready`).

### `InteractionContextType` war um eins verschoben (behoben 05.12.2026)

Discord: `GUILD = 0`, `BOT_DM = 1`, `PRIVATE_CHANNEL = 2`; der Fork hatte 1/2/3.
`contexts=[InteractionContextType.guild]` ging als **BOT_DM** an Discord. Wer
Enum-Werte aus Discord-Tabellen übernimmt: die Tabelle neben den Code legen,
nicht aus dem Gedächtnis zählen. ELYX und CoC-Bot setzen `contexts` nicht
(0 Treffer), der CoC-Bot nutzt `allow_dm=False` – dieser Pfad ist unverändert.

### Der Befehls-Abgleich muss Discords **gespeicherte** Form kennen

Discord speichert nicht, was gesendet wurde: Globale Befehle bekommen
`integration_types: [0]`, Server-Befehle verlieren `contexts` und
`dm_permission`. Der Vergleich in `ApplicationCommand.__eq__` kannte das nicht –
bis 05.12.2026 überschrieb der CoC-Bot bei **jedem** stündlichen Neustart alle
8 globalen Befehle (Journal: „Detected 8 updated/new global application-commands“).
Wer den Vergleich ändert: vorher mit einem echten Befehl live messen, was
zurückkommt (`context_commands_roundtrip`), und die Negativtests in
`test_command_registration.py` grün halten.

### Discord liefert Listen nicht in Sendereihenfolge

`file_types` an Slash-Optionen kam live einmal als `['.pdf', 'image']`, beim
nächsten Lauf als `['image', '.pdf']`. Der Befehls-Abgleich beim Start
(`application_commands.py`, `check_options`) vergleicht solche Listen
deshalb sortiert – sonst registriert der Bot bei jedem Start alles neu.

### `Seperator` mit e

Seit 05.12.2026 heißt die Klasse `discord.Separator`. `discord.Seperator` bleibt
als Alias erhalten, weil der CoC-Bot den bisherigen Namen benutzt.

### Voice

`discord/bin/` enthält nur `libopus-0.x64.dll` und `-x86.dll` — **nur Windows**.
Auf dem Pi kommt libopus aus dem System (`opus.load_opus`).

Voice-Gateway **v8** mit DAVE ist eingebaut (`voice_client.py`, `gateway.py`),
aber **nie gegen einen echten Sprachkanal gelaufen**, und `davey` ist auf PC und
Pi **nicht installiert** (05.12.2026). ELYX spielt über Lavalink und ist davon
unabhängig. Details: `docs/extras/voice-dave.md`.

## Wenn du hier etwas änderst

1. **Code ändern → `py tools/module_map.py`** — sonst schlägt `--check` fehl und
   die Modulkarte ist veraltet. Neues Modul? Eine Zeile in `PURPOSE` im Skript.
2. **Prüfen:** `py -m py_compile $(git ls-files 'discord/*.py')`, dann ein
   Offline-Test gegen die dokumentierte Nutzlast, dann ein Live-Test auf einem
   Test-Server. „Gebaut“ und „belegt“ auf der Fachseite getrennt festhalten.
   Alle Offline-Tests: `py -m unittest test_client_shutdown test_command_registration test_embed_app_flags test_profile_invites_options
   test_guild_identity_colors_voice test_guild_queries test_message_metadata
   test_poll_and_forward`, dazu `py test_encryption.py`. Alle automatischen
   Live-Szenarien: `py tools/live_test/run.py`. Cogs beider Bots vor und nach
   der Änderung: `py tools/cog_import_check.py <Bot-Ordner> [<Klon>]`
   (Soll 05.12.2026: ELYX 21/23 – die 2 Fehler sind `ignore_pillow` im Bot –,
   CoC 27/27).
3. **Discord-Neuerung umgesetzt?** Zeile in `docs/extras/discord-api-changes.md`
   nachziehen.
4. **Ausliefern** nach `/sync-lib` (pushen ohne `-q`, danach gegenprüfen).

REST-Schreibtests müssen bis zum JSON-Body des echten `HTTPClient` reichen:
Ein Mock oberhalb von `edit_role` übersah, dass dessen Filter `colors`
verwarf. Discord bestätigte den PATCH trotzdem; erst der GET zeigte,
dass die Farbe unverändert war.
