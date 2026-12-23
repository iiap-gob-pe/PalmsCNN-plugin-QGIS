# PalmsCNN - Palm Tree Detection RPAs

[![Version 1.2.1](https://img.shields.io/badge/version-1.2.1-blue.svg)](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases)
[![QGIS 3.40 or later](https://img.shields.io/badge/QGIS-3.40%2B-green.svg)](https://qgis.org)
[![Licence: GPL v3 or later](https://img.shields.io/badge/license-GPL%20v3%2B-blue.svg)](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/LICENSE)
[![Download from the QGIS Plugin Repository](https://img.shields.io/badge/download-QGIS%20Plugin%20Repository-brightgreen.svg)](https://plugins.qgis.org/plugins/deteccion_de_palmeras/)
[![Tested on Windows, Linux and macOS](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-informational.svg)](installation.md#requirements)
[![Source code on GitHub](https://img.shields.io/badge/source-GitHub-lightgrey.svg)](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS)
[![Models: Nature Communications](https://img.shields.io/badge/models-10.1038%2Fs41467--025--58358--5-orange.svg)](https://doi.org/10.1038/s41467-025-58358-5)

PalmsCNN is a QGIS plugin that detects and delineates three Amazonian palm species in RGB orthomosaics acquired with remotely piloted aircraft (RPAs):

| Scientific name | Common name (Spanish / Portuguese) |
|---|---|
| *Mauritia flexuosa* | aguaje / buriti |
| *Euterpe precatoria* | huasaí / açaí |
| *Oenocarpus bataua* | ungurahui / patawa |

It needs only an RGB orthomosaic: no multispectral bands and no canopy height model.

![An orthomosaic, the species cover and the individual crowns](images/examples/loreto_preview.jpg)

*Left to right: the orthomosaic, the cover of each species, and the individual crowns with their outline and centroid. Orange is* M. flexuosa*, cyan* E. precatoria*, magenta* O. bataua*. This is the Loreto crop of the [examples](examples.md).*

## How it works

Two convolutional neural networks in ONNX format run one after the other on the CPU:

1. **Semantic segmentation** (DeepLabv3) maps where each species is.
2. **Instance segmentation** (Deep Watershed Transform) separates that cover into individual crowns.

The plugin then writes the crowns as polygons and points, with a table of attributes and a summary of counts and hectares per species. The models are described in Tagle Casapia et al. (2025), [*Nature Communications*](https://doi.org/10.1038/s41467-025-58358-5).

![Plugin architecture](images/architecture.svg)

## Features

- Runs from the QGIS Processing Toolbox, so it can be used in models and batch runs.
- Georeferenced raster and vector outputs, plus CSV tables.
- Sets up its own Python environment with tested library versions; the Python of QGIS is not modified.
- Runs on the CPU. No GPU is needed.
- Processes large orthomosaics in strips when memory is short.

## Where to start

| I want to... | Go to |
|---|---|
| Install the plugin and its libraries | [Installation](installation.md) |
| Run it for the first time on sample data | [Quick start](quickstart.md) |
| Know what my imagery needs and what each output means | [Input, parameters and outputs](usage.md) |
| See results on real imagery | [Examples](examples.md) |
| Know how far to trust the counts | [Accuracy and limitations](limitations.md) |
| Fix an error | [Troubleshooting](troubleshooting.md) |

## Acknowledgements

The plugin was developed within the projects *"Supervisiones Optimizadas"* and *"New approaches to understand the state of biodiversity and contribute to social well-being: studying the distribution and degradation of Mauritia flexuosa in the Amazon"*, through the collaboration of OSINFOR, IIAP, SERNANP, the University of Leeds, the University of Brescia and Wageningen University, with funding from the Newton Fund, the British Embassy in Lima, FONDECYT Peru, the WWF Russell E. Train Education for Nature Programme, GIZ and USAID.

It is maintained by the Artificial Intelligence Laboratory of the BOSQUES programme, Instituto de Investigaciones de la Amazonía Peruana (IIAP), Iquitos, Peru.
