"""Import every cog module of a bot and count the successes.

Usage (from anywhere, not from inside ``discord/``)::

    py tools/cog_import_check.py <bot folder>            # installed library
    py tools/cog_import_check.py <bot folder> <checkout>  # library from this checkout

Expects the cogs in ``<bot folder>/Commandlist/*.py``. Run it before and after a
library change with the same arguments: the counts and the listed failures must
match. A module that fails in both runs is a bot problem, not a library one.
"""
import importlib
import os
import sys
from pathlib import Path

bot = Path(sys.argv[1]).resolve()
if len(sys.argv) > 2:
    sys.path.insert(0, str(Path(sys.argv[2]).resolve()))
os.chdir(bot)
sys.path.insert(0, str(bot))
import discord  # noqa: E402

mods = sorted(p.stem for p in (bot / 'Commandlist').glob('*.py'))
ok, failed = 0, []
for name in mods:
    try:
        importlib.import_module(f'Commandlist.{name}')
        ok += 1
    except Exception as exc:  # count and go on - one broken cog must not hide the others
        failed.append(f'{name}: {type(exc).__name__}: {exc}'[:140])
print(f'{bot.name}: {ok}/{len(mods)}  lib={discord.__file__}')
for line in failed:
    print('   ', line)
