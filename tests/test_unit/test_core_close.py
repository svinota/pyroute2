import asyncio
import socket
import sys

import pytest

from pyroute2 import IPRoute

pytestmark = pytest.mark.skipif(
    sys.platform != 'linux', reason='Linux-specific IPRoute transport'
)


@pytest.mark.parametrize('use_event_loop', [False, True])
def test_sync_close_drains_transport(use_event_loop):
    # Use a real local datagram transport without needing a netlink socket
    # or privileges to change the host's network configuration.
    loop = asyncio.new_event_loop() if use_event_loop else None
    left, right = socket.socketpair(type=socket.SOCK_DGRAM)
    with left, right:
        try:
            with IPRoute(use_socket=left, use_event_loop=loop) as ipr:
                connection_lost = ipr.asyncore.connection_lost
                actual_loop = ipr.asyncore.event_loop
            assert connection_lost.done()
            assert left.fileno() == -1
            assert actual_loop.is_closed() != use_event_loop
            if use_event_loop:
                assert actual_loop is loop
                ipr.close()  # Repeated close must remain safe.
                loop.run_until_complete(asyncio.sleep(0))
        finally:
            if loop is not None and not loop.is_closed():
                # Also clean up on a regression assertion failure.
                loop.run_until_complete(asyncio.sleep(0))
                loop.close()


def test_sync_close_inside_another_running_loop():
    loop = asyncio.new_event_loop()
    left, right = socket.socketpair(type=socket.SOCK_DGRAM)
    with left, right:
        try:
            ipr = IPRoute(use_socket=left, use_event_loop=loop)
            connection_lost = ipr.asyncore.connection_lost

            async def close():
                ipr.close()

            asyncio.run(close())
            assert not loop.is_closed()
            loop.run_until_complete(asyncio.sleep(0))
            assert connection_lost.done()
            assert left.fileno() == -1
        finally:
            if not loop.is_closed():
                loop.run_until_complete(asyncio.sleep(0))
                loop.close()


def test_sync_close_with_pending_loop_stop():
    loop = asyncio.new_event_loop()
    left, right = socket.socketpair(type=socket.SOCK_DGRAM)
    other_left, other_right = socket.socketpair(type=socket.SOCK_DGRAM)
    with left, right, other_left, other_right:
        try:
            with IPRoute(use_socket=other_left, use_event_loop=loop) as other:
                with IPRoute(use_socket=left, use_event_loop=loop) as ipr:
                    connection_lost = ipr.asyncore.connection_lost
                    loop.call_soon(loop.stop)
                assert connection_lost.done()
                assert left.fileno() == -1
                assert not other.asyncore.connection_lost.done()
                assert not other.asyncore.transport.is_closing()
                other_left.send(b'hello')
                assert other_right.recv(5) == b'hello'
                # The caller can still drive the loop without a stray stop.
                loop.run_until_complete(asyncio.sleep(0))
                assert not loop.is_closed()
        finally:
            if not loop.is_closed():
                # Drain a pending stop and transport callbacks on failure.
                loop.stop()
                loop.run_forever()
                loop.close()
