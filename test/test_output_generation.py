# coding=utf-8
"""Tests of the output-generation workflow (palmerasqgis_algo) and of the checks
the algorithm makes on the input raster.

They run in the Python of QGIS and need neither the models nor the isolated
environment: the two rasters the models would write are built here, with known
crowns, and the vector layers, the attribute table and the summary report are
produced from them by the same functions the Processing algorithm calls.

    python-qgis-ltr.bat -m unittest -v test.test_output_generation
"""

import csv
import os
import shutil
import tempfile
import unittest

import numpy as np
from osgeo import gdal

from . import synthetic
from .qgis_app import init_processing, plugin_module

SPECIES = {1: 'Mauritia flexuosa', 2: 'Euterpe precatoria', 3: 'Oenocarpus bataua'}
FIELDS = ['ID', 'CLASE', 'ESPECIE', 'ÁREA(m2)', 'UTM(ESTE)', 'UTM(NORTE)']
PIXEL_AREA = synthetic.PIXEL_SIZE ** 2

# Crowns of the individuals raster: (class, first row, first column, side in px).
SQUARES = [
    (1, 20, 20, 50), (1, 20, 120, 50), (1, 120, 20, 50),
    (2, 120, 120, 30), (2, 120, 200, 30),
    (3, 220, 20, 40),
]
# A fourth Mauritia crown made of two squares that touch only at one corner.
DIAGONAL = [(220, 120, 25), (245, 145, 25)]
EXPECTED_COUNTS = {1: 4, 2: 2, 3: 1}
SHAPE = (300, 300)


def individuals_array():
    codes = {1: 15, 2: 25, 3: 35}
    data = np.zeros(SHAPE, dtype=np.float32)
    for cls, row, col, side in SQUARES:
        data[row:row + side, col:col + side] = codes[cls]
    for row, col, side in DIAGONAL:
        data[row:row + side, col:col + side] = codes[1]
    return data


def coverage_array():
    """Coverage is wider than the crowns: one patch per species."""
    data = np.zeros(SHAPE, dtype=np.uint8)
    data[10:180, 10:180] = 1
    data[110:160, 110:240] = 2
    data[210:270, 10:70] = 3
    return data


class OutputGenerationTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_processing()
        count = plugin_module('palmerasqgis_algo.palmeras_qgis_count')
        clas = plugin_module('palmerasqgis_algo.palmeras_qgis_clas')

        cls.tmp = tempfile.mkdtemp(prefix='palms_outputs_')
        # A dot in a folder name used to truncate every output path.
        cls.out_dir = os.path.join(cls.tmp, 'flight_v1.2')
        os.makedirs(cls.out_dir)
        cls.individuals = os.path.join(cls.out_dir, 'detected_individuals.tif')
        cls.coverage = os.path.join(cls.out_dir, 'detected_coverage.tif')
        synthetic.write_raster(cls.individuals, individuals_array(), gdal.GDT_Float32, nodata=0)
        synthetic.write_raster(cls.coverage, coverage_array(), gdal.GDT_Byte, nodata=0)

        (cls.n1, cls.n2, cls.n3, cls.polygons, cls.centroids,
         cls.attributes_csv) = count.apply_toolsqgis(cls.individuals, cls.coverage, 0, 0, 0)
        (cls.ha1, cls.ha2, cls.ha3, cls.report_csv) = clas.apply_toolsqgis(
            cls.individuals, cls.coverage, cls.n1, cls.n2, cls.n3)

        from qgis.core import QgsVectorLayer
        layer = QgsVectorLayer(cls.polygons, 'polygons', 'ogr')
        cls.field_names = [f.name() for f in layer.fields()]
        cls.crowns = [dict(zip(cls.field_names, f.attributes())) for f in layer.getFeatures()]
        cls.crs = layer.crs().authid()
        del layer
        layer = QgsVectorLayer(cls.centroids, 'centroids', 'ogr')
        cls.centroid_points = [(f.geometry().asPoint().x(), f.geometry().asPoint().y())
                               for f in layer.getFeatures()]
        del layer
        with open(cls.attributes_csv, encoding='utf-8-sig') as f:
            cls.csv_rows = list(csv.DictReader(f))
        with open(cls.report_csv, encoding='utf-8-sig') as f:
            cls.report_rows = list(csv.DictReader(f))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_outputs_are_written_next_to_the_rasters(self):
        expected = {
            self.polygons: 'detected_individuals_polygons.shp',
            self.centroids: 'detected_individuals_centroids.shp',
            self.attributes_csv: 'detected_individuals_attributes.csv',
            self.report_csv: 'detected_individuals_report.csv',
        }
        for path, name in expected.items():
            self.assertEqual(os.path.dirname(path), self.out_dir)
            self.assertEqual(os.path.basename(path), name)
            self.assertTrue(os.path.exists(path), path)
        self.assertTrue(os.path.exists(
            os.path.join(self.out_dir, 'detected_coverage_polygons.shp')))

    def test_counts_are_the_number_of_crowns(self):
        self.assertEqual((self.n1, self.n2, self.n3),
                         (EXPECTED_COUNTS[1], EXPECTED_COUNTS[2], EXPECTED_COUNTS[3]))

    def test_crown_touching_only_diagonally_is_one_polygon(self):
        # With GDAL's default 4-connectivity it became two polygons, and the
        # attribute table had more rows than the count of the model.
        side = DIAGONAL[0][2]
        expected = 2 * side * side * PIXEL_AREA
        matches = [c for c in self.crowns if abs(c['ÁREA(m2)'] - expected) < 1e-6]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['CLASE'], 1)

    def test_polygon_layer_has_the_documented_fields(self):
        self.assertEqual(self.field_names, FIELDS)
        self.assertEqual(self.crs, 'EPSG:{}'.format(synthetic.EPSG_UTM))

    def test_every_crown_has_number_class_and_species(self):
        self.assertEqual(len(self.crowns), sum(EXPECTED_COUNTS.values()))
        self.assertEqual(sorted(c['ID'] for c in self.crowns),
                         list(range(1, len(self.crowns) + 1)))
        for crown in self.crowns:
            self.assertIn(crown['CLASE'], SPECIES)
            self.assertEqual(crown['ESPECIE'], SPECIES[crown['CLASE']])

    def test_area_is_in_square_metres(self):
        got = sorted(round(c['ÁREA(m2)'], 6) for c in self.crowns)
        expected = [side * side * PIXEL_AREA for _cls, _row, _col, side in SQUARES]
        expected.append(2 * DIAGONAL[0][2] ** 2 * PIXEL_AREA)
        self.assertEqual(got, sorted(round(a, 6) for a in expected))

    def test_coordinates_are_the_crown_centre_in_the_raster_crs(self):
        got = sorted((round(c['UTM(ESTE)'], 3), round(c['UTM(NORTE)'], 3))
                     for c in self.crowns if c['CLASE'] != 1 or c['ÁREA(m2)'] < 4.5)
        expected = []
        for _cls, row, col, side in SQUARES:
            expected.append((
                round(synthetic.ORIGIN_X + (col + side / 2.0) * synthetic.PIXEL_SIZE, 3),
                round(synthetic.ORIGIN_Y - (row + side / 2.0) * synthetic.PIXEL_SIZE, 3)))
        for point in expected:
            self.assertIn(point, got)

    def test_centroid_layer_has_one_point_per_crown(self):
        self.assertEqual(len(self.centroid_points), len(self.crowns))
        table = sorted((round(c['UTM(ESTE)'], 3), round(c['UTM(NORTE)'], 3))
                       for c in self.crowns)
        points = sorted((round(x, 3), round(y, 3)) for x, y in self.centroid_points)
        self.assertEqual(points, table)

    def test_attribute_table_csv_matches_the_polygon_layer(self):
        self.assertEqual(list(self.csv_rows[0].keys()), FIELDS)
        self.assertEqual(len(self.csv_rows), len(self.crowns))
        by_id = {c['ID']: c for c in self.crowns}
        for row in self.csv_rows:
            crown = by_id[int(row['ID'])]
            self.assertEqual(row['ESPECIE'], crown['ESPECIE'])
            self.assertAlmostEqual(float(row['ÁREA(m2)']), crown['ÁREA(m2)'], places=6)

    def test_report_counts_match_the_attribute_table(self):
        counts = {row['ESPECIE']: int(row['CANTIDAD DE INDIVIDUOS']) for row in self.report_rows}
        for cls, species in SPECIES.items():
            self.assertEqual(counts[species], EXPECTED_COUNTS[cls])
            self.assertEqual(counts[species],
                             sum(1 for row in self.csv_rows if row['ESPECIE'] == species))
        self.assertEqual(counts['TOTAL'], len(self.csv_rows))

    def test_report_area_is_the_coverage_in_hectares(self):
        coverage = coverage_array()
        areas = {row['ESPECIE']: float(row['AREA TOTAL(ha)']) for row in self.report_rows}
        total = 0.0
        for cls, returned in ((1, self.ha1), (2, self.ha2), (3, self.ha3)):
            expected = int((coverage == cls).sum()) * PIXEL_AREA / 10000.0
            # Areas are reported with four decimals: 0.0001 ha is 1 m2.
            self.assertAlmostEqual(returned, round(expected, 4), places=9)
            self.assertAlmostEqual(areas[SPECIES[cls]], round(expected, 4), places=9)
            total += expected
        self.assertAlmostEqual(areas['TOTAL'], round(total, 4), places=9)

    def test_rasters_without_palms_give_empty_outputs(self):
        folder = os.path.join(self.tmp, 'empty')
        os.makedirs(folder)
        individuals = os.path.join(folder, 'detected_individuals.tif')
        coverage = os.path.join(folder, 'detected_coverage.tif')
        synthetic.write_raster(individuals, np.zeros(SHAPE, dtype=np.float32),
                               gdal.GDT_Float32, nodata=0)
        synthetic.write_raster(coverage, np.zeros(SHAPE, dtype=np.uint8),
                               gdal.GDT_Byte, nodata=0)
        count = plugin_module('palmerasqgis_algo.palmeras_qgis_count')
        clas = plugin_module('palmerasqgis_algo.palmeras_qgis_clas')
        n1, n2, n3, _polygons, _centroids, attributes = count.apply_toolsqgis(
            individuals, coverage, 0, 0, 0)
        ha1, ha2, ha3, report = clas.apply_toolsqgis(individuals, coverage, n1, n2, n3)
        self.assertEqual((n1, n2, n3, ha1, ha2, ha3), (0, 0, 0, 0.0, 0.0, 0.0))
        with open(attributes, encoding='utf-8-sig') as f:
            self.assertEqual(len(list(csv.DictReader(f))), 0)
        with open(report, encoding='utf-8-sig') as f:
            rows = {row['ESPECIE']: row for row in csv.DictReader(f)}
        self.assertEqual(int(rows['TOTAL']['CANTIDAD DE INDIVIDUOS']), 0)

    def test_fields_in_english_hold_the_same_values(self):
        folder = os.path.join(self.tmp, 'english')
        os.makedirs(folder)
        individuals = os.path.join(folder, 'detected_individuals.tif')
        coverage = os.path.join(folder, 'detected_coverage.tif')
        shutil.copy(self.individuals, individuals)
        shutil.copy(self.coverage, coverage)
        count = plugin_module('palmerasqgis_algo.palmeras_qgis_count')
        clas = plugin_module('palmerasqgis_algo.palmeras_qgis_clas')
        n1, n2, n3, polygons, _centroids, attributes = count.apply_toolsqgis(
            individuals, coverage, 0, 0, 0, 'en')
        ha1, ha2, ha3, report = clas.apply_toolsqgis(individuals, coverage, n1, n2, n3, 'en')
        self.assertEqual((n1, n2, n3, ha1, ha2, ha3),
                         (self.n1, self.n2, self.n3, self.ha1, self.ha2, self.ha3))

        english = ['ID', 'CLASS', 'SPECIES', 'AREA(m2)', 'UTM(EAST)', 'UTM(NORTH)']
        from qgis.core import QgsVectorLayer
        layer = QgsVectorLayer(polygons, 'polygons', 'ogr')
        self.assertEqual([f.name() for f in layer.fields()], english)
        crowns = sorted(f.attributes() for f in layer.getFeatures())
        del layer
        self.assertEqual(crowns, sorted([c[name] for name in FIELDS] for c in self.crowns))
        with open(attributes, encoding='utf-8-sig') as f:
            self.assertEqual(list(next(csv.DictReader(f)).keys()), english)
        with open(report, encoding='utf-8-sig') as f:
            rows = {row['SPECIES']: row for row in csv.DictReader(f)}
        self.assertEqual(int(rows['TOTAL']['NUMBER OF INDIVIDUALS']), len(self.crowns))
        self.assertAlmostEqual(float(rows['TOTAL']['TOTAL AREA(ha)']),
                               float({r['ESPECIE']: r for r in self.report_rows}
                                     ['TOTAL']['AREA TOTAL(ha)']))


class InputRasterCheckTest(unittest.TestCase):
    """The run must stop before the models when areas could not be in m2."""

    @classmethod
    def setUpClass(cls):
        init_processing()
        module = plugin_module('deteccion_de_palmeras_algorithm')
        cls.algorithm = module.DeteccionDePalmerasAlgorithm()
        cls.tmp = tempfile.mkdtemp(prefix='palms_inputs_')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _check(self, name, bands=3, epsg=synthetic.EPSG_UTM, pixel_size=synthetic.PIXEL_SIZE):
        from qgis.core import QgsProcessingFeedback, QgsRasterLayer

        class Feedback(QgsProcessingFeedback):
            def __init__(self):
                super(Feedback, self).__init__()
                self.warnings = []

            def pushWarning(self, message):
                self.warnings.append(message)

        path = os.path.join(self.tmp, name)
        synthetic.write_raster(path, np.full((bands, 20, 20), 100, dtype=np.uint8),
                               gdal.GDT_Byte, epsg=epsg, pixel_size=pixel_size)
        feedback = Feedback()
        self.algorithm._check_input_raster(QgsRasterLayer(path, name), feedback)
        return feedback.warnings

    def test_utm_orthomosaic_at_4_cm_is_accepted_without_warnings(self):
        self.assertEqual(self._check('utm.tif'), [])

    def test_geographic_crs_is_refused(self):
        from qgis.core import QgsProcessingException
        with self.assertRaises(QgsProcessingException):
            self._check('degrees.tif', epsg=4326, pixel_size=0.0000004)

    def test_raster_without_crs_is_refused(self):
        from qgis.core import QgsProcessingException
        with self.assertRaises(QgsProcessingException):
            self._check('no_crs.tif', epsg=None)

    def test_raster_with_fewer_than_three_bands_is_refused(self):
        from qgis.core import QgsProcessingException
        with self.assertRaises(QgsProcessingException):
            self._check('one_band.tif', bands=1)

    def test_pixel_size_outside_1_to_5_cm_gives_a_warning(self):
        palms_lang = plugin_module('palms_lang')
        palms_lang.set_language('en')
        try:
            warnings = self._check('coarse.tif', pixel_size=0.10)
            self.assertEqual(len(warnings), 1)
            self.assertIn('10.0 cm', warnings[0])
            # resampling a coarse orthomosaic to a finer pixel does not help
            self.assertIn('lower flight', warnings[0])
            self.assertNotIn('Resample', warnings[0])
            warnings = self._check('fine.tif', pixel_size=0.005)
            self.assertEqual(len(warnings), 1)
            self.assertIn('0.5 cm', warnings[0])
            self.assertIn('Resample the orthomosaic to about 4 cm', warnings[0])
        finally:
            palms_lang.set_language(None)


if __name__ == '__main__':
    unittest.main()
