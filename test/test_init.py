# coding=utf-8
"""Tests QGIS plugin init.

Adapted from the test template of QGIS Plugin Builder
(Tim Sutton, Copyright 2012, Australia Indonesia Facility
for Disaster Reduction), distributed under the GPL.
"""

__author__ = 'Susan Palacios, Rodolfo Cardenas, Stephano Torres, Ximena Tagle'
__date__ = '2021-10-06'
__copyright__ = '(C) 2021-2026 by Susan Palacios, Rodolfo Cardenas, Stephano Torres, Ximena Tagle'
__license__ = 'GPL-3.0-or-later'

import os
import unittest
import logging
import configparser

LOGGER = logging.getLogger('QGIS')


class TestInit(unittest.TestCase):
    """Test that the plugin init is usable for QGIS.

    Based heavily on the validator class by Alessandro
    Passoti available here:

    http://github.com/qgis/qgis-django/blob/master/qgis-app/
             plugins/validator.py

    """

    def test_read_init(self):
        """Test that the plugin __init__ will validate on plugins.qgis.org."""

        # You should update this list according to the latest in
        # https://github.com/qgis/qgis-django/blob/master/qgis-app/
        #        plugins/validator.py

        required_metadata = [
            'name',
            'description',
            'version',
            'qgisMinimumVersion',
            'about',
            'email',
            'author',
            'repository']

        file_path = os.path.abspath(os.path.join(
            os.path.dirname(__file__), os.pardir,
            'metadata.txt'))
        LOGGER.info(file_path)
        metadata = []
        # The changelog holds "%" signs: without this, reading it fails.
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read(file_path)
        message = 'Cannot find a section named "general" in %s' % file_path
        self.assertTrue(parser.has_section('general'), message)
        metadata.extend(parser.items('general'))

        for expectation in required_metadata:
            message = ('Cannot find metadata "%s" in metadata source (%s).' % (
                expectation, file_path))

            self.assertIn(expectation, dict(metadata), message)

    def test_license_file(self):
        """The plugin repository requires a file named LICENSE, with no extension."""
        self.assertTrue(os.path.isfile(os.path.join(
            os.path.dirname(__file__), os.pardir, 'LICENSE')))

if __name__ == '__main__':
    unittest.main()
