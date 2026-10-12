# coding=utf-8
"""Regression test of the whole palm-detection pipeline.

Runs the Processing algorithm end to end on the reference orthomosaic (test3.tif)
and compares counts, areas and pixel totals with expected_test3.json. It needs the
isolated environment and the ONNX models already installed (open "Palm
dependencies" once), so it is skipped unless PALMS_TEST_RASTER points to the
reference raster:

    set PALMS_TEST_RASTER=C:\\data\\test3.tif
    python-qgis-ltr.bat -m unittest test.regression.test_pipeline_regression

The raster is distributed with the archived release (see README, "Verify your
installation"); its SHA-256 is checked before running.
"""

import hashlib
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(os.path.dirname(HERE))
RASTER = os.environ.get('PALMS_TEST_RASTER', '')


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def _pixel_counts(path):
    import numpy as np
    from osgeo import gdal
    values, counts = np.unique(gdal.Open(path).ReadAsArray(), return_counts=True)
    return {str(int(v)): int(c) for v, c in zip(values, counts)}


@unittest.skipUnless(RASTER and os.path.exists(RASTER),
                     'PALMS_TEST_RASTER is not set to the reference orthomosaic')
class PipelineRegressionTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, 'expected_test3.json'), encoding='utf-8') as f:
            cls.ref = json.load(f)

        from qgis.core import QgsApplication
        cls.app = QgsApplication([], False)
        cls.app.initQgis()
        sys.path.append(os.path.join(QgsApplication.prefixPath(), 'python', 'plugins'))
        from processing.core.Processing import Processing
        import processing
        Processing.initialize()

        sys.path.insert(0, os.path.dirname(PLUGIN_DIR))
        package = os.path.basename(PLUGIN_DIR)
        module = __import__(package + '.deteccion_de_palmeras_algorithm',
                            fromlist=['DeteccionDePalmerasAlgorithm'])

        cls.out_dir = tempfile.mkdtemp(prefix='palms_regression_')
        params = dict(cls.ref['parameters'])
        params.update({'INPUT_RASTER': RASTER, 'OUTPUT_FOLDER': cls.out_dir})
        cls.result = processing.run(module.DeteccionDePalmerasAlgorithm(), params)

    def test_input_is_the_reference_raster(self):
        self.assertEqual(_sha256(RASTER), self.ref['input']['sha256'])

    def test_counts(self):
        tol = self.ref['tolerance']['count']
        for key in ('NMAURITIA', 'NEUTERPE', 'NOENOCARPUS'):
            self.assertLessEqual(abs(self.result[key] - self.ref['expected'][key]), tol, key)

    def test_area(self):
        expected = self.ref['expected']['AMAURITIA_ha']
        tol = self.ref['tolerance']['area_relative']
        self.assertAlmostEqual(self.result['AMAURITIA'], expected, delta=expected * tol)

    def test_rasters(self):
        tol = self.ref['tolerance']['pixels_relative']
        for output, key in (('OUTPUT_COVERAGE_DETECTED', 'coverage_pixels'),
                            ('OUTPUT_INDIVIDUALS_DETECTED', 'individual_pixels')):
            got = _pixel_counts(self.result[output])
            total = sum(self.ref['expected'][key].values())
            for value, expected in self.ref['expected'][key].items():
                self.assertLessEqual(abs(got.get(value, 0) - expected), total * tol,
                                     '{} value {}'.format(output, value))

    def test_report_matches_attribute_table(self):
        """The summary report and the attribute table must give the same counts."""
        import csv
        with open(self.result['ATRIBUTOS_CSV'], encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))
        with open(self.result['REPORTE_CSV'], encoding='utf-8-sig') as f:
            report = {r['ESPECIE']: int(r['CANTIDAD DE INDIVIDUOS']) for r in csv.DictReader(f)}
        self.assertEqual(report['TOTAL'], len(rows))
        for species in ('Mauritia flexuosa', 'Euterpe precatoria', 'Oenocarpus bataua'):
            self.assertEqual(report[species], sum(1 for r in rows if r['ESPECIE'] == species))
        self.assertTrue(all(r['ESPECIE'] for r in rows), 'polygon without species')


if __name__ == '__main__':
    unittest.main()
