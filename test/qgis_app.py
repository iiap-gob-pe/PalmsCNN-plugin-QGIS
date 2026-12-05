# coding=utf-8
"""One QGIS application and one import of the plugin for all the test modules."""

import importlib
import os
import sys

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_app = None
_processing_ready = False


def get_app():
    """The QgsApplication, created the first time it is asked for."""
    global _app
    from qgis.core import QgsApplication
    if _app is None:
        _app = QgsApplication.instance()
    if _app is None:
        _app = QgsApplication([], False)
        _app.initQgis()
    return _app


def init_processing():
    """Load the Processing framework with the native and GDAL algorithms."""
    global _processing_ready
    app = get_app()
    if not _processing_ready:
        plugins = os.path.join(app.pkgDataPath(), 'python', 'plugins')
        if plugins not in sys.path:
            sys.path.append(plugins)
        from processing.core.Processing import Processing
        Processing.initialize()
        _processing_ready = True
    import processing
    return processing


def plugin_module(name):
    """Import a module of the plugin as part of its package, as QGIS does.

    The modules use relative imports, so the folder that holds the plugin goes
    on sys.path and the plugin folder is the package, whatever it is called.
    """
    get_app()
    parent = os.path.dirname(PLUGIN_DIR)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    return importlib.import_module('{}.{}'.format(os.path.basename(PLUGIN_DIR), name))
