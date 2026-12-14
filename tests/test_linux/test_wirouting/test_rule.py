import socket
from ipaddress import IPv4Network

import pytest

from pyroute2.wirouting import RuleDoesNotExist, RuleExists, WiRoute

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


async def test_temp_rule(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        async with wiroute.temp_rule(priority=1000, table=100) as rule:
            assert rule.priority == 1000
            assert rule.table == 100
        with pytest.raises(RuleDoesNotExist):
            await wiroute.get_rule_view(priority=1000)


async def test_temp_rule_exists(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.rule("add", table=100, priority=1000)
        with pytest.raises(RuleExists):
            async with wiroute.temp_rule(priority=1000, table=100):
                pass
        rule = await wiroute.get_rule_view(priority=1000)
        assert rule.table == 100


async def test_temp_rule_same_priority(nsname):
    """A rule with the same family and priority but another selector is
    legitimate: temp_rule must accept it and only delete its own.
    """
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.rule("add", table=100, priority=1000)
        async with wiroute.temp_rule(
            priority=1000, table=100, src="10.0.0.0/24"
        ):
            rules = [rule async for rule in wiroute.dump_rules(priority=1000)]
            assert len(rules) == 2
            assert IPv4Network("10.0.0.0/24") in [rule.src for rule in rules]
        rules = [rule async for rule in wiroute.dump_rules(priority=1000)]
        assert len(rules) == 1
        assert rules[0].src is None


async def test_temp_rule_deleted_inside(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        async with wiroute.temp_rule(priority=1000, table=100) as rule:
            await wiroute.rule("del", rule=rule)


async def test_temp_rule_keep_on_error(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        with pytest.raises(RuntimeError):
            async with wiroute.temp_rule(priority=1000, table=100):
                raise RuntimeError()
        assert (await wiroute.get_rule_view(priority=1000)).table == 100


async def test_temp_rule_cleanup_on_error(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        with pytest.raises(RuntimeError):
            async with wiroute.temp_rule(
                priority=1000, table=100, keep_on_error=False
            ):
                raise RuntimeError()
        with pytest.raises(RuleDoesNotExist):
            await wiroute.get_rule_view(priority=1000)


async def test_rule_table_name(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.rule("add", table="main", priority=1000)
        rule = await wiroute.get_rule_view(priority=1000)
        assert rule.table_name == "main"
        assert rule.table == 254


async def test_rule_typed_selectors(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        link = await wiroute.get_link_view(ifname="lo")
        await wiroute.rule(
            "add",
            table=100,
            priority=1000,
            src=IPv4Network("10.0.0.0/24"),
            dst=IPv4Network("192.168.0.0/16"),
            iifname=link,
        )
        rule = await wiroute.get_rule_view(priority=1000)
        assert rule.src == IPv4Network("10.0.0.0/24")
        assert rule.dst == IPv4Network("192.168.0.0/16")
        assert rule.iifname == "lo"

        await wiroute.rule("add", table=100, priority=1001, oifname=link.index)
        assert (await wiroute.get_rule_view(priority=1001)).oifname == "lo"


async def test_rule_view_params(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.link("add", ifname="d0", kind="dummy", state="up")
        await wiroute.rule(
            "add",
            table=100,
            priority=1000,
            src="10.0.0.0/24",
            dst="192.168.0.0/16",
            fwmark=0xA,
            iifname="d0",
            oifname="d0",
            flags=2,
        )
        rule = await wiroute.get_rule_view(priority=1000)
        params = {**rule.params, "priority": 2000}
        assert params["table"] == 100
        assert params["src"] == "10.0.0.0/24"
        assert params["flags"] == 2
        async with wiroute.temp_rule(**params) as copy:
            assert copy.priority == 2000
            assert str(copy).replace("2000:", "1000:", 1) == str(rule)
