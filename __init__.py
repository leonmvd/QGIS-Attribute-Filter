def classFactory(iface):
    from .floor_filter_plugin import FloorFilterPlugin
    return FloorFilterPlugin(iface)
