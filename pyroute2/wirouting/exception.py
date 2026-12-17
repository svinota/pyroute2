"""
Exceptions used by the wirouting subpackage
"""

import errno
from typing import Dict, Type

from pyroute2.netlink.exceptions import NetlinkError
from pyroute2.netlink.rtnl import (
    RTM_DELROUTE,
    RTM_DELRULE,
    RTM_GETLINK,
    RTM_NEWLINK,
    RTM_NEWLINKPROP,
    RTM_NEWROUTE,
    RTM_NEWRULE,
    RTM_SETLINK,
)


class InterfaceDoesNotExist(NetlinkError):
    """Requested interface does not exist"""


class InterfaceExists(NetlinkError):
    """Creation failed since interface already exists"""


class NotPhyDevice(NetlinkError):
    """Device is not a physical interface"""


class InterfaceLevel3(NetlinkError):
    """Interface is level3 (ip) and not layer 2"""


class RuleDoesNotExist(NetlinkError):
    """Requested rule does not exist"""


class RuleExists(NetlinkError):
    """Creation failed since rule already exists"""


class RouteDoesNotExist(NetlinkError):
    """Requested route does not exist"""


class RouteExists(NetlinkError):
    """Creation failed since route already exists"""


exception_map: Dict[int, Dict[int, Type[Exception]]] = {
    RTM_NEWLINK: {
        errno.EEXIST: InterfaceExists,
        errno.ENODEV: InterfaceDoesNotExist,
    },
    RTM_NEWLINKPROP: {errno.ENODEV: InterfaceDoesNotExist},
    RTM_GETLINK: {errno.ENODEV: InterfaceDoesNotExist},
    RTM_SETLINK: {
        errno.EEXIST: InterfaceExists,
        errno.ENODEV: InterfaceDoesNotExist,
    },
    RTM_NEWROUTE: {errno.EEXIST: RouteExists},
    RTM_DELROUTE: {errno.ESRCH: RouteDoesNotExist},
    RTM_NEWRULE: {errno.EEXIST: RuleExists},
    RTM_DELRULE: {errno.ENOENT: RuleDoesNotExist},
}


def exception_factory(err, msg):
    try:
        return exception_map[msg.orig_type][err.code](*err.args)
    except LookupError:
        return err
