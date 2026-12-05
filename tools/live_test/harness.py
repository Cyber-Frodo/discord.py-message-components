"""Live tests of this library against a real Discord test guild.

Runs scenarios with the library **from this checkout** (not the installed
copy), prints one line per scenario and writes ``last_run.json`` next to this
file. Messages the scenarios post are deleted again at the end.

Setup: copy ``.env.example`` to ``.env`` (git-ignored) and fill in
``DISCORD_TOKEN`` and ``TEST_GUILD_ID``. Start from the repository root::

    py tools/live_test/run.py                 # all automatic scenarios
    py tools/live_test/run.py pins rate       # only scenarios whose name contains one of the words
    py tools/live_test/run.py --list

Scenarios marked ``opt_in`` only run when named explicitly. Scenarios that
need a human (opening a modal, clicking) are marked ``interactive`` and also
require explicit selection; they wait for the user to finish the interaction.

Why a script and not unit tests: what breaks in this library is almost always
the contract with Discord (payload shapes, routes, permissions). Only Discord
can confirm that. Offline tests stay useful for parsing logic, but a parser
that is correct against a guessed payload is still wrong.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Awaitable, Callable

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO))  # the checkout, not site-packages

import discord  # noqa: E402  (must come after the sys.path change)

log = logging.getLogger('live_test')
INTERACTIVE_TIMEOUT = 300
TEST_CHANNEL_NAMES = ('lib-tests', 'commands')  # first existing text channel wins


@dataclass
class Result:
    """Outcome of one scenario."""

    name: str
    ok: bool | None          # None = skipped
    detail: str
    seconds: float = 0.0
    data: dict = field(default_factory=dict)


@dataclass
class Scenario:
    """A registered scenario function."""

    name: str
    func: Callable[['Ctx'], Awaitable[Result]]
    interactive: bool = False
    opt_in: bool = False


SCENARIOS: list[Scenario] = []


def scenario(name: str, *, interactive: bool = False, opt_in: bool = False):
    """Register a scenario by name; interactive and opt-in tests are not run by default."""
    def deco(func):
        """Store the callable and return it unchanged."""
        SCENARIOS.append(Scenario(name, func, interactive, opt_in))
        return func
    return deco


class Ctx:
    """Shared state for the scenarios: client, guild, test channel, cleanup list."""

    def __init__(self, client: discord.Client, guild: discord.Guild, channel: discord.TextChannel):
        self.client = client
        self.guild = guild
        self.channel = channel
        self.to_delete: list[discord.Message] = []

    async def send(self, *args, **kwargs) -> discord.Message:
        """Send into the test channel and remember the message for cleanup."""
        msg = await self.channel.send(*args, **kwargs)
        self.to_delete.append(msg)
        return msg


def load_env() -> dict[str, str]:
    """Read ``.env`` next to this file.

    :returns: key/value pairs.
    :raises SystemExit: if the file or a required key is missing.
    """
    path = HERE / '.env'
    if not path.exists():
        raise SystemExit(f'{path} missing -- copy .env.example and fill it in')
    env = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            key, value = line.split('=', 1)
            env[key.strip()] = value.strip()
    for key in ('DISCORD_TOKEN', 'TEST_GUILD_ID'):
        if not env.get(key):
            raise SystemExit(f'{key} missing in {path}')
    return env


async def run_selected(client: discord.Client, guild_id: int, selected: list[Scenario]) -> list[Result]:
    """Run *selected* scenarios one after another and clean up afterwards."""
    guild = client.get_guild(guild_id)
    if guild is None:
        return [Result('setup', False, f'bot is not in guild {guild_id}')]
    channel = next((c for n in TEST_CHANNEL_NAMES for c in guild.text_channels
                    if c.name == n and c.permissions_for(guild.me).send_messages), None)
    if channel is None:
        return [Result('setup', False, f'no writable channel named one of {TEST_CHANNEL_NAMES}')]
    ctx = Ctx(client, guild, channel)
    results = []
    for sc in selected:
        start = time.monotonic()
        try:
            res = await sc.func(ctx)
        except Exception as exc:  # a scenario failing must not stop the others
            res = Result(sc.name, False, f'{type(exc).__name__}: {exc}',
                         data={'traceback': traceback.format_exc(limit=6)})
        res.seconds = round(time.monotonic() - start, 2)
        results.append(res)
        mark = {True: 'OK  ', False: 'FAIL', None: 'SKIP'}[res.ok]
        print(f'{mark} {res.name:<28} {res.seconds:>6.2f}s  {res.detail}', flush=True)
    for msg in ctx.to_delete:
        try:
            await msg.delete()
        except discord.HTTPException as exc:
            log.warning('cleanup: could not delete %s: %s', msg.id, exc)
    return results


def main(argv: list[str]) -> int:
    """Entry point. Returns 0 if no scenario failed."""
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(name)s: %(message)s')
    sys.path.insert(0, str(HERE))
    import scenarios  # noqa: F401  (registers the scenarios via harness.scenario)

    if '--list' in argv:
        for sc in SCENARIOS:
            mode = '  (interactive)' if sc.interactive else ('  (opt-in)' if sc.opt_in else '')
            print(sc.name + mode)
        return 0
    words = [a for a in argv if not a.startswith('-')]
    if words:
        selected = [s for s in SCENARIOS if s.name in words or (
            not s.opt_in and any(w in s.name for w in words)
        )]
    else:
        selected = [s for s in SCENARIOS if not s.interactive and not s.opt_in]
    if not selected:
        print('No scenarios matched. Use --list and pass the full name for opt-in scenarios.', file=sys.stderr)
        return 2

    env = load_env()
    intents = discord.Intents.default()
    intents.members = True
    intents.message_content = True
    client = discord.Client(intents=intents)
    results: list[Result] = []

    @client.event
    async def on_ready():
        nonlocal results
        try:
            results = await run_selected(client, int(env['TEST_GUILD_ID']), selected)
        finally:
            await client.close()

    client.run(env['DISCORD_TOKEN'])
    out = {'library': discord.__file__, 'run_at': time.strftime('%Y-%m-%d %H:%M:%S'),
           'results': [asdict(r) for r in results]}
    (HERE / 'last_run.json').write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str),
                                        encoding='utf-8')
    failed = sum(r.ok is False for r in results)
    print(f'-- {len(results)} scenarios, {failed} failed, written to tools/live_test/last_run.json')
    return 1 if failed else 0

