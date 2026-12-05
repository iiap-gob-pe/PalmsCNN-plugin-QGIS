# coding=utf-8
"""Runs the core inference tests (test/inference_cases.py).

The models run in the isolated environment of the plugin, not in the Python of
QGIS, because onnxruntime, scikit-image and scipy are installed only there. So
this module does what the Processing algorithm does: it starts the Python of
that environment with the variables and DLL folders EnvCore prepares, and runs
the cases in it.

The environment is looked for in trained_models/ of this plugin folder, where
"Palm dependencies" creates it. To use one created elsewhere (for example by an
installed copy of the plugin) set:

    PALMS_ENV_DIR      folder that holds Scripts/python.exe or bin/python
    PALMS_MODELS_DIR   folder that holds the two .onnx files (default: the same)

When the interpreter running the tests already has those libraries, the cases
are collected directly.
"""

import os
import subprocess  # nosec B404 - runs the plugin's own interpreter on its own tests
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(HERE)

try:
    import onnxruntime  # noqa: F401
    import scipy  # noqa: F401
    import skimage  # noqa: F401
    IN_ENVIRONMENT = True
except ImportError:
    IN_ENVIRONMENT = False


if IN_ENVIRONMENT:
    from .inference_cases import *  # noqa: F401,F403
else:
    class InferenceInIsolatedEnvironment(unittest.TestCase):

        def test_inference_cases(self):
            from .qgis_app import plugin_module
            env_core = plugin_module('_env_core')
            env = env_core.EnvCore(plugin_name='deteccion_de_palmeras_env')

            env_dir = os.environ.get('PALMS_ENV_DIR')
            if env_dir:
                env.venv_path = env_dir
                env.venv_python = os.path.join(
                    env_dir, 'Scripts' if os.name == 'nt' else 'bin',
                    'python.exe' if os.name == 'nt' else 'python')
            if not env.venv_exists():
                self.skipTest(
                    'The isolated environment was not found in {}. Create it with '
                    '"Palm dependencies" or set PALMS_ENV_DIR.'.format(env.venv_path))

            variables = env.build_env()
            variables['PYTHONUNBUFFERED'] = '1'
            variables.setdefault(
                'PALMS_MODELS_DIR',
                os.environ.get('PALMS_MODELS_DIR') or env.venv_path)

            code = (env.dll_snippet() + '\n'
                    'import sys, unittest\n'
                    'sys.path.insert(0, r"{}")\n'
                    'unittest.main(module="test.inference_cases", '
                    'argv=["inference_cases", "-v", "-b"])\n'.format(PLUGIN_DIR))
            done = subprocess.run(  # nosec B603 - fixed arguments, no shell
                [env.venv_python, '-c', code], cwd=PLUGIN_DIR, env=variables,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            output = done.stdout.decode('utf-8', 'replace')
            # The summary of the inner run: which cases ran, which were skipped.
            report = [line for line in output.splitlines()
                      if ' ... ' in line or line.startswith(('Ran ', 'OK', 'FAILED'))]
            print('\n' + '\n'.join(report))
            self.assertEqual(done.returncode, 0, output[-6000:])


if __name__ == '__main__':
    unittest.main()
