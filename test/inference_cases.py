# coding=utf-8
"""Tests of the core inference workflow (palmeras_algo).

This module needs the libraries of the isolated environment (onnxruntime,
scikit-image, scipy), so it is not collected by name: test_inference.py runs it
inside that environment, the same way the plugin runs the models.

Two kinds of test live here:

* With stand-in models. The two ONNX sessions are replaced by small functions
  with the same inputs and outputs as the real models. Everything else is the
  real code: reading the orthomosaic, scaling, the sliding window, blending,
  the low-memory strips, the NoData rule, the crown separation, the counting
  and the two rasters written to disk. The stand-ins are deterministic, so the
  expected result is known exactly and no model file or imagery is needed.

* With the published ONNX models, when they are installed (PALMS_MODELS_DIR, or
  trained_models/ in the plugin folder). These check that the models load, that
  their inputs and outputs are the ones the pipeline builds and reads, and that
  a full run writes valid rasters. They are skipped when the models are absent.

Detection figures on real imagery are checked by
test/regression/test_pipeline_regression.py.
"""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from osgeo import gdal
from scipy.ndimage import (binary_fill_holes, distance_transform_edt, gaussian_filter,
                           label)

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(HERE)
if PLUGIN_DIR not in sys.path:
    sys.path.insert(0, PLUGIN_DIR)

from palmeras_algo import apply_model, apply_model_dwt, palmeras_deteccion  # noqa: E402
from palmeras_algo import strips  # noqa: E402
import window_grid  # noqa: E402

from test import synthetic  # noqa: E402

SEMANTIC_MODEL = 'model_deeplabv3_segmentation_v1.onnx'
INSTANCE_MODEL = 'model_dwt_instance_segmenetation_v1.onnx'
MODELS_DIR = os.environ.get('PALMS_MODELS_DIR') or os.path.join(PLUGIN_DIR, 'trained_models')
HAVE_MODELS = all(os.path.exists(os.path.join(MODELS_DIR, name))
                  for name in (SEMANTIC_MODEL, INSTANCE_MODEL))

RASTER_SHAPE = (1000, 1200)          # rows, cols
# (class, centre x, centre y, radius in px). At 4 cm/pixel the radii are 2.8 m,
# 1.6 m and 2.0 m, above the minimum crown size of each species.
CROWNS = [
    (1, 220, 220, 70), (1, 520, 240, 70), (1, 860, 230, 70), (1, 300, 520, 70),
    (2, 620, 520, 40), (2, 800, 520, 40), (2, 960, 520, 40),
    (3, 300, 780, 50), (3, 600, 780, 50),
]
EXPECTED_COUNTS = {1: 4, 2: 3, 3: 2}


class _Node(object):
    def __init__(self, name, shape, kind='tensor(float)'):
        self.name, self.shape, self.type = name, shape, kind


class StandInSemantic(object):
    """Same contract as the semantic model: (n, 512, 512, 3) in [0, 1] -> 4 scores.

    A pixel scores for a species by how much its band exceeds the other two, so
    the flat colours of synthetic.CLASS_RGB map to classes 1, 2 and 3 only when
    the image reaches the model divided by 255.
    """

    def get_inputs(self):
        return [_Node('image', [None, 512, 512, 3])]

    def get_outputs(self):
        return [_Node('scores', [None, 512, 512, 4])]

    def run(self, output_names, feed):
        batch = feed['image'].astype(np.float32)
        scores = np.empty(batch.shape[:3] + (4,), dtype=np.float32)
        scores[..., 0] = 0.3
        for b in range(3):
            others = [c for c in range(3) if c != b]
            scores[..., b + 1] = batch[..., b] - np.max(batch[..., others], axis=-1)
        return [scores]


class StandInInstances(object):
    """Same contract as the DWT model: image + mask in, depth map 0..15 out.

    The depth is the distance to the edge of the crown, capped at 13: low on the
    rim and flat in the middle, like the map the real model returns.
    """

    def get_inputs(self):
        return [_Node('image_mask', [None, 700, 700, 4]), _Node('mask', [None, 700, 700])]

    def get_outputs(self):
        return [_Node('depth', [None, 700, 700])]

    def run(self, output_names, feed):
        inside = feed['mask'][0] > 0
        depth = np.minimum(13, distance_transform_edt(inside))
        return [depth[np.newaxis].astype(np.float32)]


def stand_in_session(model_path, *args, **kwargs):
    if os.path.basename(model_path) == SEMANTIC_MODEL:
        return StandInSemantic()
    return StandInInstances()


def patch_sessions():
    """apply_model and apply_model_dwt both build their session from onnxruntime."""
    return mock.patch.object(apply_model.rt, 'InferenceSession', stand_in_session)


class _TempDirCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='palms_inference_')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


class PreprocessingTest(_TempDirCase):
    """What reaches the semantic model: each band divided by 255."""

    def test_8_bit_raster_is_divided_by_255(self):
        image = np.full((3, 40, 40), 255, dtype=np.uint8)
        image[1] = 51
        path = synthetic.write_raster(os.path.join(self.tmp, 'byte.tif'), image, gdal.GDT_Byte)
        dataset = gdal.Open(path)
        divisors = apply_model.unit_divisors(dataset)
        self.assertEqual(divisors, [255.0, 255.0, 255.0])
        scaled = apply_model.scale_to_unit(
            np.moveaxis(image, 0, -1).astype(np.float32), divisors)
        self.assertAlmostEqual(float(scaled[..., 0].max()), 1.0, places=6)
        self.assertAlmostEqual(float(scaled[..., 1].max()), 0.2, places=6)

    def test_raster_above_255_is_divided_by_its_maximum(self):
        image = np.zeros((3, 40, 40), dtype=np.uint16)
        image[0, 5, 5], image[1, 5, 5], image[2, 5, 5] = 4000, 2000, 100
        path = synthetic.write_raster(os.path.join(self.tmp, 'uint16.tif'), image,
                                      gdal.GDT_UInt16)
        self.assertEqual(apply_model.unit_divisors(gdal.Open(path)), [4000.0, 2000.0, 255.0])


class WindowGridTest(unittest.TestCase):
    """The sliding window must reach both ends of each axis."""

    def test_windows_cover_the_whole_axis(self):
        for size in (512, 700, 1000, 2568):
            centres = apply_model.window_centers(size, 256, 192)
            self.assertEqual(centres[0], 256)
            self.assertEqual(centres[-1], size - 256)
            covered = np.zeros(size, dtype=bool)
            for centre in centres:
                covered[centre - 256:centre + 256] = True
            self.assertTrue(covered.all(), size)

    def test_grid_reported_to_the_user_is_the_grid_the_model_uses(self):
        for size in (512, 1000, 2568):
            self.assertEqual(window_grid.window_centers(size, 256, 192),
                             apply_model.window_centers(size, 256, 192))

    def test_raster_smaller_than_one_window_has_no_windows(self):
        self.assertEqual(apply_model.window_centers(400, 256, 192), [])

    def test_blending_weight_is_one_in_the_core_and_fades_at_the_edge(self):
        weight = apply_model.window_weight(512, 64)
        self.assertEqual(weight.shape, (512, 512))
        self.assertAlmostEqual(float(weight[256, 256]), 1.0)
        self.assertLess(float(weight[0, 256]), 0.01)
        self.assertTrue((weight >= 0).all() and (weight <= 1).all())


class SemanticSegmentationTest(_TempDirCase):
    """Sliding-window inference and the coverage raster it writes."""

    @classmethod
    def setUpClass(cls):
        super(SemanticSegmentationTest, cls).setUpClass()
        cls.classes = synthetic.paint_crowns(RASTER_SHAPE, CROWNS)
        cls.image = os.path.join(cls.tmp, 'ortho.tif')
        synthetic.write_raster(cls.image, synthetic.orthomosaic_from_classes(cls.classes),
                               gdal.GDT_Byte)

    def _segment(self, image, folder, **options):
        out = os.path.join(self.tmp, folder)
        with patch_sessions():
            name = apply_model.apply_semantic_segmentation_onnx(
                [image], out, SEMANTIC_MODEL, 256, 192, **options)
        return os.path.join(out, name)

    def test_coverage_matches_the_painted_classes(self):
        path = self._segment(self.image, 'normal')
        np.testing.assert_array_equal(synthetic.read_band(path), self.classes)

    def test_coverage_raster_keeps_the_georeference_of_the_input(self):
        path = self._segment(self.image, 'georef')
        source, result = gdal.Open(self.image), gdal.Open(path)
        self.assertEqual(result.GetGeoTransform(), source.GetGeoTransform())
        self.assertEqual(result.GetProjection(), source.GetProjection())
        self.assertEqual((result.RasterXSize, result.RasterYSize),
                         (source.RasterXSize, source.RasterYSize))
        band = result.GetRasterBand(1)
        self.assertEqual(band.DataType, gdal.GDT_Byte)
        self.assertEqual(band.GetNoDataValue(), 0)

    def test_low_memory_strips_give_the_same_raster(self):
        whole = synthetic.read_band(self._segment(self.image, 'whole'))
        strips = synthetic.read_band(self._segment(
            self.image, 'strips', low_memory=True, memory_budget_mb=1))
        np.testing.assert_array_equal(strips, whole)

    def test_without_blending_the_result_is_the_same_here(self):
        # The stand-in scores do not depend on the window, so both ways of
        # combining windows must agree wherever a window core reaches.
        blended = synthetic.read_band(self._segment(self.image, 'blend'))
        pasted = synthetic.read_band(self._segment(self.image, 'paste', blend_seams=False))
        np.testing.assert_array_equal(pasted[64:-64, 64:-64], blended[64:-64, 64:-64])

    def test_windows_per_inference_do_not_change_the_result(self):
        whole = synthetic.read_band(self._segment(self.image, 'batch0'))
        split = synthetic.read_band(self._segment(self.image, 'batch1', batch_size=1))
        np.testing.assert_array_equal(split, whole)

    def test_nodata_and_zero_in_band_1_stay_unclassified(self):
        image = synthetic.orthomosaic_from_classes(self.classes)
        # A block holding the NoData value of band 1: red to the model if the
        # value were passed on as a pixel.
        image[0, 400:480, 1000:1100] = 255
        image[1:, 400:480, 1000:1100] = 10
        # A green crown whose first band is 0.
        zero_red = synthetic.disc(RASTER_SHAPE, 1000, 780, 50)
        image[0][zero_red], image[1][zero_red], image[2][zero_red] = 0, 200, 40
        path = os.path.join(self.tmp, 'nodata.tif')
        synthetic.write_raster(path, image, gdal.GDT_Byte, nodata=255)

        for folder, options in (('nd_whole', {}),
                                ('nd_strips', {'low_memory': True, 'memory_budget_mb': 1})):
            mask = synthetic.read_band(self._segment(path, folder, **options))
            self.assertFalse(mask[400:480, 1000:1100].any(), folder)
            self.assertFalse(mask[zero_red].any(), folder)
            np.testing.assert_array_equal(mask, self.classes, folder)

    def test_window_size_the_model_cannot_accept_is_refused(self):
        with patch_sessions():
            with self.assertRaises(ValueError):
                apply_model.apply_semantic_segmentation_onnx(
                    [self.image], os.path.join(self.tmp, 'bad'), SEMANTIC_MODEL, 128, 96)


class FullPipelineTest(_TempDirCase):
    """apply_palmeras: semantic stage, instance stage, counts and both rasters."""

    @classmethod
    def setUpClass(cls):
        super(FullPipelineTest, cls).setUpClass()
        cls.classes = synthetic.paint_crowns(RASTER_SHAPE, CROWNS)
        cls.image = os.path.join(cls.tmp, 'ortho.tif')
        synthetic.write_raster(cls.image, synthetic.orthomosaic_from_classes(cls.classes),
                               gdal.GDT_Byte)
        # apply_palmeras checks that both model files exist before loading them.
        models = os.path.join(cls.tmp, 'models')
        os.makedirs(models)
        for name in (SEMANTIC_MODEL, INSTANCE_MODEL):
            open(os.path.join(models, name), 'wb').close()

        cls.out_dir = os.path.join(cls.tmp, 'run')
        os.makedirs(cls.out_dir)
        requested = os.path.join(cls.out_dir, 'detected_individuals.tif')
        with patch_sessions(), mock.patch.object(palmeras_deteccion, 'pluginPath', models):
            # The parameters the Processing algorithm passes.
            cls.result = palmeras_deteccion.apply_palmeras(
                cls.image, requested, window_radius=256, internal_window_radius=192,
                crown_dilation=0.0, crown_separation=-1, blend_seams=True,
                low_memory=False, fill_holes=True, memory_budget_mb=0)
        cls.individuals_path, cls.coverage_path = cls.result[0], cls.result[1]
        cls.individuals = synthetic.read_band(cls.individuals_path)
        cls.coverage = synthetic.read_band(cls.coverage_path)

    def test_both_rasters_are_written_under_their_names(self):
        self.assertEqual(os.path.basename(self.individuals_path), 'detected_individuals.tif')
        self.assertEqual(os.path.basename(self.coverage_path), 'detected_coverage.tif')
        for path in (self.individuals_path, self.coverage_path):
            self.assertTrue(os.path.exists(path), path)

    def test_counts_are_the_number_of_crowns_painted(self):
        mau, eut, oeno = self.result[2:]
        self.assertEqual((mau, eut, oeno),
                         (EXPECTED_COUNTS[1], EXPECTED_COUNTS[2], EXPECTED_COUNTS[3]))

    def test_coverage_raster_holds_classes_1_2_3(self):
        np.testing.assert_array_equal(self.coverage, self.classes)

    def test_individuals_raster_holds_codes_15_25_35(self):
        self.assertEqual(set(np.unique(self.individuals).tolist()), {0.0, 15.0, 25.0, 35.0})
        dataset = gdal.Open(self.individuals_path)
        band = dataset.GetRasterBand(1)
        self.assertEqual(band.DataType, gdal.GDT_Float32)
        self.assertEqual(band.GetNoDataValue(), 0)
        self.assertEqual(dataset.GetGeoTransform(), gdal.Open(self.image).GetGeoTransform())

    def test_each_crown_is_one_region_inside_its_species_coverage(self):
        for cls, code in ((1, 15), (2, 25), (3, 35)):
            crowns = self.individuals == code
            self.assertFalse((crowns & (self.classes != cls)).any(), code)
            regions, count = label(crowns, structure=np.ones((3, 3)))
            self.assertEqual(count, EXPECTED_COUNTS[cls], code)
            for _cls, cx, cy, _radius in (c for c in CROWNS if c[0] == cls):
                self.assertGreater(regions[cy, cx], 0, 'no crown at ({}, {})'.format(cx, cy))

    def test_touching_crowns_are_counted_apart(self):
        # Two Mauritia crowns of 2.8 m radius whose discs overlap by 0.8 m.
        crowns = [(1, 400, 500, 70), (1, 520, 500, 70)]
        classes = synthetic.paint_crowns(RASTER_SHAPE, crowns)
        image = os.path.join(self.tmp, 'touching.tif')
        synthetic.write_raster(image, synthetic.orthomosaic_from_classes(classes),
                               gdal.GDT_Byte)
        mask = os.path.join(self.tmp, 'touching_mask.tif')
        synthetic.write_raster(mask, classes, gdal.GDT_Byte, nodata=0)
        out = os.path.join(self.tmp, 'touching_out')
        os.makedirs(out)
        with patch_sessions():
            _name, mau, eut, oeno = apply_model_dwt.apply_instance_onnx(
                [image], [mask], [], out, INSTANCE_MODEL, 350, 262,
                crown_separation=-1, fill_holes=True)
        self.assertEqual((mau, eut, oeno), (2, 0, 0))

    def test_raster_without_palms_gives_zero_crowns(self):
        classes = np.zeros(RASTER_SHAPE, dtype=np.uint8)
        image = os.path.join(self.tmp, 'empty.tif')
        synthetic.write_raster(image, synthetic.orthomosaic_from_classes(classes),
                               gdal.GDT_Byte)
        mask = os.path.join(self.tmp, 'empty_mask.tif')
        synthetic.write_raster(mask, classes, gdal.GDT_Byte, nodata=0)
        out = os.path.join(self.tmp, 'empty_out')
        os.makedirs(out)
        with patch_sessions():
            name, mau, eut, oeno = apply_model_dwt.apply_instance_onnx(
                [image], [mask], [], out, INSTANCE_MODEL, 350, 262,
                crown_separation=-1, fill_holes=True)
        self.assertEqual((mau, eut, oeno), (0, 0, 0))
        self.assertFalse(synthetic.read_band(os.path.join(out, name)).any())


@unittest.skipUnless(HAVE_MODELS, 'ONNX models not found in {}'.format(MODELS_DIR))
class PublishedModelsTest(_TempDirCase):
    """The published ONNX models, driven by the same code as above."""

    def test_semantic_model_takes_the_windows_the_pipeline_builds(self):
        import onnxruntime
        session = onnxruntime.InferenceSession(
            os.path.join(MODELS_DIR, SEMANTIC_MODEL), providers=['CPUExecutionProvider'])
        node = session.get_inputs()[0]
        self.assertIn(node.type, apply_model._ORT_TO_NUMPY)
        self.assertEqual(node.shape[-1], 3)
        for size in node.shape[1:3]:
            if isinstance(size, int):
                self.assertEqual(size, 512)
        window = np.zeros((1, 512, 512, 3), dtype=apply_model._ORT_TO_NUMPY[node.type])
        scores = session.run([session.get_outputs()[0].name], {node.name: window})[0]
        self.assertEqual(scores.shape, (1, 512, 512, 4))

    def test_instance_model_takes_image_plus_mask_and_returns_a_depth_map(self):
        import onnxruntime
        session = onnxruntime.InferenceSession(
            os.path.join(MODELS_DIR, INSTANCE_MODEL), providers=['CPUExecutionProvider'])
        names = [node.name for node in session.get_inputs()]
        self.assertEqual(len(names), 2)
        depth = session.run(None, {
            names[0]: np.zeros((1, 700, 700, 4), dtype=np.float32),
            names[1]: np.zeros((1, 700, 700), dtype=np.float32)})[0]
        self.assertEqual(depth.shape[-2:], (700, 700))

    def test_full_run_writes_valid_rasters(self):
        classes = synthetic.paint_crowns(RASTER_SHAPE, CROWNS)
        image = os.path.join(self.tmp, 'ortho.tif')
        synthetic.write_raster(image, synthetic.orthomosaic_from_classes(classes),
                               gdal.GDT_Byte)
        out_dir = os.path.join(self.tmp, 'run')
        os.makedirs(out_dir)
        with mock.patch.object(palmeras_deteccion, 'pluginPath', MODELS_DIR):
            individuals, coverage, mau, eut, oeno = palmeras_deteccion.apply_palmeras(
                image, os.path.join(out_dir, 'detected_individuals.tif'),
                window_radius=256, internal_window_radius=192, crown_separation=-1)
        for count in (mau, eut, oeno):
            self.assertGreaterEqual(int(count), 0)
        self.assertEqual(synthetic.read_band(coverage).shape, RASTER_SHAPE)
        self.assertTrue(set(np.unique(synthetic.read_band(coverage)).tolist()) <= {0, 1, 2, 3})
        self.assertTrue(set(np.unique(synthetic.read_band(individuals)).tolist())
                        <= {0.0, 15.0, 25.0, 35.0})


def random_classes(seed, shape=(260, 310), smooth=4):
    """A cover raster with patches of the three classes, holes and specks."""
    rng = np.random.default_rng(seed)
    field = gaussian_filter(rng.random(shape), smooth)
    low, high = np.percentile(field, [35, 70])
    classes = np.zeros(shape, dtype=np.uint8)
    classes[field > high] = 1
    classes[field < low] = 2
    other = gaussian_filter(rng.random(shape), smooth * 1.5)
    classes[other > np.percentile(other, 85)] = 3
    specks = rng.random(shape) < 0.03
    classes[specks] = rng.integers(0, 4, size=int(specks.sum()))
    return classes


def small_strips(width):
    """Strips of 64 rows, so that objects cross from one strip to the next."""
    return mock.patch.object(strips, 'STRIP_PIXELS', width * 64)


class LowMemoryStepsTest(_TempDirCase):
    """Low-memory mode works on one object at a time. Each step must give what the
    same step gives with the whole raster in memory."""

    def test_objects_are_those_of_labelling_the_whole_raster(self):
        mask = random_classes(1) == 1
        height, width = mask.shape
        for connectivity, structure in ((1, strips.FOUR_CONNECTED),
                                        (2, strips.EIGHT_CONNECTED)):
            labels, count = label(mask, structure=structure)
            for rows in (7, 64, 1000):
                found = strips.components(lambda a, b: mask[a:b], height, width,
                                          connectivity, rows=rows)
                self.assertEqual(len(found), count)
                seen = set()
                for index, box, piece in strips.each_object(
                        found, lambda y0, x0, y1, x1: mask[y0:y1, x0:x1], connectivity):
                    number = int(labels[found.seed(index)])
                    self.assertGreater(number, 0)
                    seen.add(number)
                    ys, xs = np.nonzero(labels == number)
                    y0, x0, y1, x1 = box
                    self.assertEqual(box, (ys.min(), xs.min(), ys.max() + 1, xs.max() + 1))
                    np.testing.assert_array_equal(piece, labels[y0:y1, x0:x1] == number)
                    self.assertEqual(int(found.area[index]), ys.size)
                    on_edge = bool(ys.min() == 0 or xs.min() == 0
                                   or ys.max() == height - 1 or xs.max() == width - 1)
                    self.assertEqual(bool(found.edge[index]), on_edge)
                self.assertEqual(len(seen), count)

    def test_cover_clean_up_is_the_same(self):
        for seed in (2, 3):
            classes = random_classes(seed)
            expected = apply_model.postprocess_segmentation_mask(classes, min_region_size=20)
            scratch = strips.Scratch(os.path.join(self.tmp, 'clean{}'.format(seed)))
            with small_strips(classes.shape[1]):
                cleaned = np.array(apply_model.postprocess_in_strips(classes, scratch, 20))
            scratch.close()
            np.testing.assert_array_equal(cleaned, expected)

    def test_holes_of_the_cover_are_filled_the_same(self):
        classes = random_classes(4)
        path = os.path.join(self.tmp, 'cover.tif')
        synthetic.write_raster(path, classes, gdal.GDT_Byte, nodata=0)
        expected, added = classes.copy(), 0
        for value in sorted(apply_model_dwt.CLASS_TO_SEMANTIC.values()):
            layer = classes == value
            new = binary_fill_holes(layer) & ~layer
            expected[new] = value
            added += int(new.sum())
        self.assertGreater(added, 0)
        dataset = gdal.Open(path)
        scratch = strips.Scratch(os.path.join(self.tmp, 'holes'))
        with small_strips(classes.shape[1]):
            filled, found = apply_model_dwt.fill_mask_holes_in_strips(
                dataset.GetRasterBand(1), scratch)
        filled = np.array(filled)
        scratch.close()
        np.testing.assert_array_equal(filled, expected)
        self.assertEqual(found, added)

    def test_crowns_are_separated_the_same(self):
        pixel = synthetic.PIXEL_SIZE
        for seed, piecewise in ((5, False), (6, False), (7, True)):
            classes = random_classes(seed, (700, 820), smooth=14)
            mask = np.zeros(classes.shape, dtype=np.int8)
            depth = np.zeros(classes.shape, dtype=np.float32)
            for name, value in apply_model_dwt.CLASS_TO_SEMANTIC.items():
                mask[classes == value] = apply_model_dwt.CLASS_TO_SS[name]
                depth += np.minimum(13, distance_transform_edt(classes == value))
            depth = depth.astype(np.uint8)
            with mock.patch.object(apply_model_dwt, 'PIECEWISE_CUTS', piecewise):
                report = {}
                expected = apply_model_dwt.watershed_cut(depth, mask, -1, report, pixel)
                expected, counts = apply_model_dwt.process_instances_raster(
                    expected, 0, None, pixel)
                self.assertGreater(sum(counts.values()), 10)
                scratch = strips.Scratch(os.path.join(self.tmp, 'cut{}'.format(seed)))
                with small_strips(classes.shape[1]):
                    out = scratch.array(depth.shape, np.uint8)
                    strip_report = {}
                    apply_model_dwt.separate_in_strips(depth, mask, pixel, strip_report, out)
                    strip_counts = apply_model_dwt.count_in_strips(out, pixel)
                result = np.array(out)
                del out
                scratch.close()
            np.testing.assert_array_equal(result, expected.astype(np.uint8))
            self.assertEqual(strip_counts, counts)
            self.assertEqual(strip_report, report)


class LowMemoryPipelineTest(_TempDirCase):
    """The whole run in low-memory mode, on a raster with a stand that needs the
    second pass, against the same run with the raster in memory."""

    # Twelve Mauritia crowns that overlap into one patch of about 190 m2, and four
    # loose crowns.
    STAND = [(1, x, y, 70) for y in (200, 300, 400) for x in (200, 300, 400, 500)]
    LOOSE = [(2, 800, 200, 40), (3, 950, 520, 50), (1, 300, 800, 70), (2, 700, 800, 40)]

    def run_mode(self, name, low_memory):
        out_dir = os.path.join(self.tmp, name)
        os.makedirs(out_dir)
        with patch_sessions(), \
                mock.patch.object(palmeras_deteccion, 'pluginPath', self.models):
            result = palmeras_deteccion.apply_palmeras(
                self.image, os.path.join(out_dir, 'detected_individuals.tif'),
                window_radius=256, internal_window_radius=192, crown_dilation=0.0,
                crown_separation=-1, blend_seams=True, low_memory=low_memory,
                fill_holes=True, memory_budget_mb=1 if low_memory else 0)
        return out_dir, result

    def test_low_memory_mode_gives_the_same_rasters_and_counts(self):
        classes = synthetic.paint_crowns(RASTER_SHAPE, self.STAND + self.LOOSE)
        self.image = os.path.join(self.tmp, 'stand.tif')
        synthetic.write_raster(self.image, synthetic.orthomosaic_from_classes(classes),
                               gdal.GDT_Byte)
        self.models = os.path.join(self.tmp, 'models')
        os.makedirs(self.models)
        for name in (SEMANTIC_MODEL, INSTANCE_MODEL):
            open(os.path.join(self.models, name), 'wb').close()

        _folder, whole = self.run_mode('whole', False)
        with small_strips(RASTER_SHAPE[1]):
            folder, in_strips = self.run_mode('strips', True)

        self.assertEqual(in_strips[2:], whole[2:])
        for index in (0, 1):
            np.testing.assert_array_equal(synthetic.read_band(in_strips[index]),
                                          synthetic.read_band(whole[index]))
        # The stand went through the second pass: it is no longer one crown.
        crowns, count = label(synthetic.read_band(whole[0]) == 15, structure=np.ones((3, 3)))
        self.assertGreater(count, 2)
        leftovers = [name for name in os.listdir(folder) if name.endswith('.tmp')]
        self.assertEqual(leftovers, [])


if __name__ == '__main__':
    unittest.main()
