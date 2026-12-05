#!/usr/bin/env python3
# coding=utf-8
"""Creates the isolated environment and downloads the models without opening QGIS.

It runs the same steps as the "Prepare environment" button: a virtual
environment, the pinned libraries, the bridge to the GDAL of QGIS, and the two
ONNX models verified against their SHA-256. Steps already done are skipped.

    python-qgis-ltr.bat scripts/prepare_env.py
    QT_QPA_PLATFORM=offscreen python3 scripts/prepare_env.py        (Linux)

The environment goes to trained_models/ of this folder, or to PALMS_ENV_DIR.
"""

import importlib
import os
import subprocess  # nosec B404 - runs the fixed commands the plugin itself builds
import sys

PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    from qgis.core import QgsApplication
    app = QgsApplication([], False)
    app.initQgis()

    sys.path.insert(0, os.path.dirname(PLUGIN_DIR))
    core = importlib.import_module(os.path.basename(PLUGIN_DIR) + '._env_core')
    env = core.EnvCore(plugin_name='deteccion_de_palmeras_env')
    print('Environment folder:', env.venv_path, flush=True)

    if env.venv_exists() and not env.numpy_mismatch():
        print('The environment already exists.', flush=True)
    else:
        if env.venv_exists():
            commands = env.repair_numpy_commands()
        else:
            commands = env.dependency_stack_commands()
        print('numpy pinned to {} (QGIS ships numpy {}).'.format(
            env.numpy_requirement(), env.qgis_numpy_version() or 'unknown'), flush=True)
        variables = env.build_env()
        for argv in commands:
            print('\n$ ' + ' '.join(argv), flush=True)
            code = subprocess.call(argv, env=variables)  # nosec B603
            if code != 0:
                print('ERROR: the step failed with exit code {}.'.format(code),
                      file=sys.stderr)
                return code

    if not env.ensure_models(log_cb=lambda message: print(message, flush=True)):
        print('ERROR: the models could not be downloaded or verified.', file=sys.stderr)
        return 1

    print('Environment and models are ready.', flush=True)
    app.exitQgis()
    return 0


if __name__ == '__main__':
    sys.exit(main())
