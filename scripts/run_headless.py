#!/usr/bin/env python3
# coding=utf-8
"""Runs PalmsCNN on an orthomosaic without opening QGIS.

It uses the QGIS libraries (Processing, GDAL) but no window: the same algorithm
the Processing Toolbox runs, started from the command line. Use it for batch
work, on a server, or inside a container.

    python-qgis-ltr.bat scripts/run_headless.py INPUT.tif OUTPUT_FOLDER [--low-memory]

On Linux, with the Python that has the `qgis` module:

    QT_QPA_PLATFORM=offscreen python3 scripts/run_headless.py INPUT.tif OUTPUT_FOLDER

The isolated environment and the two ONNX models must exist. They are looked
for in trained_models/ of this folder; PALMS_ENV_DIR points to another place,
for example the ones an installed copy of the plugin created:

    set PALMS_ENV_DIR=<installed_plugin_dir>\\trained_models
"""

import argparse
import importlib
import json
import os
import sys

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('input', help='RGB orthomosaic (.tif) in a projected CRS in metres')
    parser.add_argument('output_folder', help='folder for the outputs; created if missing')
    parser.add_argument('--window-radius', type=int, default=256)
    parser.add_argument('--internal-window-radius', type=int, default=192)
    parser.add_argument('--low-memory', action='store_true',
                        help='process the raster in strips (large orthomosaics)')
    args = parser.parse_args()

    from qgis.core import QgsApplication, QgsProcessingFeedback
    app = QgsApplication([], False)
    app.initQgis()
    sys.path.append(os.path.join(app.pkgDataPath(), 'python', 'plugins'))
    from processing.core.Processing import Processing
    Processing.initialize()
    import processing

    # The plugin modules use relative imports: import them as a package.
    sys.path.insert(0, os.path.dirname(PLUGIN_DIR))
    module = importlib.import_module(
        os.path.basename(PLUGIN_DIR) + '.deteccion_de_palmeras_algorithm')

    class Feedback(QgsProcessingFeedback):
        def pushInfo(self, info):
            print(info, flush=True)

        def pushWarning(self, warning):
            print('WARNING: ' + warning, flush=True)

        def reportError(self, error, fatalError=False):
            print('ERROR: ' + error, file=sys.stderr, flush=True)

    result = processing.run(
        module.DeteccionDePalmerasAlgorithm(),
        {'INPUT_RASTER': os.path.abspath(args.input),
         'OUTPUT_FOLDER': os.path.abspath(args.output_folder),
         'WINDOW_RADIUS': args.window_radius,
         'INTERNAL_WINDOW_RADIUS': args.internal_window_radius,
         'LOW_MEMORY': args.low_memory},
        feedback=Feedback())

    print(json.dumps({k: v for k, v in result.items()
                      if isinstance(v, (str, int, float))}, indent=2))
    app.exitQgis()


if __name__ == '__main__':
    main()
