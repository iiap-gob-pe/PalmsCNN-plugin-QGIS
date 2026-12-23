# Installation

Installing takes two steps: the plugin itself, and then, once, the libraries and models it runs with.

## Requirements

| | Minimum supported | Tested |
|---|---|---|
| QGIS | 3.40 | 3.40.0, 3.40.11 LTR, 3.44.5 (Windows 11, [benchmark](reproducibility.md#benchmark)), 3.44.14 LTR, 3.44.16 (macOS) |
| Python | 3.12 (comes with QGIS) | 3.12.11, 3.12.12, 3.12.14 |
| Operating system | Windows 64-bit, Linux x86-64, or macOS on Apple Silicon | Windows 11 Home (builds 26200 and 26300), Windows 10 Pro (build 19045), Ubuntu 24.04 LTS, macOS 26.6 |
| Hardware | Any x86-64 CPU or Apple Silicon; no GPU needed | Intel Core i9-13980HX with 16 GB RAM; Intel Xeon E5-1620 v4 with 128 GB RAM |
| Internet | Once, to install the libraries and download the models | |

- **Memory** depends on the size of the orthomosaic. For a large one the plugin processes it in parts by itself; you can also tick *Optimise memory use* (see [parameters](usage.md#parameters)). With 16 GB of RAM the largest orthomosaic tested has 683 megapixels; see the [benchmark](reproducibility.md#benchmark).
- **GPU:** inference uses the CPU provider of ONNX Runtime. A GPU, if present, is not used.
- **Linux:** tested on Ubuntu 24.04 with QGIS 3.44.14 from the official `qgis/qgis` container image, without a display: the environment is created, the tests pass and the example gives the same counts and areas as on Windows. On Debian and Ubuntu, install the `python3-venv` package first (`sudo apt install python3-venv`); the isolated environment needs it. See [Docker container](reproducibility.md#docker-container).
- **macOS:** tested on macOS 26.6 (Apple Silicon, M5) with QGIS 3.44.16: installed from the ZIP, the environment is created in about a minute and the example gives the same counts as on Windows. The test machine had the Xcode command line tools, which the plugin uses when it prepares the environment; install them with `xcode-select --install` if **Prepare environment** reports that `install_name_tool` is not available and the run then fails. Macs with an Intel processor have not been tested.

### Python libraries

The plugin installs these in its own environment with **Prepare environment**; nothing has to be installed by hand.

| Library | Use | Tested with QGIS 3.40.11 | Tested with QGIS 3.44.14 |
|---|---|---|---|
| ONNX Runtime | Runs the two models | 1.30.0 | 1.30.0 |
| scikit-image | Watershed and morphology of the crowns | 0.26.0 | 0.26.0 |
| SciPy | Image filters and labelling | 1.17.1 | 1.18.1 |
| NumPy | Arrays (the same version as the NumPy of QGIS) | 1.26.4 | 2.4.6 |
| GDAL | Raster reading and writing (taken from QGIS, not installed) | QGIS build | QGIS build |

The complete list of tested versions, including indirect dependencies, is in [`requirements/lock-numpy1.txt`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/requirements/lock-numpy1.txt) (QGIS 3.40) and [`requirements/lock-numpy2.txt`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/requirements/lock-numpy2.txt) (QGIS 3.44). The plugin chooses the file that matches the NumPy of the QGIS in use.

## 1. Install the plugin

### From the QGIS Plugin Repository

1. Install QGIS 3.40 or later from [qgis.org](https://qgis.org/download/).
2. In QGIS, open **Plugins > Manage and Install Plugins**.
3. Search for **PalmsCNN** and click **Install Plugin**.

### From a ZIP file

Use this on a computer that cannot reach the plugin repository, or to install a specific version.

1. Download `deteccion_de_palmeras-<version>.zip` from the [plugin page](https://plugins.qgis.org/plugins/deteccion_de_palmeras/) or from the [releases](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases) of the repository.
2. In QGIS, open **Plugins > Manage and Install Plugins > Install from ZIP**.
3. Choose the file and click **Install Plugin**. Accept the security warning.

### Check that it is installed

- A palm icon appears in the toolbar, and **Plugins > Palmeras > Palm detection** in the menu.
- **PalmsCNN - Palm Tree Detection RPAs** appears in the **Processing Toolbox** (**Processing > Toolbox**).
- The plugin is listed under **Plugins > Manage and Install Plugins > Installed**.

## 2. Prepare the environment

The models need libraries that QGIS does not include (ONNX Runtime, scikit-image, SciPy). The plugin installs them in an isolated virtual environment of its own, so the Python of QGIS is left as it is. This needs Internet access and is done once.

1. Click the palm icon in the toolbar. The first time, the **Palm dependencies** dialog opens.

    ![The dependencies dialog before the environment exists](images/ui_dependencies.png)

2. Click **Prepare environment**. The log shows each step:
    - the virtual environment is created;
    - the libraries are installed, in the versions the plugin was tested with;
    - the two ONNX models (about 160 MB) are downloaded and verified by SHA-256.

3. Wait for the messages *Environment set up correctly* and *Model verification completed*. This takes a few minutes, depending on the connection.
4. Click **Close**. The algorithm dialog opens and the plugin is ready.

The environment and the models are kept in the `trained_models` folder of the plugin and reused in every later session. If something fails here, see [Troubleshooting](troubleshooting.md#installing-the-environment).

!!! note "Updating the plugin"
    Updating or reinstalling the plugin replaces its folder, and the environment with it. Click the palm icon and **Prepare environment** again after an update.

## Install from source

For developers:

```bash
git clone https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS.git
cd PalmsCNN-plugin-QGIS
python scripts/package_plugin.py    # writes dist/deteccion_de_palmeras-<version>.zip
```

Install the resulting ZIP as above. See [Developers](developers.md) for the structure of the code.
