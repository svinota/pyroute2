"""ip-rule part of WiRoute()."""

import errno
import socket
from collections.abc import AsyncGenerator
from functools import cached_property
from ipaddress import IPv4Network, IPv6Network, ip_network

from pyroute2.iproute.linux import AsyncIPRoute
from pyroute2.netlink.rt_files import RtDsfieldFile, RtProtosFile, RtTablesFile
from pyroute2.netlink.rtnl import rtprotos
from pyroute2.netlink.rtnl.fibmsg import (
    FR_ACT_GOTO,
    FR_ACT_NOP,
    FR_ACT_TO_TBL,
    FR_ACT_UNSPEC,
    FR_ACT_VALUES,
)
from pyroute2.wirouting.exception import RuleDoesNotExist
from pyroute2.wirouting.tools import Cacheable

FIB_RULE_INVERT = 0x00000002
UINT32_MAX = 0xFFFFFFFF

IP_PROTO_NAMES = {
    getattr(socket, name): name.removeprefix("IPPROTO_").lower()
    for name in dir(socket)
    if name.startswith("IPPROTO_")
}


class RuleView(Cacheable):
    """Class used to interpret netlink message of IPRoute.rule("dump", ...)"""

    def __init__(self, nlmsg):
        self.nlmsg = nlmsg
        super().__init__()

    async def update(self, wiroute) -> "RuleView":
        """Clear cache and update nlmsg"""
        self.clear_cache()
        self.nlmsg = (
            await wiroute.get_rule_view(
                family=self.family, priority=self.priority
            )
        ).nlmsg
        return self

    @property
    def family(self) -> int:
        return self.nlmsg["family"]

    @property
    def priority(self) -> int:
        """Priority (pref) of the rule, 0 for the local table rule"""
        return self.nlmsg.get_attr("FRA_PRIORITY", 0)

    @property
    def table(self) -> int:
        return self.nlmsg.get_attr("FRA_TABLE", self.nlmsg["table"])

    @cached_property
    def table_name(self) -> str | int:
        name = RtTablesFile().get_rt_name(self.table)
        return self.table if name is None else name

    @property
    def action(self) -> int:
        return self.nlmsg["action"]

    @cached_property
    def action_name(self) -> str:
        return (
            FR_ACT_VALUES.get(self.action, str(self.action))
            .removeprefix("FR_ACT_")
            .lower()
        )

    @property
    def is_inverted(self) -> bool:
        """Return True if the rule is a "not" rule"""
        return bool(self.nlmsg["flags"] & FIB_RULE_INVERT)

    @cached_property
    def src(self) -> IPv4Network | IPv6Network | None:
        if (ip := self.nlmsg.get_attr("FRA_SRC")) is None:
            return None
        return ip_network(f"{ip}/{self.nlmsg['src_len']}", strict=False)

    @property
    def source(self) -> IPv4Network | IPv6Network | None:
        return self.src

    @cached_property
    def dst(self) -> IPv4Network | IPv6Network | None:
        if (ip := self.nlmsg.get_attr("FRA_DST")) is None:
            return None
        return ip_network(f"{ip}/{self.nlmsg['dst_len']}", strict=False)

    @property
    def tos(self) -> int:
        return self.nlmsg["tos"]

    @cached_property
    def tos_name(self) -> str:
        name = RtDsfieldFile().get_rt_name(self.tos)
        return name if isinstance(name, str) else hex(self.tos)

    @property
    def fwmark(self) -> int | None:
        return self.nlmsg.get_attr("FRA_FWMARK")

    @property
    def fwmask(self) -> int | None:
        return self.nlmsg.get_attr("FRA_FWMASK")

    @property
    def iifname(self) -> str | None:
        return self.nlmsg.get_attr("FRA_IIFNAME")

    @property
    def oifname(self) -> str | None:
        return self.nlmsg.get_attr("FRA_OIFNAME")

    @property
    def l3mdev(self) -> bool:
        return bool(self.nlmsg.get_attr("FRA_L3MDEV"))

    @property
    def uid_range(self) -> str | None:
        return self.nlmsg.get_attr("FRA_UID_RANGE")

    @property
    def ip_proto(self) -> int | None:
        return self.nlmsg.get_attr("FRA_IP_PROTO")

    @cached_property
    def ip_proto_name(self) -> str | None:
        if self.ip_proto is None:
            return None
        return IP_PROTO_NAMES.get(self.ip_proto, str(self.ip_proto))

    @property
    def sport_range(self) -> str | None:
        return self.nlmsg.get_attr("FRA_SPORT_RANGE")

    @property
    def dport_range(self) -> str | None:
        return self.nlmsg.get_attr("FRA_DPORT_RANGE")

    @property
    def tun_id(self) -> int | None:
        return self.nlmsg.get_attr("FRA_TUN_ID")

    @property
    def realms(self) -> tuple[int, int] | None:
        """Return (from_realm, to_realm) or None"""
        if (flow := self.nlmsg.get_attr("FRA_FLOW")) is None:
            return None
        return flow >> 16, flow & 0xFFFF

    @property
    def goto(self) -> int | None:
        return self.nlmsg.get_attr("FRA_GOTO")

    @property
    def suppress_prefixlen(self) -> int | None:
        """Return the suppressed prefix length, None if not suppressed"""
        if (plen := self.nlmsg.get_attr("FRA_SUPPRESS_PREFIXLEN")) is None:
            return None
        return None if plen == UINT32_MAX else plen

    @property
    def suppress_ifgroup(self) -> int | None:
        """Return the suppressed interface group, None if not suppressed"""
        if (group := self.nlmsg.get_attr("FRA_SUPPRESS_IFGROUP")) is None:
            return None
        return None if group == UINT32_MAX else group

    @property
    def protocol(self) -> int | None:
        """Return the protocol which installed the rule"""
        return self.nlmsg.get_attr("FRA_PROTOCOL")

    @cached_property
    def protocol_name(self) -> str | int | None:
        if self.protocol is None:
            return None
        return RtProtosFile().get_rt_name(self.protocol)

    def __str__(self):
        s = f"{self.priority}:"
        if self.is_inverted:
            s += " not"
        if self.src is not None:
            s += f" from {self.src}"
        elif self.nlmsg["src_len"]:
            s += f" from 0/{self.nlmsg['src_len']}"
        else:
            s += " from all"
        if self.dst is not None:
            s += f" to {self.dst}"
        elif self.nlmsg["dst_len"]:
            s += f" to 0/{self.nlmsg['dst_len']}"
        if self.tos:
            s += f" tos {self.tos_name}"
        if self.fwmark is not None or self.fwmask is not None:
            s += f" fwmark {hex(self.fwmark or 0)}"
            if self.fwmask is not None and self.fwmask != UINT32_MAX:
                s += f"/{hex(self.fwmask)}"
        if self.iifname:
            s += f" iif {self.iifname}"
        if self.oifname:
            s += f" oif {self.oifname}"
        if self.l3mdev:
            s += " lookup [l3mdev-table]"
        if self.uid_range:
            s += f" uidrange {self.uid_range}"
        if self.ip_proto is not None:
            s += f" ipproto {self.ip_proto_name}"
        if self.sport_range:
            s += f" sport {self.sport_range}"
        if self.dport_range:
            s += f" dport {self.dport_range}"
        if self.tun_id is not None:
            s += f" tun_id {self.tun_id}"
        if self.action == FR_ACT_TO_TBL and self.table:
            s += f" lookup {self.table_name}"
            if self.suppress_prefixlen is not None:
                s += f" suppress_prefixlength {self.suppress_prefixlen}"
            if self.suppress_ifgroup is not None:
                s += f" suppress_ifgroup {self.suppress_ifgroup}"
        if self.realms is not None:
            from_realm, to_realm = self.realms
            if from_realm:
                s += f" realms {from_realm}/{to_realm}"
            else:
                s += f" realms {to_realm}"
        if self.action == FR_ACT_GOTO:
            s += (
                f" goto {self.goto}" if self.goto is not None else " goto none"
            )
        elif self.action == FR_ACT_NOP:
            s += " nop"
        elif self.action not in (FR_ACT_TO_TBL, FR_ACT_UNSPEC):
            s += f" {self.action_name}"
        if self.protocol and self.protocol != rtprotos["RTPROT_KERNEL"]:
            s += f" proto {self.protocol_name}"
        return s

    def __repr__(self):
        return f"Rule ({self})"


class WiRouteRule(AsyncIPRoute):
    """ip-rule part of WiRoute()."""

    async def dump_rules(self, **matches) -> AsyncGenerator[RuleView]:
        """Iter rules and create RuleView on each iteration.

        The ``priority`` match is applied here instead of being passed to
        the kernel, so that the priority 0 rule (local table) can be
        selected. It accepts an int or a callable, as other matches do.
        """
        priority = matches.pop("priority", None)
        async for nlmsg in await self.rule("dump", **matches):
            rule = RuleView(nlmsg)
            if priority is not None:
                if callable(priority):
                    if not priority(rule.priority):
                        continue
                elif priority != rule.priority:
                    continue
            yield rule

    async def get_rule_view(self, **matches) -> RuleView:
        """Return the first rule found by dump_rules()

        Raise RuleDoesNotExist if no rule matches.
        """
        async for rule in self.dump_rules(**matches):
            return rule
        raise RuleDoesNotExist(errno.ENOENT, f"{matches}")

    async def rule(self, *args, rule: RuleView | None = None, **kwargs):
        """Override rule() method to allow RuleView objects"""
        if rule is not None:
            kwargs.setdefault("family", rule.family)
            kwargs.setdefault("priority", rule.priority)
        return await super().rule(*args, **kwargs)
