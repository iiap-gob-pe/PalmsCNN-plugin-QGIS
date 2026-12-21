# Reproducible capsule of PalmsCNN: QGIS without a window, the pinned libraries,
# the two published models and the sample data.
#
#   docker build -t palmscnn .
#   docker run --rm palmscnn                       runs the tests, including the
#                                                  whole workflow on the three examples
#   docker run --rm -v /data:/data palmscnn \
#       python3 scripts/run_headless.py /data/orthomosaic.tif /data/out
#
# The build needs Internet access (libraries from PyPI, models from GitHub).
# The container itself runs offline.

FROM qgis/qgis:3.44.14-noble

ENV QT_QPA_PLATFORM=offscreen \
    XDG_RUNTIME_DIR=/tmp/runtime-root \
    PYTHONDONTWRITEBYTECODE=1 \
    PALMS_ENV_DIR=/opt/palms_env

# ensurepip, which the isolated environment needs, is a separate package on Ubuntu.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p -m 0700 "$XDG_RUNTIME_DIR"

# The folder name is the Python package name of the plugin.
WORKDIR /opt/deteccion_de_palmeras
COPY . .

# Same steps as the "Prepare environment" button: environment, pinned libraries,
# and the two ONNX models verified against their SHA-256.
RUN python3 scripts/prepare_env.py

CMD ["python3", "-m", "unittest", "discover", "-s", "test", "-t", ".", "-v"]
