# Installation

Installing takes two steps: the plugin itself, and then, once, the libraries and models it runs with.

## Requirements

| | Minimum supported | Tested |
|---|---|---|
| QGIS | 3.40 | 3.40.0, 3.40.11 LTR, 3.44.14 LTR |
| Python | 3.12 (comes with QGIS) | 3.12.11, 3.12.14 |
| Operating system | Windows 64-bit | Windows 11 Home (build 26200), Windows 10 Pro (build 19045) |
| Hardware | Any x86-64 CPU; no GPU needed | Intel Core i9-13980HX with 16 GB RAM; Intel Xeon E5-1620 v4 with 128 GB RAM |
| Internet | Once, to install the libraries and download the models | |

- **Memory** depends on the size of the orthomosaic. For a large one, tick *Optimise memory use* (see [parameters](usage.md#parameters)).
- **GPU:** inference uses the CPU provider of ONNX Runtime. A GPU, if present, is not used.
- **Linux and macOS:** the code has paths for both, but they have not been validated. Treat them as experimental.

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

1. Click the palm icon in the toolbar. The first time, the **PalmsCNN plugin dependencies** dialog opens.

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
