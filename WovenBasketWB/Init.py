"""FreeCAD module initialization for WovenBasketWB."""

import os
import sys


def _ensure_package_import_path():
    module_name = "WovenBasketWB"
    for path in list(sys.path):
        normalized = os.path.normpath(path)
        if os.path.basename(normalized) == module_name:
            parent = os.path.dirname(normalized)
            if parent and parent not in sys.path:
                sys.path.insert(0, parent)
            return


_ensure_package_import_path()
