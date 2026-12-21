#!/usr/bin/env python3
# coding=utf-8
"""Reproduces the example outputs and compares them with the ones in example/.

One command runs PalmsCNN on the three example orthomosaics (Loreto, Madre de
Dios, Ucayali) and compares what it writes with the outputs stored next to each
one: crowns per species, cover in hectares, and the two rasters pixel by pixel.

    python-qgis-ltr.bat scripts/verify_examples.py [OUTPUT_FOLDER]

On Linux and macOS, with the Python that has the `qgis` module:

    QT_QPA_PLATFORM=offscreen python3 scripts/verify_examples.py [OUTPUT_FOLDER]

It ends with REPRODUCED and exit code 0 when every example agrees, and with
DIFFERENT and exit code 1 otherwise. The new outputs stay in OUTPUT_FOLDER (a
temporary folder by default), to open them in QGIS beside the stored ones.

The isolated environment and the two ONNX models must exist (see
scripts/run_headless.py). The example crops are JPEG-compressed GeoTIFFs, and
another GDAL build can decode them with small differences, so the comparison
allows one crown per species, 2 % of the cover and 0.2 % of the pixels.
"""

import csv
import importlib
import os
import sys
import tempfile

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = ('loreto', 'madre_de_dios', 'ucayali')
SPECIES = (('Mauritia flexuosa', 'NMAURITIA', 'AMAURITIA'),
           ('Euterpe precatoria', 'NEUTERPE', 'AEUTERPE'),
           ('Oenocarpus bataua', 'NOENOCARPUS', 'AOENOCARPUS'))
RASTERS = (('detected_coverage.tif', 'OUTPUT_COVERAGE_DETECTED'),
           ('detected_individuals.tif', 'OUTPUT_INDIVIDUALS_DETECTED'))
COUNT_TOLERANCE = 1
AREA_TOLERANCE = 0.02
PIXEL_TOLERANCE = 0.002


def stored_report(folder):
    """{species: (crowns, hectares)} of the report stored with an example."""
    with open(os.path.join(folder, 'detected_individuals_report.csv'),
              encoding='utf-8-sig') as handle:
        return {row['ESPECIE']: (int(row['CANTIDAD DE INDIVIDUOS']),
                                 float(row['AREA TOTAL(ha)']))
                for row in csv.DictReader(handle)}


def different_pixels(path_a, path_b):
    """Share of the pixels in which two rasters differ; 1.0 if the sizes differ."""
    import numpy as np
    from osgeo import gdal
    a, b = gdal.Open(path_a), gdal.Open(path_b)
    first, second = a.ReadAsArray(), b.ReadAsArray()
    if first.shape != second.shape:
        return 1.0
    return float(np.count_nonzero(first != second)) / first.size


def main():
    out_root = (os.path.abspath(sys.argv[1]) if len(sys.argv) > 1
                else tempfile.mkdtemp(prefix='palms_examples_'))

    from qgis.core import QgsApplication, QgsProcessingFeedback
    app = QgsApplication([], False)
    app.initQgis()
    sys.path.append(os.path.join(app.pkgDataPath(), 'python', 'plugins'))
    from processing.core.Processing import Processing
    Processing.initialize()
    import processing

    sys.path.insert(0, os.path.dirname(PLUGIN_DIR))
    module = importlib.import_module(
        os.path.basename(PLUGIN_DIR) + '.deteccion_de_palmeras_algorithm')

    lines, all_agree = [], True
    for name in EXAMPLES:
        folder = os.path.join(PLUGIN_DIR, 'example', name)
        out = os.path.join(out_root, name)
        os.makedirs(out, exist_ok=True)
        print('Running example/{} ...'.format(name), flush=True)
        result = processing.run(
            module.DeteccionDePalmerasAlgorithm(),
            {'INPUT_RASTER': os.path.join(folder, 'orthomosaic.tif'),
             'OUTPUT_FOLDER': out, 'WINDOW_RADIUS': 256,
             'INTERNAL_WINDOW_RADIUS': 192, 'LOW_MEMORY': False},
            feedback=QgsProcessingFeedback())

        stored = stored_report(folder)
        lines.append('')
        lines.append('example/{}'.format(name))
        lines.append('  {:<20} {:>16} {:>16}  {}'.format(
            '', 'stored', 'reproduced', ''))
        for species, count_key, area_key in SPECIES:
            crowns, hectares = stored[species]
            agree = (abs(result[count_key] - crowns) <= COUNT_TOLERANCE
                     and abs(result[area_key] - hectares)
                     <= max(hectares * AREA_TOLERANCE, 0.0001))
            all_agree = all_agree and agree
            lines.append('  {:<20} {:>5} {:>7.4f} ha {:>5} {:>7.4f} ha  {}'.format(
                species, crowns, hectares, result[count_key], result[area_key],
                'ok' if agree else 'DIFFERENT'))
        for file_name, key in RASTERS:
            share = different_pixels(os.path.join(folder, file_name), result[key])
            agree = share <= PIXEL_TOLERANCE
            all_agree = all_agree and agree
            lines.append('  {:<24} {:>29}  {}'.format(
                file_name, '{:.4f} % of the pixels differ'.format(share * 100),
                'ok' if agree else 'DIFFERENT'))

    print('\n'.join(lines))
    print('\nNew outputs in: {}'.format(out_root))
    print('REPRODUCED' if all_agree else 'DIFFERENT')
    app.exitQgis()
    return 0 if all_agree else 1


if __name__ == '__main__':
    sys.exit(main())
