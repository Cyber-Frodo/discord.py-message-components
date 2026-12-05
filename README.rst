discord.py-message-components — personal fork
=============================================

Fork of `mccoderpy/discord.py-message-components <https://github.com/mccoderpy/discord.py-message-components>`_
with additional features. This file documents **only** what differs here —
everything else is covered by the `upstream documentation
<https://discordpy-message-components.readthedocs.io/en/developer/>`_.

.. warning::

    **Do not install from upstream.** The command in the upstream README

    .. code:: sh

        py -m pip install -U git+https://github.com/mccoderpy/discord.py-message-components.git@developer

    installs the original version and therefore **removes every addition made
    in this fork** — Components V2, Soundboard, DAVE. Bots relying on those
    break with ``AttributeError``.

    That is not hypothetical. On 2026-08-22 the main workstation had exactly
    that state, verified with ``hasattr(discord, 'ContainerV2') -> False``.

Installation
------------

.. code:: sh

    # Windows
    py -m pip install -U "git+https://github.com/Cyber-Frodo/discord.py-message-components.git@developer-new-features"

    # Linux / Raspberry Pi
    python3 -m pip install -U "git+https://github.com/Cyber-Frodo/discord.py-message-components.git@developer-new-features"

With voice support (see ``docs/extras/voice-dave.md``):

.. code:: sh

    py -m pip install -U "discord.py-message-components[voice] @ git+https://github.com/Cyber-Frodo/discord.py-message-components.git@developer-new-features"

The ``voice`` extra pulls ``PyNaCl>=1.5.0,<1.6`` and ``davey>=0.1.6``. Both
bounds are mandatory: Discord has required DAVE encryption since
**2026-03-02**, and ``nacl.secret.Aead`` only exists from PyNaCl 1.5.0
onward.

.. note::

    This library overrides ``import discord``. Remove a previously installed
    ``discord.py`` first:

    .. code:: sh

        py -m pip uninstall discord.py

What this fork adds
-------------------

Basis: ``upstream/developer`` (``847d53f``, 2025-04-23).
Die aktuelle Inventur steht in der
`generierten Modulkarte <docs/extras/module-map.md>`_.

.. list-table::
   :header-rows: 1

   * - Bereich
     - Funktionsumfang
   * - `Components V2 <docs/extras/components-v2.md>`_
     - ``ContainerV2``, ``Section``, ``TextDisplay``, ``Thumbnail``,
       ``MediaGallery``, ``FileV2``, ``Separator`` und ``Modal``.
   * - `Soundboard <docs/extras/soundboard.md>`_
     - ``SoundboardSound`` und sechs ``Guild``-Methoden, automatisches
       Kürzen auf 5 s / 512 KB.
   * - `Voice mit DAVE <docs/extras/voice-dave.md>`_
     - ``aead_xchacha20_poly1305_rtpsize``, MLS über ``davey`` und
       Voice-Gateway v8. Live-Empfang noch nicht belegt.
   * - `Flags und Enums <docs/extras/flags-and-enums.md>`_
     - ``is_component_v2``, ``has_snapshot``, Nachrichtentypen
       und Anwendungs-Emojis.

Full details: `docs/extras/README.md <docs/extras/README.md>`_

Two pitfalls up front
---------------------

.. warning::

    **1. ``Separator`` ist der Klassenname.** ``Seperator`` bleibt
    als Alias für bestehenden Bot-Code erhalten.

    **2. Soundboard-Uploads brauchen ``pydub`` und ffmpeg.** Der normale
    Bibliotheksimport und reine Soundboard-Abfragen benötigen sie nicht.

Branches
--------

- ``developer-new-features``: aktueller Zweig inklusive Voice/DAVE.
- ``dave-support``: historischer Voice-Entwicklungszweig; nicht installieren.

Examples
--------

See the `examples <examples>`_ folder and the `upstream documentation
<https://discordpy-message-components.readthedocs.io/en/developer/>`_.

For the **additions** of this fork, complete examples live in
``docs/extras/`` — including a Components V2 layout taken from production
code.

Credits and license
-------------------

This fork is based on
`mccoderpy/discord.py-message-components <https://github.com/mccoderpy/discord.py-message-components>`_,
which itself builds on `discord.py <https://github.com/Rapptz/discord.py>`_
by Rapptz. License unchanged: **MIT** (see ``LICENSE``).

Bug reports about the **upstream project** belong there, not here:
`upstream issues <https://github.com/mccoderpy/discord.py-message-components/issues>`_
· `support server <https://discord.gg/sb69muSqsg>`_
