# Fork extras — what this fork adds, and how the library fits together

This folder documents **this fork** of
`mccoderpy/discord.py-message-components`: its additions, and — since
2026-12-05 — the whole library's structure. The upstream Sphinx pages one
level up cover the public API class by class.

**Why a separate folder:** upstream docs get overwritten whenever the fork is
synced with its origin. What lives here survives that.

## The pages

| Page | What | Written by |
| --- | --- | --- |
| [architecture.md](architecture.md) | How the modules work together: startup, gateway → `on_*`, interactions and `custom_id` routing, REST and rate limits, voice | hand |
| [module-map.md](module-map.md) | All 95 modules: purpose, size, classes, functions, imports and importers | **generated** |
| [events-and-routes.md](events-and-routes.md) | Every gateway event the library handles and what it dispatches; every REST route | **generated** |
| [discord-api-changes.md](discord-api-changes.md) | Discord API changes since the fork point and what is still missing | hand |
| [components-v2.md](components-v2.md) | Components V2 | hand |
| [modals.md](modals.md) | Modals: `Label`, file upload, radio, checkbox — live-tested | hand |
| [soundboard.md](soundboard.md) | Soundboard sounds, methods and events | hand |
| [voice-dave.md](voice-dave.md) | Voice after Discord's encryption changes (DAVE) | hand |
| [flags-and-enums.md](flags-and-enums.md) | New flags, enums, application emojis | hand |

The two generated pages come from `tools/module_map.py` (AST only, imports
nothing). After changing code:

```bash
py tools/module_map.py            # rewrite
py tools/module_map.py --check    # exit 1 if stale or a module has no purpose
```

A new module without a one-line purpose in the script fails `--check` — on
purpose, so the map cannot silently fall behind.

## Divergence point and size

Measured 2026-12-05 with `git merge-base` (code only, `discord/`):

| | |
| --- | --- |
| Forked from | `upstream/developer`, commit `847d53f` (**2025-04-23**) |
| Upstream since then | **0 commits** — upstream is inactive |
| Own commits | **59** (before the 2026-12-05 work) |
| Own changes in `discord/` | **19 files, +2,106 / −119 lines** |

Earlier figures on this page (39 commits / 1,660 lines on 2026-08-22) could
not be reproduced with any counting method; do not compare against them.

```bash
git fetch upstream
B=$(git merge-base HEAD upstream/developer)
git rev-list --count $B..HEAD
git diff --stat $B -- discord | tail -1
```

## The four areas

| Area | What | Docs |
| --- | --- | --- |
| **Components V2** | 10 new component classes for fully component-driven messages | [components-v2.md](components-v2.md) |
| **Soundboard** | `SoundboardSound`, six guild methods, six HTTP routes, five gateway events | [soundboard.md](soundboard.md) |
| **Voice with DAVE** | Voice send and receive after Discord's encryption changes | [voice-dave.md](voice-dave.md) |
| **Flags and enums** | `is_component_v2`, `has_snapshot`, new message types, application emojis | [flags-and-enums.md](flags-and-enums.md) |

## Where these are actually used

| Addition | Used in |
| --- | --- |
| Components V2 | **CoC bot**: `Clash_King_API.py`, `ignore_ui.py`, `Tickets.py`, `ignore_news.py` |
| Voice / DAVE | nowhere yet — the ELYX bot routes its music through **Lavalink** and never calls `channel.connect()` |
| Soundboard | nowhere yet (only commented-out calls in an ELYX test cog) |

> **The repository is not what Python imports.**
> Installation happens through `pip`, and imports resolve from
> `site-packages`. Editing this checkout changes nothing until it is
> installed:
>
> ```bash
> py -m pip install -U "git+https://github.com/Cyber-Frodo/discord.py-message-components.git@developer-new-features"
> ```
>
> On the Pi, both bots (ELYX and the CoC bot) run on the **global**
> Python 3.11 — there is no venv. One install therefore always
> changes **both** bots. Measured 2026-12-05.

## Known pitfalls

| Issue | Where |
| --- | --- |
| `Seperator` was misspelled — since 2026-12-05 `Separator`, old name kept as alias | [components-v2.md](components-v2.md) |
| A gateway parser that raises stops the whole client (`Client.connect` does not catch e.g. `KeyError`) | [architecture.md](architecture.md#from-the-gateway-to-on_event), [soundboard.md](soundboard.md) |
| `custom_id` patterns use `re.match` — anchor them with `^…$` | [architecture.md](architecture.md#custom_id-routing--the-reason-this-fork-exists) |
| Command sync only with `Client(sync_commands=True)` | [architecture.md](architecture.md#startup-from-run-to-on_ready) |
| Voice needs `davey` — **not installed** on the main PC or the Pi (2026-12-05) | [voice-dave.md](voice-dave.md) |
| Never start Python inside `discord/` — `types/` shadows the stdlib | `CLAUDE.md` |

## Dokumentation strikt bauen

PowerShell, aus dem Wurzelordner des Forks. Der Build läuft aus `docs/`,
weil `conf.py` und der Suchindex Dateien relativ zum Arbeitsordner laden.
Die virtuelle Umgebung und die HTML-Ausgabe bleiben außerhalb des Repos.

```powershell
$docs = Join-Path (Get-Location).Path 'docs'
$build = Join-Path ([System.IO.Path]::GetTempPath()) ('discord-lib-docs-' + [guid]::NewGuid().ToString('N'))
py -m venv "$build/env"
if ($LASTEXITCODE -ne 0) { throw 'Dokumentationsumgebung konnte nicht erstellt werden.' }
$python = "$build/env/Scripts/python.exe"
& $python -m pip install -r "$docs/requirements.txt"
if ($LASTEXITCODE -ne 0) { throw 'Dokumentationsabhängigkeiten konnten nicht installiert werden.' }
Push-Location -LiteralPath $docs
try {
    & $python -m sphinx -E -W -b html $docs "$build/html"
    if ($LASTEXITCODE -ne 0) { throw 'Sphinx-Build fehlgeschlagen.' }
    if (-not (Test-Path -LiteralPath "$build/html/index.html")) { throw 'HTML-Ausgabe fehlt.' }
} finally {
    Pop-Location
}
```

`-E` erzwingt einen frischen Build und `-W` behandelt Warnungen als Fehler.
Ein erfolgreicher Build muss die HTML-Einstiegsseite erzeugen.
