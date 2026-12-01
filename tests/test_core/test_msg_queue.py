import struct

import pytest

from pyroute2 import AsyncIPRoute, IPRoute
from pyroute2.netlink import NLMSG_ERROR, NLMSG_NOOP


def queued(ipr):
    return {
        tag: queue.qsize()
        for tag, queue in ipr.msg_queue.queues.items()
        if queue.qsize()
    }


def nlmsg_error(seq, code):
    return struct.pack('IHHIIi', 20, NLMSG_ERROR, 0, seq, 0, code)


@pytest.mark.parametrize(
    'func',
    (
        lambda ipr: ipr.link_lookup(ifname='lo'),
        lambda ipr: ipr.get_links(1),
        lambda ipr: ipr.get_links(),
    ),
)
def test_no_leftover_messages(func):
    with IPRoute() as ipr:
        for _ in range(100):
            func(ipr)
        assert queued(ipr.asyncore) == {}


@pytest.mark.asyncio
async def test_drop_late_ack():
    async with AsyncIPRoute() as ipr:
        await ipr.setup_endpoint()
        ipr.msg_queue.ensure_tag(100)
        # ACK for a pending request
        ipr.enqueue(nlmsg_error(100, 0), None)
        # error for an unknown request
        ipr.enqueue(nlmsg_error(101, -1), None)
        # ACK for an unknown request
        ipr.enqueue(nlmsg_error(102, 0), None)
        # broadcast message
        ipr.enqueue(struct.pack('IHHII', 16, NLMSG_NOOP, 0, 0, 0), None)
        assert queued(ipr) == {0: 2, 100: 1}
