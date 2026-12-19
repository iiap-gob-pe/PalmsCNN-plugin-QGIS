# coding=utf-8
"""The interface language: Spanish with QGIS in Spanish, English otherwise."""

import os
import sys
import unittest

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PLUGIN_DIR not in sys.path:
    sys.path.insert(0, PLUGIN_DIR)

import palms_lang  # noqa: E402
import window_grid  # noqa: E402


class LanguageTest(unittest.TestCase):

    def setUp(self):
        self._saved = os.environ.pop('PALMS_LANG', None)

    def tearDown(self):
        if self._saved is not None:
            os.environ['PALMS_LANG'] = self._saved
        palms_lang.set_language(None)

    def test_text_in_each_language(self):
        palms_lang.set_language('es')
        self.assertEqual(palms_lang.t('Ráster de entrada', 'Input raster'), 'Ráster de entrada')
        palms_lang.set_language('en')
        self.assertEqual(palms_lang.t('Ráster de entrada', 'Input raster'), 'Input raster')

    def test_any_other_language_gives_english(self):
        for code in ('pt_BR', 'fr', 'en_US', ''):
            palms_lang.set_language(code)
            self.assertEqual(palms_lang.language(), 'en', code)
        for code in ('es', 'es_PE', 'ES_es'):
            palms_lang.set_language(code)
            self.assertEqual(palms_lang.language(), 'es', code)

    def test_environment_variable_decides(self):
        os.environ['PALMS_LANG'] = 'es'
        palms_lang.set_language(None)
        self.assertEqual(palms_lang.language(), 'es')
        os.environ['PALMS_LANG'] = 'en'
        palms_lang.set_language(None)
        self.assertEqual(palms_lang.language(), 'en')

    def test_grid_report_has_the_same_lines_in_both_languages(self):
        geo = window_grid.grid_geometry(2000, 1500, 256, 192)
        palms_lang.set_language('es')
        spanish = window_grid.describe_geometry(geo, 2000, 1500)
        palms_lang.set_language('en')
        english = window_grid.describe_geometry(geo, 2000, 1500)
        self.assertEqual(len(spanish), len(english))
        self.assertNotEqual(spanish, english)
        self.assertTrue(english[0].startswith('Raster:'))
        self.assertTrue(spanish[0].startswith('Ráster:'))


if __name__ == '__main__':
    unittest.main()
