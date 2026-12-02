"""Resolve all verified PE statement addresses of one Dew breakpoint."""

import lldb


class Resolver:
    def __init__(self, breakpoint, arguments):
        self.breakpoint = breakpoint
        self.identity = arguments.GetValueForKey("module").GetStringValue(128)
        addresses = arguments.GetValueForKey("addresses")
        self.addresses = tuple(addresses.GetItemAtIndex(index).GetIntegerValue()
                               for index in range(addresses.GetSize()))

    def __callback__(self, context):
        module = context.GetModule()
        if module.GetUUIDString() != self.identity:
            return
        for item in self.addresses:
            address = module.ResolveFileAddress(item)
            if address.IsValid():
                self.breakpoint.AddLocation(address)

    def __get_depth__(self):
        return lldb.eSearchDepthModule
