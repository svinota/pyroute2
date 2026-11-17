import socket
from ipaddress import IPv4Network

import pytest

from pyroute2.wirouting import RuleDoesNotExist, WiRoute

pytestmark = [pytest.mark.asyncio]


async def test_dump_rules():
    async with WiRoute() as wiroute:
        rules = [
            rule async for rule in wiroute.dump_rules(family=socket.AF_INET)
        ]
        assert rules
        assert all(rule.family == socket.AF_INET for rule in rules)


async def test_priority_zero_rule():
    async with WiRoute() as wiroute:
        rule = await wiroute.get_rule_view(family=socket.AF_INET, priority=0)
        assert rule.priority == 0
        assert rule.table_name == "local"


async def test_get_rule_view(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.rule("add", table=100, priority=1000)
        rule = await wiroute.get_rule_view(priority=1000)
        assert rule.priority == 1000
        assert rule.table == 100
        assert rule.action_name == "to_tbl"
        assert str(rule) == f"1000: from all lookup {rule.table_name}"

        priorities = [
            rule.priority
            async for rule in wiroute.dump_rules(
                priority=lambda x: 1000 <= x < 2000
            )
        ]
        assert priorities == [1000]

        await wiroute.rule("del", rule=rule)
        with pytest.raises(RuleDoesNotExist):
            await wiroute.get_rule_view(priority=1000)


async def test_rule_does_not_exist(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        with pytest.raises(RuleDoesNotExist):
            await wiroute.rule("del", family=socket.AF_INET, priority=9999)


async def test_rule_view_update(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.rule("add", table=100, priority=1000)
        rule = await wiroute.get_rule_view(priority=1000)
        await wiroute.rule("del", rule=rule)
        await wiroute.rule("add", table=200, priority=1000)
        assert (await rule.update(wiroute)).table == 200


async def test_rule_view_selectors(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.rule(
            "add",
            table=100,
            priority=1000,
            src="10.0.0.0/24",
            dst="192.168.0.0/16",
            fwmark=0xA,
            iifname="lo",
            oifname="lo",
            flags=2,
        )
        rule = await wiroute.get_rule_view(priority=1000)
        assert rule.src == IPv4Network("10.0.0.0/24")
        assert rule.dst == IPv4Network("192.168.0.0/16")
        assert rule.fwmark == 0xA
        assert rule.iifname == "lo"
        assert rule.oifname == "lo"
        assert rule.is_inverted
        assert str(rule) == (
            "1000: not from 10.0.0.0/24 to 192.168.0.0/16"
            f" fwmark 0xa iif lo oif lo lookup {rule.table_name}"
        )
