# coding=utf-8
"""Regression tests of the whole palm-detection pipeline on real imagery.

Each case runs the Processing algorithm end to end, with the published ONNX
models, and compares counts, areas and pixel totals with stored expected values.

* ExampleRegressionTest uses example/loreto/orthomosaic.tif, which is in the
  repository, and expected_example_loreto.json. It is the same check the manual
  describes under "Verify your installation". MadreDeDiosRegressionTest and
  UcayaliRegressionTest do the same on the other two example crops.
* ReferenceRegressionTest uses the larger reference orthomosaic test3.tif and
  expected_test3.json. The raster is distributed with the archived release, so
  the case is skipped unless PALMS_TEST_RASTER points to it:

      set PALMS_TEST_RASTER=C:\\data\\test3.tif

Both need the isolated environment and the models ("Palm dependencies" creates
them in trained_models/ of the plugin folder) and are skipped without them. To
use the ones of an installed copy of the plugin from a source checkout:

    set PALMS_ENV_DIR=<installed_plugin_dir>\\trained_models
    python-qgis-ltr.bat -m unittest -v test.regression.test_pipeline_regression
"""

import hashlib
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(os.path.dirname(HERE))
EXAMPLE_RASTER = os.path.join(PLUGIN_DIR, 'example', 'loreto', 'orthomosaic.tif')
REFERENCE_RASTER = os.environ.get('PALMS_TEST_RASTER', '')

SPECIES = (('NMAURITIA', 'AMAURITIA', 'Mauritia flexuosa'),
           ('NEUTERPE', 'AEUTERPE', 'Euterpe precatoria'),
           ('NOENOCARPUS', 'AOENOCARPUS', 'Oenocarpus bataua'))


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


class _PipelineRegression(object):
    """The checks. A subclass gives the raster and the file of expected values."""

    raster = ''
    expected_file = ''

    @classmethod
    def setUpClass(cls):
        if not (cls.raster and os.path.exists(cls.raster)):
            raise unittest.SkipTest('raster not found: {!r}'.format(cls.raster))

        from ..qgis_app import init_processing, plugin_module
        processing = init_processing()
        env = plugin_module('_env_core').EnvCore(plugin_name='deteccion_de_palmeras_env')
        if not (env.venv_exists() and env.models_ready()):
            raise unittest.SkipTest(
                'The isolated environment or the models were not found in {}. Create '
                'them with "Palm dependencies" or set PALMS_ENV_DIR.'.format(env.venv_path))

        with open(os.path.join(HERE, cls.expected_file), encoding='utf-8') as f:
            cls.ref = json.load(f)
        module = plugin_module('deteccion_de_palmeras_algorithm')

        cls.out_dir = tempfile.mkdtemp(prefix='palms_regression_')
        params = dict(cls.ref['parameters'])
        params.update({'INPUT_RASTER': cls.raster, 'OUTPUT_FOLDER': cls.out_dir})
        cls.result = processing.run(module.DeteccionDePalmerasAlgorithm(), params)

    def test_input_is_the_reference_raster(self):
        self.assertEqual(_sha256(self.raster), self.ref['input']['sha256'])

    def test_counts(self):
        tol = self.ref['tolerance']['count']
        for key, _, _ in SPECIES:
            self.assertLessEqual(abs(self.result[key] - self.ref['expected'][key]), tol, key)

    def test_area(self):
        tol = self.ref['tolerance']['area_relative']
        for _, key, _ in SPECIES:
            expected = self.ref['expected'].get(key + '_ha')
            if expected:
                self.assertAlmostEqual(self.result[key], expected, delta=expected * tol, msg=key)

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
        for _, _, species in SPECIES:
            self.assertEqual(report[species], sum(1 for r in rows if r['ESPECIE'] == species))
        self.assertTrue(all(r['ESPECIE'] for r in rows), 'polygon without species')


class ExampleRegressionTest(_PipelineRegression, unittest.TestCase):
    raster = EXAMPLE_RASTER
    expected_file = 'expected_example_loreto.json'


class MadreDeDiosRegressionTest(_PipelineRegression, unittest.TestCase):
    raster = os.path.join(PLUGIN_DIR, 'example', 'madre_de_dios', 'orthomosaic.tif')
    expected_file = 'expected_example_madre_de_dios.json'


class UcayaliRegressionTest(_PipelineRegression, unittest.TestCase):
    raster = os.path.join(PLUGIN_DIR, 'example', 'ucayali', 'orthomosaic.tif')
    expected_file = 'expected_example_ucayali.json'


class ReferenceRegressionTest(_PipelineRegression, unittest.TestCase):
    raster = REFERENCE_RASTER
    expected_file = 'expected_test3.json'


if __name__ == '__main__':
    unittest.main()
