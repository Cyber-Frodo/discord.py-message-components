"""Regression tests for HTTP cleanup after a client-initiated gateway close."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord


class ClientShutdownTests(unittest.TestCase):
    """Run the actual event-loop shutdown with local transport doubles."""

    def test_run_waits_for_close_started_by_event_handler(self) -> None:
        """A gateway read may return before its close handshake completes."""
        loop = asyncio.new_event_loop()
        client = discord.Client(loop=loop)
        closing = asyncio.Event()
        peer_ack = asyncio.Event()
        calls = []

        async def close_gateway(*, code: int) -> None:
            """Record the close code and wait for the simulated peer."""
            calls.append(code)
            closing.set()
            await peer_ack.wait()

        async def close_http() -> None:
            """Record that HTTP cleanup completed after the gateway."""
            calls.append('http')

        async def start(_token: str, _reconnect: bool) -> None:
            """Start a handler that calls close, then simulate the gateway read ending."""
            loop.create_task(client.close())
            await closing.wait()
            loop.call_later(0.01, peer_ack.set)

        client.start = start
        client.ws = SimpleNamespace(open=True, close=close_gateway)
        client.http.close = AsyncMock(side_effect=close_http)
        try:
            client.run('unused', log_handler=None)
        finally:
            if not loop.is_closed():
                loop.close()

        self.assertEqual(calls, [1000, 'http'])
        client.http.close.assert_awaited_once()

    def test_run_closes_when_loop_is_stopped(self) -> None:
        """Simulate the signal handler stopping the loop before shutdown starts."""
        loop = asyncio.new_event_loop()
        client = discord.Client(loop=loop)

        async def start(_token: str, _reconnect: bool) -> None:
            """Stop the loop while the synthetic gateway read is pending."""
            loop.call_soon(loop.stop)
            await loop.create_future()

        client.start = start
        client.ws = SimpleNamespace(open=True, close=AsyncMock())
        client.http.close = AsyncMock()
        try:
            client.run('unused', log_handler=None)
        finally:
            if not loop.is_closed():
                loop.close()

        client.ws.close.assert_awaited_once_with(code=1000)
        client.http.close.assert_awaited_once()
