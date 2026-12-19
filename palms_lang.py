# -*- coding: utf-8 -*-
"""Language of the interface and of the log: Spanish or English.

The plugin shows Spanish when QGIS runs in Spanish and English in any other
language. The isolated process that runs the models has no QGIS, so the plugin
passes it the language in the PALMS_LANG environment variable; the same variable
forces a language anywhere (PALMS_LANG=es or PALMS_LANG=en).

Every text of the interface is written once, in both languages, where it is
used: t("Ráster de entrada", "Input raster").
"""
import os

_language = None


def _from_qgis():
    try:
        from qgis.core import QgsApplication
        return QgsApplication.locale() or ""
    except Exception:  # no QGIS in this process, or too early to ask
        return ""


def language():
    """'es' or 'en'. Decided once per process."""
    global _language
    if _language is None:
        code = os.environ.get("PALMS_LANG", "").strip() or _from_qgis()
        _language = "es" if code.lower().startswith("es") else "en"
    return _language


def set_language(code):
    """Force the language ('es' or 'en'), or decide again with None. For tests."""
    global _language
    _language = None if code is None else ("es" if str(code).lower().startswith("es") else "en")


def t(spanish, english):
    """The text in the language of the interface."""
    return spanish if language() == "es" else english
