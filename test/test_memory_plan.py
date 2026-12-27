# coding=utf-8
"""The check before the run: what it needs against what the machine has."""

import os
import sys
import tempfile
import unittest
from unittest import mock

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PLUGIN_DIR not in sys.path:
    sys.path.insert(0, PLUGIN_DIR)

import memory_budget  # noqa: E402
import palms_lang  # noqa: E402

# An orthomosaic of 20 000 x 20 000 pixels: about 30 GB with the whole raster in memory.
WIDTH = HEIGHT = 20000


def plan(free_mb, low_memory=False, total_mb=16000.0, folder=None):
    with mock.patch.object(memory_budget, 'available_mb', return_value=free_mb), \
            mock.patch.object(memory_budget, 'total_mb', return_value=total_mb):
        return memory_budget.plan(WIDTH, HEIGHT, 256, 77, True, low_memory,
                                  folder or tempfile.gettempdir())


class MemoryPlanTest(unittest.TestCase):

    def setUp(self):
        palms_lang.set_language('en')

    def tearDown(self):
        palms_lang.set_language(None)

    def test_it_stays_as_asked_when_the_raster_fits(self):
        low_memory, lines = plan(free_mb=200000.0, total_mb=256000.0)
        self.assertFalse(low_memory)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith('Memory: '))

    def test_it_goes_to_low_memory_when_the_raster_does_not_fit(self):
        low_memory, lines = plan(free_mb=6000.0)
        self.assertTrue(low_memory)
        self.assertTrue(any(line.startswith('It does not fit: ') for line in lines))

    def test_it_stops_with_the_reason_when_not_even_a_strip_fits(self):
        with self.assertRaises(MemoryError) as raised:
            plan(free_mb=300.0)
        self.assertIn('Not enough memory', str(raised.exception))
        # asked for by the user as well: the answer is the same
        with self.assertRaises(MemoryError):
            plan(free_mb=300.0, low_memory=True)

    def test_it_goes_on_as_asked_when_the_free_memory_is_unknown(self):
        self.assertFalse(plan(free_mb=0.0, total_mb=0.0)[0])
        self.assertTrue(plan(free_mb=0.0, total_mb=0.0, low_memory=True)[0])

    def test_it_stops_when_the_output_folder_has_no_room(self):
        usage = mock.Mock(free=50 * 1024 * 1024)
        with mock.patch('shutil.disk_usage', return_value=usage):
            with self.assertRaises(OSError) as raised:
                plan(free_mb=200000.0)
        self.assertIn('Not enough room', str(raised.exception))

    def test_it_stops_before_cutting_a_patch_that_does_not_fit(self):
        with mock.patch.object(memory_budget, 'available_mb', return_value=2000.0):
            self.assertGreater(memory_budget.check_patch(1000, 1000), 0)
            with self.assertRaises(MemoryError) as raised:
                memory_budget.check_patch(7000, 7000)
        self.assertIn('largest continuous patch', str(raised.exception))
        # free memory unknown: go on
        with mock.patch.object(memory_budget, 'available_mb', return_value=0.0):
            memory_budget.check_patch(7000, 7000)

    def test_it_reads_the_free_memory_of_macos(self):
        # vm_stat on an Apple silicon Mac: pages of 16 KB
        text = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
                "Pages free:                               64000.\n"
                "Pages active:                            500000.\n"
                "Pages inactive:                          120000.\n"
                "Pages speculative:                        16000.\n"
                "Pages throttled:                              0.\n"
                "Pages wired down:                        150000.\n"
                "Pages purgeable:                          9000.\n"
                "Pages stored in compressor:              300000.\n")
        free = memory_budget.parse_vm_stat(text)
        self.assertAlmostEqual(free, (64000 + 120000 + 16000) * 16384 / 1048576.0)
        self.assertEqual(memory_budget.parse_vm_stat(""), 0.0)
        self.assertEqual(memory_budget.parse_vm_stat("vm_stat: command not found"), 0.0)
        result = mock.Mock(returncode=0, stdout=text)
        with mock.patch('platform.system', return_value='Darwin'), \
                mock.patch('subprocess.run', return_value=result):
            self.assertAlmostEqual(memory_budget._system_available_mb(), free)

    def test_a_strip_with_its_margins_stays_in_the_budget(self):
        rows = memory_budget.plan_rows(WIDTH, HEIGHT, 256, 77, 4000.0)
        self.assertGreater(rows, 0)
        strip = memory_budget.estimate_semantic(WIDTH, HEIGHT, rows + 256 * 4, 256, 77)
        self.assertLessEqual(strip['total'], 4000.0 * 1.02)

    def test_the_estimate_grows_with_the_raster(self):
        small = memory_budget.estimate_crown_stage(1000, 1000)
        large = memory_budget.estimate_crown_stage(10000, 10000)
        self.assertAlmostEqual(large / small, 100.0, places=3)


if __name__ == '__main__':
    unittest.main()
