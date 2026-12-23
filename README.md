# 🌴 PalmsCNN: Palm Tree Detection RPAs (QGIS Plugin)

[![QGIS](https://img.shields.io/badge/QGIS-3.40%2B-green.svg)](https://qgis.org)
[![License: GPL v3+](https://img.shields.io/badge/license-GPL%20v3%2B-blue.svg)](./LICENSE)
[![Download](https://img.shields.io/badge/download-QGIS%20Plugin%20Repository-brightgreen.svg)](https://plugins.qgis.org/plugins/deteccion_de_palmeras/)
[![Manual](https://img.shields.io/badge/docs-user%20manual-blue.svg)](https://iiap-gob-pe.github.io/PalmsCNN-plugin-QGIS/)

**PalmsCNN** is a QGIS plugin that detects and delineates three Amazonian palm species in RGB orthomosaics acquired with drones (RPAs): **aguaje / buriti** (*Mauritia flexuosa*), **huasaí / açaí** (*Euterpe precatoria*) and **ungurahui / patawa** (*Oenocarpus bataua*). It needs only RGB imagery: no multispectral bands and no canopy heights.

![An orthomosaic, the species cover and the individual crowns](docs/images/examples/loreto_preview.jpg)

*The orthomosaic, the cover of each species, and the individual crowns. Orange is* M. flexuosa*, cyan* E. precatoria*, magenta* O. bataua*.*

- **User manual:** https://iiap-gob-pe.github.io/PalmsCNN-plugin-QGIS/ (source in [`docs/`](docs/index.md))
- **Download:** https://plugins.qgis.org/plugins/deteccion_de_palmeras/ (plugin id `deteccion_de_palmeras`)
- **Models:** Tagle Casapia et al., 2025, [*Nature Communications*](https://doi.org/10.1038/s41467-025-58358-5)

---

## 🧠 How it works

Two convolutional neural networks in ONNX format run one after the other on the CPU. The first (DeepLabv3) maps where each species is; the second (Deep Watershed Transform) separates that cover into individual crowns. The plugin then writes the crowns as polygons and points, with an attribute table and a summary of counts and hectares per species.

<p align="center">
  <img src="docs/images/architecture.svg" alt="PalmsCNN plugin architecture" width="850"/>
</p>

---

## 🚀 Quick start

1. In QGIS 3.40 or later: `Plugins → Manage and Install Plugins`, search for **PalmsCNN** and install it.
2. Click the palm icon in the toolbar. The first time, click **Prepare environment**: it installs the libraries in an isolated environment and downloads the two models. This needs Internet access, once.
3. Choose an RGB orthomosaic (projected CRS in metres, 1 to 5 cm/pixel) and an output folder, and click **Run**.

To try it without your own imagery, use [`example/loreto/orthomosaic.tif`](example/). A correct installation reports **22 *Mauritia flexuosa*, 2 *Euterpe precatoria* and 6 *Oenocarpus bataua***.

| The run writes | Content |
|---|---|
| `detected_coverage.tif` | Cover per species |
| `detected_individuals.tif` | Individual crowns |
| `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` | One polygon and one point per crown, with species, area and coordinates |
| `detected_individuals_attributes.csv`, `detected_individuals_report.csv` | The crown table, and counts and hectares per species |
| `detected_coverage_polygons.shp` | The cover as polygons |

---

## 📖 Documentation

| | |
|---|---|
| [Installation](docs/installation.md) | Requirements, tested versions, install from the repository or from a ZIP, the environment |
| [Quick start](docs/quickstart.md) | A first run on the sample data, step by step |
| [Input, parameters and outputs](docs/usage.md) | What the imagery needs, every parameter, every file and field |
| [Examples](docs/examples.md) | Three sites (Loreto, Madre de Dios, Ucayali) with the output of each step |
| [Accuracy and limitations](docs/limitations.md) | Validation results and how far to trust the counts |
| [Troubleshooting](docs/troubleshooting.md) | Error messages and what to do |
| [Tests and reproducibility](docs/reproducibility.md) | Model checksums, pinned libraries, tests, running without the QGIS window |
| [Developers](docs/developers.md) | Architecture and module reference |

---

## ⚠️ Limitations

Detection of *Mauritia flexuosa* is suitable for operational counts (segmentation: precision 0.98–1.00, recall 0.78–0.89; counting: crown-level F1 0.87–0.95, recall 0.90–0.95). *Oenocarpus bataua* (segmentation recall 0.42–0.61; crown F1 0.42–0.81) and especially *Euterpe precatoria* (segmentation recall 0.06–0.24; crown F1 0.30–0.67) are under-detected: treat their counts as **minimum values**. Crown outlines are deliberately small, so individual crown areas are underestimated; read total cover from `detected_coverage.tif`. Tested on Windows, on Linux (Ubuntu 24.04) and on macOS (26.6, Apple Silicon). Details in [Accuracy and limitations](docs/limitations.md).

---

## 🧪 Tests

The tests cover the core inference, the output generation and the whole workflow on real imagery (the three crops of `example/`, which `scripts/verify_examples.py` also reproduces and compares in one command):

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" -m unittest discover -s test -t . -v
```

See [Tests and reproducibility](docs/reproducibility.md). The `test/`, `example/` and `docs/` folders are not part of the distributed plugin.

---

## 🌍 Credits

Co-developed by **IIAP**, **OSINFOR**, **SERNANP**, **University of Brescia**, **Wageningen University** and **University of Leeds** within the projects *“Supervisiones Optimizadas”* and *“New approaches to understand the state of biodiversity and contribute to social well-being: studying the distribution and degradation of Mauritia flexuosa in the Amazon”*.

Funding provided by **Newton Fund**, **Embajada Britanica Lima**, **FONDECYT PERU**, **WWF - Russel E. Train Education for Nature Programme (EFN)**, **GIZ**, and **USAID**.

Maintained by the **Instituto de Investigaciones de la Amazonía Peruana (IIAP)**
*Laboratorio de Inteligencia Artificial* - Programa BOSQUES
Iquitos, Peru

---

## 📚 How to Cite

If you use the QGIS plugin **PalmsCNN - Palm Tree Detection RPAs**, please cite the software release (see [`CITATION.cff`](CITATION.cff)) and:

> Palacios, S., Tagle Casapia, X., Minhuey, A., Falen, L., Di Liberto, S., Torres, S., Fernandez, E., Allcahuaman, E., Salazar, J., Campos, L., Adami, N., Signoroni, A., Baker, T., Cardenas-Vigo, R. (in review). *PalmsCNN - Palm Tree Detection RPAs: Stakeholder-driven development of a Deep Learning-based QGIS plugin for identifying key palm trees in tropical forests*. SoftwareX.
> Available at: [https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS)
> Contact: [rcardenasv@iiap.gob.pe](mailto:rcardenasv@iiap.gob.pe)

If you use the model **PalmsCNN**, please cite:
>Tagle Casapia, X., Cardenas-Vigo, R., Marcos, D. et al. (2025) *Effective integration of drone technology for mapping and managing palm species in the Peruvian Amazon*. **Nature Communications**. [https://doi.org/10.1038/s41467-025-58358-5](https://doi.org/10.1038/s41467-025-58358-5)

Earlier work: Palacios, S. (2020). *Aguaje QGIS plugin: Tool for detecting Mauritia flexuosa (Aguaje) palms in raster aerial images* (Master’s thesis). University of Brescia, Italy.

---

## 🧾 License

This project is distributed under the [GNU General Public License v3.0 or later](./LICENSE).

> © 2025 Instituto de Investigaciones de la Amazonía Peruana (IIAP).
